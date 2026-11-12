"""热导评价：按质量反差 Γ_M 排（低 κ 在前）。

阅读顺序
--------
1. 成分硬门仍是 ``he_ceramic_screen.py``。本脚本不改 RANK_COL。
2. ``--from-gate``：含 Ce 的 210 条。``--from-pass-c``：方案 C 过关名单再按 Γ_M 排。
3. 半径无序 Γ_r 与 radius_SD_A 完全同序，不能当低 κ 排序。
4. 正交量是质量反差 Γ_M = Σ x_i (1 − M_i/M̄)²。Γ_M 越大，预期晶格热导越低。
5. ``rank_kappa`` 按 Γ_M 降序；$n_F$ 只作骨架标签。

    python scripts/he_ceramic_kappa.py --from-gate
    python scripts/he_ceramic_kappa.py --from-pass-c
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
from he_ceramic_screen import DEFAULT_DATA, N_CATIONS, load_data, rms_rel_pct  # noqa: E402

DEFAULT_ENERGY = ROOT / "outputs" / "he_ceramic_screen" / "energy_gate" / "ranked_energy.csv"
DEFAULT_GATE = ROOT / "outputs" / "he_ceramic_screen" / "full_c11_n5" / "ranked_n5_cn8.csv"
DEFAULT_OUT = ROOT / "outputs" / "he_ceramic_screen" / "kappa"
DEFAULT_PASS_C = ROOT / "outputs" / "he_ceramic_screen" / "dicks_c_synth" / "ranked_pass_C.csv"
DEFAULT_OUT_PASS_C = ROOT / "outputs" / "he_ceramic_screen" / "dicks_c_synth"

HOST = ("Zr", "Hf", "Ce")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=DEFAULT_DATA)
    p.add_argument("--energy", type=Path, default=DEFAULT_ENERGY)
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument("--cn", type=int, default=8, help="Shannon CN for Γ_r diagnostic.")
    p.add_argument("--n", type=int, default=N_CATIONS, help="Only this cation count (default 5).")
    p.add_argument(
        "--from-gate",
        action="store_true",
        help="Rank cheap-gate passers (AO2 screen). Ignores the vacancy energy box.",
    )
    p.add_argument(
        "--from-pass-c",
        action="store_true",
        help="Rank Scheme C passers (ρ_C<=1, YGd-anchored w_σ) by Γ_M. Does not rewrite pass_C.",
    )
    p.add_argument(
        "--pass-c",
        type=Path,
        default=DEFAULT_PASS_C,
        help="Scheme C passer table (ranked_pass_C.csv).",
    )
    p.add_argument(
        "--n-F",
        dest="n_F",
        type=int,
        default=None,
        help="Optional slice of the merged Γ_M table. Default: n_F=1,2,3 (all contain Ce).",
    )
    p.add_argument("--shortlist", type=int, default=15)
    return p.parse_args()


def resolve(path: Path) -> Path:
    p = Path(path)
    return p.resolve() if p.is_absolute() else (ROOT / p).resolve()


def metals_tuple(text: str) -> tuple[str, ...]:
    return tuple(x for x in str(text).split("-") if x)


def re_tag(metals: str) -> str:
    return "".join(m for m in metals_tuple(metals) if m not in HOST)


def scatter_row(metals: str, elements: dict, cn: int) -> dict:
    elems = metals_tuple(metals)
    n = len(elems)
    xs = np.full(n, 1.0 / n)
    masses = np.array([float(elements[e]["atomic_mass_u"]) for e in elems], dtype=float)
    key = f"radius_cn{cn}_A"
    radii = np.array([float(elements[e][key]) for e in elems], dtype=float)
    delta_m = float(rms_rel_pct(masses, xs))
    delta_r = float(rms_rel_pct(radii, xs))
    n_f = n_fluorite_formers(elems)
    d_o = charge_compensating_delta(n, n_f)
    return {
        "delta_M_pct": delta_m,
        "gamma_M": (delta_m / 100.0) ** 2,
        "delta_r_pct": delta_r,
        "gamma_r": (delta_r / 100.0) ** 2,
        "mean_mass_u": float(np.dot(xs, masses)),
        "has_Y": int("Y" in elems),
        "delta_O_vac": d_o,
        "anion_vac_frac": 0.5 * d_o,
    }


def main() -> None:
    args = parse_args()
    if args.from_pass_c:
        src = args.pass_c
        if args.out == DEFAULT_OUT:
            args.out = DEFAULT_OUT_PASS_C
    elif args.from_gate and Path(args.energy) == DEFAULT_ENERGY:
        src = DEFAULT_GATE
    else:
        src = args.energy
    energy_path = resolve(src)
    if not energy_path.is_file():
        raise SystemExit(f"Table missing: {energy_path}")
    df = pd.read_csv(energy_path)
    if "n" not in df.columns:
        df["n"] = df["metals"].map(lambda m: len(metals_tuple(str(m))))
    if args.from_pass_c:
        if "pass_C" in df.columns:
            df = df[df["pass_C"].astype(bool)].copy()
        df["pass_energy"] = True
    elif args.from_gate or "pass_energy" not in df.columns:
        df["pass_energy"] = True
    need = {"metals", "n", "pass_energy"}
    missing = need - set(df.columns)
    if missing:
        raise SystemExit(f"{energy_path} missing columns {sorted(missing)}")
    df = df[df["n"].astype(int) == int(args.n)].copy()
    if args.n_F is not None:
        if "n_F" not in df.columns:
            df["n_F"] = df["metals"].map(n_fluorite_formers)
        df = df[df["n_F"].astype(int) == int(args.n_F)].copy()
    if df.empty:
        raise SystemExit(f"No n={args.n} rows in {energy_path}")

    data = load_data(args.data)
    elements = data["elements"]
    extra = pd.DataFrame([scatter_row(str(m), elements, args.cn) for m in df["metals"]])
    extra = extra.drop(columns=[c for c in extra.columns if c in df.columns])
    out_df = pd.concat([df.reset_index(drop=True), extra], axis=1)
    if "n_F" not in out_df.columns:
        out_df["n_F"] = out_df["metals"].map(n_fluorite_formers)
    if "re_tag" not in out_df.columns:
        out_df["re_tag"] = out_df["metals"].map(re_tag)

    out_df["rank_kappa"] = pd.NA
    out_df["rank_kappa_nF"] = pd.NA
    sort_cols = ["gamma_M"]
    if "dE_compete_meV" in out_df.columns:
        sort_cols.append("dE_compete_meV")
    asc = [False] + [True] * (len(sort_cols) - 1)
    hit = out_df[out_df["pass_energy"]].sort_values(sort_cols, ascending=asc, kind="mergesort")
    out_df.loc[hit.index, "rank_kappa"] = range(1, len(hit) + 1)
    for _, sub in out_df.groupby(["n", "n_F"]):
        sub_hit = sub[sub["pass_energy"]].sort_values(sort_cols, ascending=asc, kind="mergesort")
        out_df.loc[sub_hit.index, "rank_kappa_nF"] = range(1, len(sub_hit) + 1)

    lead = [
        "n",
        "n_F",
        "rank_kappa",
        "rank_kappa_nF",
        "rank_in_n",
        "pass_energy",
        "re_tag",
        "formula",
        "metals",
        "exp_label",
        "gamma_M",
        "delta_M_pct",
        "gamma_r",
        "delta_r_pct",
        "has_Y",
        "delta_O_vac",
        "anion_vac_frac",
        "dE_compete_meV",
        "dE_order_pyro_meV",
        "dE_order_delta_meV",
        "radius_SD_A",
        "mean_mass_u",
    ]
    cols = [c for c in lead if c in out_df.columns] + [
        c for c in out_df.columns if c not in lead
    ]
    sort_by = [c for c in ("n", "pass_energy", "rank_kappa") if c in out_df.columns]
    out_df = out_df[cols].sort_values(
        sort_by,
        ascending=[True if c != "pass_energy" else False for c in sort_by],
        kind="mergesort",
    )

    out = resolve(args.out)
    out.mkdir(parents=True, exist_ok=True)
    pass_c = bool(args.from_pass_c)
    stem = "ranked_kappa_pass_C" if pass_c else "ranked_kappa"
    all_path = out / f"{stem}.csv"
    out_df.to_csv(all_path, index=False)
    print(f"Wrote {all_path} ({len(out_df)} formulas)")

    summary_n: dict[str, dict] = {}
    for (n, n_f), sub in out_df.groupby(["n", "n_F"]):
        passers = sub[sub["pass_energy"]].copy()
        tag = f"n{int(n)}_nf{int(n_f)}"
        path = out / (f"{stem}_{tag}.csv" if pass_c else f"ranked_kappa_{tag}.csv")
        passers.to_csv(path, index=False)
        print(f"Wrote {path} ({len(passers)} at n={int(n)} n_F={int(n_f)})")
        summary_n[tag] = {
            "n_pass": int(len(passers)),
            "top5": [
                {
                    "rank_kappa": int(r["rank_kappa"]),
                    "re_tag": str(r["re_tag"]),
                    "gamma_M": float(r["gamma_M"]),
                    "exp_label": str(r["exp_label"]),
                }
                for _, r in passers.head(5).iterrows()
            ],
        }
    n5 = out_df[out_df["n"].astype(int) == int(args.n)]
    n5_path = out / (f"{stem}_n{int(args.n)}.csv" if pass_c else f"ranked_kappa_n{int(args.n)}.csv")
    n5.to_csv(n5_path, index=False)
    print(f"Wrote {n5_path} ({len(n5)} formulas)")
    n_short = max(1, int(args.shortlist))
    short_path = out / ("shortlist_kappa_pass_C.csv" if pass_c else "shortlist_kappa.csv")
    n5.head(n_short).to_csv(short_path, index=False)
    print(f"Wrote {short_path}")

    summary = {
        "rank_metric": "gamma_M",
        "rank_direction": "descending (higher scatter → lower κ)",
        "rank_col_unchanged": "radius_SD_A",
        "not_rewriting_pass_gate": True,
        "from_pass_C": pass_c,
        "not_using_gamma_r": "identical rank to radius_SD_A; fights cubic window",
        "vacancy": "off the screen; AO2 only",
        "cn": args.cn,
        "n_by_n_F": summary_n,
        "note": (
            "Γ_M ranked once over Scheme C passers. n_F is a label. "
            "Klemens mass-disorder proxy, not Cahill/Clarke κ_min. Pentanary only. "
            "Does not rewrite pass_C or pass_gate."
            if pass_c
            else (
                "Γ_M ranked once over all cheap-gate passers. n_F is a label. "
                "Klemens mass-disorder proxy, not Cahill/Clarke κ_min. Pentanary only."
            )
        ),
    }
    sum_name = "summary_kappa_pass_C.json" if pass_c else "summary.json"
    (out / sum_name).write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"Wrote {out / sum_name}")
    show = [
        c
        for c in (
            "n",
            "n_F",
            "rank_kappa",
            "rank_kappa_nF",
            "re_tag",
            "metals",
            "exp_label",
            "gamma_M",
            "delta_M_pct",
            "has_Y",
        )
        if c in out_df.columns
    ]
    top = out_df.loc[out_df["pass_energy"], show].head(15)
    print(top.to_string(index=False))


if __name__ == "__main__":
    main()
