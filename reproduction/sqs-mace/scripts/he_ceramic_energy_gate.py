"""同成分能量表（档案）：电荷补偿 δ 上的烧绿石样 / δ 样 / 竞相。

筛选主路径已改为满氧萤石 AO₂（Pitike μ_mix ≤ k_B T），不再把氧空位
或本脚本的包络写进 ``pass_gate``。本文件只保留已算表的汇总。

    python scripts/he_ceramic_energy_gate.py
    python scripts/he_ceramic_energy_gate.py --with-unmix
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from he_ceramic_compete_sqs import charge_compensating_delta, n_fluorite_formers  # noqa: E402
from he_ceramic_fluorite_sqs import DEFAULT_QUEUE  # noqa: E402
from he_ceramic_screen import DEFAULT_DATA, N_CATIONS, experimental_label, load_data  # noqa: E402

DEFAULT_ORDER = ROOT / "outputs" / "he_ceramic_screen" / "order_unmix" / "order_unmix.csv"
DEFAULT_COMPETE = (
    ROOT / "outputs" / "he_ceramic_screen" / "compete_sqs" / "deltaE_vs_delta.csv"
)
DEFAULT_OUT = ROOT / "outputs" / "he_ceramic_screen" / "energy_gate"
DELTA = 0.20
HOST = ("Zr", "Hf", "Ce")
METRICS = (
    "dE_order_pyro_meV",
    "dE_order_delta_meV",
    "dE_compete_meV",
)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=DEFAULT_DATA)
    p.add_argument("--queue", type=Path, default=DEFAULT_QUEUE)
    p.add_argument("--order-unmix", type=Path, default=DEFAULT_ORDER)
    p.add_argument("--compete", type=Path, default=DEFAULT_COMPETE)
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument(
        "--delta",
        type=float,
        default=None,
        help="Compete/order working delta. Default: 0.5*(n-n_F)/n per formula.",
    )
    p.add_argument(
        "--with-unmix",
        action="store_true",
        help="Also require dE_unmix_ss ≤ labeled max (skip Yb).",
    )
    p.add_argument(
        "--n",
        type=int,
        default=N_CATIONS,
        help="Only this cation count. Default 5; hexanaries are out of scope.",
    )
    return p.parse_args()


def resolve(path: Path) -> Path:
    p = Path(path)
    return p.resolve() if p.is_absolute() else (ROOT / p).resolve()


def metals_tuple(text: str) -> tuple[str, ...]:
    return tuple(x for x in str(text).split("-") if x)


def re_tag(metals: str) -> str:
    return "".join(m for m in metals_tuple(metals) if m not in HOST)


def load_compete_at_working_delta(
    path: Path, metals_n: dict[str, int], override: float | None
) -> pd.DataFrame:
    if not path.is_file():
        raise SystemExit(f"Compete table missing: {path}")
    df = pd.read_csv(path)
    need = {"metals", "delta_O", "deltaE_F_minus_C_meV_per_cation"}
    missing = need - set(df.columns)
    if missing:
        raise SystemExit(f"{path} missing columns {sorted(missing)}")
    work = df.dropna(subset=["deltaE_F_minus_C_meV_per_cation"]).copy()
    rows = []
    for metals, sub in work.groupby("metals"):
        n = metals_n.get(str(metals), len(metals_tuple(str(metals))))
        n_f = n_fluorite_formers(str(metals))
        target = (
            float(override)
            if override is not None
            else charge_compensating_delta(n, n_f)
        )
        sub = sub.copy()
        sub["_gap"] = (sub["delta_O"].astype(float) - target).abs()
        best = sub.sort_values("_gap").iloc[0]
        rows.append(
            {
                "metals": str(metals),
                "dE_compete_meV": float(best["deltaE_F_minus_C_meV_per_cation"]),
                "dE_compete_delta_O": float(best["delta_O"]),
                "dE_compete_target_delta": target,
            }
        )
    return pd.DataFrame(rows)


def load_order(path: Path) -> pd.DataFrame:
    if not path.is_file():
        raise SystemExit(f"Order/unmix table missing: {path}")
    df = pd.read_csv(path)
    need = {"metals", "dE_order_pyro_meV", "dE_order_delta_meV"}
    missing = need - set(df.columns)
    if missing:
        raise SystemExit(f"{path} missing columns {sorted(missing)}")
    keep = [
        c
        for c in (
            "queue_rank",
            "role",
            "formula",
            "metals",
            "exp_label",
            "n",
            "has_Yb",
            "rank_eligible",
            "dE_order_pyro_meV",
            "dE_order_delta_meV",
            "dE_unmix_ss_meV",
            "x_host",
            "x_re",
        )
        if c in df.columns
    ]
    return df[keep].drop_duplicates(subset=["metals"], keep="first")


def complete_same_cell(row: pd.Series) -> bool:
    return all(pd.notna(row[c]) for c in METRICS)


def box_for_n(labeled: pd.DataFrame, with_unmix: bool) -> dict | None:
    ready = labeled[labeled.apply(complete_same_cell, axis=1)]
    if ready.empty:
        return None
    box = {
        "n": int(ready["n"].iloc[0]),
        "n_labeled_complete": int(len(ready)),
        "pyro_hi_meV": float(ready["dE_order_pyro_meV"].max()),
        "delta_hi_meV": float(ready["dE_order_delta_meV"].max()),
        "compete_hi_meV": float(ready["dE_compete_meV"].max()),
        "pyro_setter": re_tag(ready.loc[ready["dE_order_pyro_meV"].idxmax(), "metals"]),
        "delta_setter": re_tag(ready.loc[ready["dE_order_delta_meV"].idxmax(), "metals"]),
        "compete_setter": re_tag(ready.loc[ready["dE_compete_meV"].idxmax(), "metals"]),
    }
    if with_unmix and "dE_unmix_ss_meV" in ready.columns:
        unmix_ok = ready[ready["rank_eligible"].fillna(False).astype(bool)]
        unmix_ok = unmix_ok.dropna(subset=["dE_unmix_ss_meV"])
        if not unmix_ok.empty:
            box["unmix_hi_meV"] = float(unmix_ok["dE_unmix_ss_meV"].max())
            box["unmix_setter"] = re_tag(
                unmix_ok.loc[unmix_ok["dE_unmix_ss_meV"].idxmax(), "metals"]
            )
    return box


def pass_row(row: pd.Series, box: dict | None, with_unmix: bool) -> tuple[bool, str]:
    if box is None:
        return False, "no_box"
    if not complete_same_cell(row):
        return False, "missing_energy"
    if float(row["dE_order_pyro_meV"]) > box["pyro_hi_meV"]:
        return False, "pyro"
    if float(row["dE_order_delta_meV"]) > box["delta_hi_meV"]:
        return False, "delta"
    if float(row["dE_compete_meV"]) > box["compete_hi_meV"]:
        return False, "compete"
    if with_unmix and box.get("unmix_hi_meV") is not None:
        eligible = bool(row.get("rank_eligible", True))
        if eligible and pd.notna(row.get("dE_unmix_ss_meV")):
            if float(row["dE_unmix_ss_meV"]) > box["unmix_hi_meV"]:
                return False, "unmix"
    return True, "pass"


def main() -> None:
    args = parse_args()
    data = load_data(args.data)
    experimental = data.get("experimental", {})
    order = load_order(resolve(args.order_unmix))
    n_map = {
        str(r["metals"]): int(r["n"]) if pd.notna(r.get("n")) else len(metals_tuple(r["metals"]))
        for _, r in order.iterrows()
    }
    compete = load_compete_at_working_delta(resolve(args.compete), n_map, args.delta)
    merged = order.merge(compete, on="metals", how="outer")

    queue_path = resolve(args.queue)
    if queue_path.is_file():
        q = pd.read_csv(queue_path)
        extra = [c for c in ("queue_rank", "role", "formula", "radius_SD_A") if c in q.columns]
        if extra:
            q = q[["metals", *extra]].drop_duplicates("metals")
            merged = q.merge(merged, on="metals", how="left", suffixes=("", "_y"))
            for col in extra:
                alt = f"{col}_y"
                if alt in merged.columns:
                    if merged[alt].notna().any():
                        merged[col] = merged[col].combine_first(merged[alt])
                    merged = merged.drop(columns=[alt])

    n_from_metals = merged["metals"].map(
        lambda m: len(metals_tuple(m)) if pd.notna(m) else pd.NA
    )
    if "n" in merged.columns:
        merged["n"] = merged["n"].fillna(n_from_metals)
    else:
        merged["n"] = n_from_metals
    merged["n"] = merged["n"].astype(int)
    merged["n_F"] = merged["metals"].map(n_fluorite_formers)
    merged["re_tag"] = merged["metals"].map(re_tag)
    merged["has_Yb"] = merged["metals"].map(lambda m: int("Yb" in metals_tuple(m)))
    if "rank_eligible" not in merged.columns:
        merged["rank_eligible"] = merged["has_Yb"] == 0
    else:
        merged["rank_eligible"] = (
            merged["rank_eligible"]
            .where(merged["rank_eligible"].notna(), merged["has_Yb"] == 0)
            .astype(bool)
        )
    merged["exp_label"] = [
        experimental_label(metals_tuple(m), experimental) for m in merged["metals"]
    ]
    merged = merged[merged["n"] == int(args.n)].copy()
    if merged.empty:
        raise SystemExit(f"No formulas with n={args.n} after merge")
    if "formula" not in merged.columns or merged["formula"].isna().any():
        merged["formula"] = merged["metals"].map(
            lambda m: "(" + "".join(metals_tuple(m)) + ")O2-d"
        )

    boxes: dict[str, dict] = {}
    reasons: list[str] = []
    passed: list[bool] = []
    for _, row in merged.iterrows():
        n = int(row["n"])
        key = str(n)
        if key not in boxes:
            labeled = merged[
                (merged["n"] == n) & (merged["exp_label"] == "single_phase")
            ]
            boxes[key] = box_for_n(labeled, args.with_unmix)
        ok, why = pass_row(row, boxes[key], args.with_unmix)
        passed.append(ok)
        reasons.append(why)
    merged["pass_energy"] = passed
    merged["energy_fail"] = reasons

    merged["rank_in_n"] = pd.NA
    for n, sub in merged.groupby("n"):
        hit = sub[sub["pass_energy"]].sort_values(
            ["dE_compete_meV", "dE_order_pyro_meV", "dE_order_delta_meV"],
            ascending=True,
            kind="mergesort",
        )
        ranks = {idx: i for i, idx in enumerate(hit.index, start=1)}
        for idx, rnk in ranks.items():
            merged.loc[idx, "rank_in_n"] = rnk

    lead = [
        "n",
        "n_F",
        "rank_in_n",
        "pass_energy",
        "energy_fail",
        "re_tag",
        "formula",
        "metals",
        "exp_label",
        "dE_compete_meV",
        "dE_compete_delta_O",
        "dE_order_pyro_meV",
        "dE_order_delta_meV",
        "dE_unmix_ss_meV",
        "has_Yb",
        "rank_eligible",
        "queue_rank",
        "role",
        "radius_SD_A",
    ]
    cols = [c for c in lead if c in merged.columns] + [
        c for c in merged.columns if c not in lead
    ]
    out_df = merged[cols].sort_values(
        ["n", "pass_energy", "rank_in_n", "queue_rank"],
        ascending=[True, False, True, True],
        kind="mergesort",
    )

    out = resolve(args.out)
    out.mkdir(parents=True, exist_ok=True)
    all_path = out / "ranked_energy.csv"
    out_df.to_csv(all_path, index=False)
    print(f"Wrote {all_path} ({len(out_df)} formulas)")

    for n, sub in out_df.groupby("n"):
        passers = sub[sub["pass_energy"]].copy()
        path = out / f"ranked_energy_n{int(n)}.csv"
        passers.to_csv(path, index=False)
        print(f"Wrote {path} ({len(passers)} passed / {len(sub)} at n={int(n)})")

    n_single = int((out_df["exp_label"] == "single_phase").sum())
    n_single_pass = int(
        ((out_df["exp_label"] == "single_phase") & out_df["pass_energy"]).sum()
    )
    summary = {
        "delta_O": args.delta,
        "delta_rule": "0.5*(n-n_F)/n" if args.delta is None else "cli",
        "with_unmix": bool(args.with_unmix),
        "n": int(args.n),
        "pentanary_only": True,
        "rank_col_unchanged": "radius_SD_A",
        "not_rewriting_pass_gate": True,
        "n_formulas": int(len(out_df)),
        "n_pass_energy": int(out_df["pass_energy"].sum()),
        "n_by_n_F": {str(int(k)): int(v) for k, v in out_df["n_F"].value_counts().items()},
        "n_pass_by_n_F": {
            str(int(k)): int(v)
            for k, v in out_df.loc[out_df["pass_energy"], "n_F"].value_counts().items()
        },
        "n_single_phase": n_single,
        "n_single_phase_pass": n_single_pass,
        "boxes": boxes,
        "note": (
            "Last filter is the n=5 envelope of labeled XRD singles on "
            "same-composition ΔE at the charge-compensating δ (n_F=3 → 0.20, "
            "n_F=2 → 0.30). n_F is not a composition gate. Hexanaries are out of "
            "scope. Rank passers by compete, pyro, delta (ascending). "
            "Does not rewrite pass_gate or radius_SD_A."
        ),
    }
    (out / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"Wrote {out / 'summary.json'}")
    print("Energy boxes:")
    print(json.dumps(boxes, indent=2, ensure_ascii=False))
    show = [
        c
        for c in (
            "n",
            "rank_in_n",
            "re_tag",
            "exp_label",
            "pass_energy",
            "energy_fail",
            "dE_compete_meV",
            "dE_order_pyro_meV",
            "dE_order_delta_meV",
        )
        if c in out_df.columns
    ]
    print(out_df[show].to_string(index=False))


if __name__ == "__main__":
    main()
