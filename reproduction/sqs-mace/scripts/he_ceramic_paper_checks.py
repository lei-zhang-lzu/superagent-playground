"""论文口径检查：能量盒留一法、−TΔS、Gild κ 对照。不改 RANK_COL / pass_gate。

    python scripts/he_ceramic_paper_checks.py
    python scripts/he_ceramic_paper_checks.py --merge-holdout
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from he_ceramic_energy_gate import (  # noqa: E402
    box_for_n,
    pass_row,
    re_tag,
)
from he_ceramic_kappa import scatter_row  # noqa: E402
from he_ceramic_screen import DEFAULT_DATA, N_CATIONS, load_data  # noqa: E402

DEFAULT_ENERGY = ROOT / "outputs" / "he_ceramic_screen" / "energy_gate" / "ranked_energy.csv"
DEFAULT_OUT = ROOT / "outputs" / "he_ceramic_screen" / "paper_checks"
DEFAULT_COMPETE = (
    ROOT / "outputs" / "he_ceramic_screen" / "compete_sqs" / "deltaE_vs_delta.csv"
)
DEFAULT_ORDER = ROOT / "outputs" / "he_ceramic_screen" / "order_unmix" / "order_unmix.csv"
HOLDOUT_COMPETE = (
    ROOT / "outputs" / "he_ceramic_screen" / "compete_sqs_holdout" / "deltaE_vs_delta.csv"
)
HOLDOUT_ORDER = (
    ROOT / "outputs" / "he_ceramic_screen" / "order_unmix_holdout" / "order_unmix.csv"
)
K_B_EV = 8.617333262145e-5
T_SINTER_K = (1273.0, 1773.0)  # 1000 °C anneal (Gild) and 1500 °C sinter
GILD = [
    {
        "re_tag": "YYb",
        "gild_id": "HEFO4B",
        "formula_gild": "(Hf0.2Zr0.2Ce0.2)(Y0.2Yb0.2)O2-d",
        "single_phase": True,
        "kappa_WmK": 1.29,
        "kappa_err": 0.11,
        "rel_density_pct": 93.7,
        "equimolar_match": True,
    },
    {
        "re_tag": "YGd",
        "gild_id": "HEFO7B",
        "formula_gild": "(Hf0.2Zr0.2Ce0.2)(Y0.2Gd0.2)O2-d",
        "single_phase": True,
        "kappa_WmK": 1.61,
        "kappa_err": 0.13,
        "rel_density_pct": 95.8,
        "equimolar_match": True,
    },
    {
        "re_tag": "GdYb",
        "gild_id": "HEFO8B",
        "formula_gild": "(Hf0.2Zr0.2Ce0.2)(Yb0.2Gd0.2)O2-d",
        "single_phase": True,
        "kappa_WmK": 1.62,
        "kappa_err": 0.13,
        "rel_density_pct": 68.4,
        "equimolar_match": True,
        "note": "low density; pores lower measured kappa",
    },
    {
        "re_tag": "YLa",
        "gild_id": "HEFO6A",
        "formula_gild": "(Hf0.25Zr0.25Ce0.25)(Y0.125La0.125)O2-d",
        "single_phase": False,
        "kappa_WmK": None,
        "kappa_err": None,
        "rel_density_pct": None,
        "equimolar_match": False,
        "note": "pyrochlore secondary; not equimolar 1/5",
    },
]


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--energy", type=Path, default=DEFAULT_ENERGY)
    p.add_argument("--data", type=Path, default=DEFAULT_DATA)
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument("--merge-holdout", action="store_true")
    p.add_argument("--compete", type=Path, default=DEFAULT_COMPETE)
    p.add_argument("--order-unmix", type=Path, default=DEFAULT_ORDER)
    p.add_argument("--holdout-compete", type=Path, default=HOLDOUT_COMPETE)
    p.add_argument("--holdout-order", type=Path, default=HOLDOUT_ORDER)
    p.add_argument("--n", type=int, default=N_CATIONS, help="Only this cation count (default 5).")
    return p.parse_args()


def resolve(path: Path) -> Path:
    p = Path(path)
    return p.resolve() if p.is_absolute() else (ROOT / p).resolve()


def ts_config_meV(n: int, T: float) -> float:
    return 1000.0 * K_B_EV * T * math.log(n)


def ts_unmix_meV(n: int, T: float) -> float:
    """ΔS of equimolar SS vs x_host (ZrHfCe) + x_RE mixed C-type RE2O3."""
    x_host = 3.0 / n
    x_re = 1.0 - x_host
    n_re = n - 3
    s_ss = math.log(n)
    s_unmix = x_host * math.log(3.0) + x_re * math.log(n_re)
    return 1000.0 * K_B_EV * T * (s_ss - s_unmix)


def leave_one_out(df: pd.DataFrame, with_unmix: bool = False) -> pd.DataFrame:
    rows = []
    for n, sub in df.groupby("n"):
        labeled = sub[sub["exp_label"] == "single_phase"].copy()
        labeled = labeled.dropna(
            subset=["dE_order_pyro_meV", "dE_order_delta_meV", "dE_compete_meV"]
        )
        others = sub.dropna(
            subset=["dE_order_pyro_meV", "dE_order_delta_meV", "dE_compete_meV"]
        )
        if len(labeled) < 2:
            continue
        for idx, held in labeled.iterrows():
            rest = labeled.drop(index=idx)
            box = box_for_n(rest, with_unmix)
            ok, why = pass_row(held, box, with_unmix)
            rec = {
                "n": int(n),
                "held_out": re_tag(held["metals"]),
                "held_out_pass_loo": bool(ok),
                "held_out_fail": why,
                "full_box_pass": bool(held.get("pass_energy")),
                "pyro_hi_loo": box["pyro_hi_meV"] if box else None,
                "delta_hi_loo": box["delta_hi_meV"] if box else None,
                "compete_hi_loo": box["compete_hi_meV"] if box else None,
                "pyro_setter_loo": box.get("pyro_setter") if box else None,
                "delta_setter_loo": box.get("delta_setter") if box else None,
                "compete_setter_loo": box.get("compete_setter") if box else None,
                "dE_order_pyro_meV": float(held["dE_order_pyro_meV"]),
                "dE_order_delta_meV": float(held["dE_order_delta_meV"]),
                "dE_compete_meV": float(held["dE_compete_meV"]),
            }
            dyer = others[others["re_tag"] == "DyEr"]
            if not dyer.empty:
                dok, dwhy = pass_row(dyer.iloc[0], box, with_unmix)
                rec["DyEr_pass_loo"] = bool(dok)
                rec["DyEr_fail_loo"] = dwhy
            rows.append(rec)
    return pd.DataFrame(rows)


def tds_table(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, r in df.iterrows():
        n = int(r["n"])
        rec = {
            "n": n,
            "re_tag": r.get("re_tag") or re_tag(r["metals"]),
            "exp_label": r["exp_label"],
            "pass_energy_0K": bool(r.get("pass_energy")),
            "energy_fail": r.get("energy_fail"),
            "dE_order_pyro_meV": r.get("dE_order_pyro_meV"),
            "dE_order_delta_meV": r.get("dE_order_delta_meV"),
            "dE_unmix_ss_meV": r.get("dE_unmix_ss_meV"),
            "dE_compete_meV": r.get("dE_compete_meV"),
        }
        for T in T_SINTER_K:
            tag = f"{int(T)}K"
            ts = ts_config_meV(n, T)
            tu = ts_unmix_meV(n, T)
            rec[f"TSconfig_{tag}_meV"] = ts
            rec[f"TSunmix_{tag}_meV"] = tu
            pyro = r.get("dE_order_pyro_meV")
            unmix = r.get("dE_unmix_ss_meV")
            if pd.notna(pyro):
                rec[f"dF_pyro_Sord0_{tag}_meV"] = float(pyro) - ts
            if pd.notna(unmix):
                rec[f"dF_unmix_{tag}_meV"] = float(unmix) - tu
        rows.append(rec)
    return pd.DataFrame(rows)


def gild_kappa(elements: dict, cn: int = 8) -> pd.DataFrame:
    rows = []
    for g in GILD:
        tag = g["re_tag"]
        if tag == "YYb":
            metals = ("Zr", "Hf", "Ce", "Y", "Yb")
        elif tag == "YGd":
            metals = ("Zr", "Hf", "Ce", "Y", "Gd")
        elif tag == "GdYb":
            metals = ("Zr", "Hf", "Ce", "Gd", "Yb")
        elif tag == "YLa":
            metals = ("Zr", "Hf", "Ce", "Y", "La")
        else:
            continue
        sc = scatter_row("-".join(metals), elements, cn)
        rec = {
            **{k: g[k] for k in g},
            "metals": "-".join(metals),
            **sc,
        }
        rows.append(rec)
    return pd.DataFrame(rows)


def merge_holdout(args: argparse.Namespace) -> None:
    compete = resolve(args.compete)
    order = resolve(args.order_unmix)
    hc = resolve(args.holdout_compete)
    ho = resolve(args.holdout_order)
    if not hc.is_file() or not ho.is_file():
        raise SystemExit(f"Holdout tables missing: {hc} / {ho}")
    c_main = pd.read_csv(compete)
    c_h = pd.read_csv(hc)
    c_all = pd.concat([c_main, c_h], ignore_index=True)
    subset = [c for c in ("metals", "delta_O", "prototype") if c in c_all.columns]
    if not subset:
        subset = ["metals", "delta_O"] if "delta_O" in c_all.columns else ["metals"]
    c_all = c_all.drop_duplicates(subset=subset, keep="last")
    c_all.to_csv(compete, index=False)
    print(f"Merged compete -> {compete} ({len(c_all)} rows)")

    o_main = pd.read_csv(order)
    o_h = pd.read_csv(ho)
    o_all = pd.concat([o_main, o_h], ignore_index=True).drop_duplicates(
        subset=["metals"], keep="last"
    )
    o_all.to_csv(order, index=False)
    print(f"Merged order -> {order} ({len(o_all)} rows)")


def main() -> None:
    args = parse_args()
    if args.merge_holdout:
        merge_holdout(args)
        return

    energy_path = resolve(args.energy)
    if not energy_path.is_file():
        raise SystemExit(f"Missing {energy_path}")
    df = pd.read_csv(energy_path)
    df = df[df["n"].astype(int) == int(args.n)].copy()
    if "re_tag" not in df.columns:
        df["re_tag"] = df["metals"].map(re_tag)

    out = resolve(args.out)
    out.mkdir(parents=True, exist_ok=True)

    loo = leave_one_out(df)
    loo_path = out / "energy_loo.csv"
    loo.to_csv(loo_path, index=False)
    print(f"Wrote {loo_path}")
    print(loo.to_string(index=False))

    tds = tds_table(df)
    tds_path = out / "tds_sinter.csv"
    tds.to_csv(tds_path, index=False)
    print(f"Wrote {tds_path}")

    data = load_data(args.data)
    gild = gild_kappa(data["elements"])
    gild_path = out / "gild_kappa.csv"
    gild.to_csv(gild_path, index=False)
    print(f"Wrote {gild_path}")
    print(gild[["re_tag", "gild_id", "single_phase", "kappa_WmK", "rel_density_pct", "gamma_M"]].to_string(index=False))

    n5_loo = loo[loo["n"] == 5] if not loo.empty else loo
    n_fail = int((~n5_loo["held_out_pass_loo"]).sum()) if not n5_loo.empty else 0
    dyer_ok = (
        bool(n5_loo["DyEr_pass_loo"].all())
        if not n5_loo.empty and "DyEr_pass_loo" in n5_loo.columns
        else None
    )
    dense = gild[gild["kappa_WmK"].notna() & (gild["rel_density_pct"] >= 90)]
    summary = {
        "n5_loo_labeled": int(len(n5_loo)),
        "n5_loo_fail": n_fail,
        "n5_loo_fail_tags": n5_loo.loc[~n5_loo["held_out_pass_loo"], "held_out"].tolist()
        if not n5_loo.empty
        else [],
        "DyEr_survives_every_n5_loo": dyer_ok,
        "TS_n5_1773K_meV": ts_config_meV(5, 1773.0),
        "TSunmix_n5_1773K_meV": ts_unmix_meV(5, 1773.0),
        "gild_dense_kappa_vs_gamma_M": [
            {
                "re_tag": r["re_tag"],
                "kappa_WmK": r["kappa_WmK"],
                "gamma_M": r["gamma_M"],
            }
            for _, r in dense.iterrows()
        ],
        "note": (
            "LOO uses experimental.single_phase only. Energy box is an envelope, "
            "not a classifier: setters fail their own LOO box. "
            "dF = dE - TΔS at 1273/1773 K; S_ord=0 is the maximum disorder advantage. "
            "Gild 2018 Table 1 TDTR. RANK_COL unchanged."
        ),
    }
    (out / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
