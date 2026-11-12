"""缺陷萤石可合成性筛选：pass_gate → ΔE≤kT → radius_SD_A / ρ_F.

ρ_F = sqrt(1/2 * ((σ_Ei/w_σ)^2 + (ΔE_threat/w_H)^2))
ΔE_threat = max(ΔE_order, ΔE_unmix, 0)：萤石已经更低时焓项为 0，避免负 ΔE 平方惩罚。
w_H = k_B T（1000 °C hold，与竞相表同一把尺）；w_σ = 池内补偿 δ 萤石 σ_Ei 中位数。
XRD 只贴标签。Yb 算 ρ 但不进 ρ 名次。不改 pass_gate，不用四格子 Dicks。

    python scripts/he_ceramic_dicks_fluorite_screen.py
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

from he_ceramic_dicks_common import json_ready, rho_dicks  # noqa: E402
from he_ceramic_fluorite_sqs import parse_metals_token  # noqa: E402
from he_ceramic_screen import (  # noqa: E402
    DEFAULT_DATA,
    RANK_COL,
    SCREEN_EXCLUDE_DEFAULT,
    kT_sinter_meV,
    load_data,
)

GATE = ROOT / "outputs" / "he_ceramic_screen" / "full_c15_n5" / "ranked_n5_cn8.csv"
ORDER = (
    ROOT / "outputs" / "he_ceramic_screen" / "fluorite_delta_pyro_ctype" / "ranked_order_unmix.csv"
)
SIGMA = ROOT / "outputs" / "he_ceramic_screen" / "dicks_sigma" / "ranked_sigma_ei.csv"
DEFAULT_OUT = ROOT / "outputs" / "he_ceramic_screen" / "dicks_fluorite_screen"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=DEFAULT_DATA)
    p.add_argument("--gate", type=Path, default=GATE)
    p.add_argument("--order", type=Path, default=ORDER)
    p.add_argument("--sigma", type=Path, default=SIGMA)
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument(
        "--t-hold",
        type=float,
        default=None,
        help="Hold temperature in K. Default: screen kT (1000 C).",
    )
    return p.parse_args()


def pool_set(data: dict) -> set[str]:
    exclude = set(data.get("_screen_exclude") or SCREEN_EXCLUDE_DEFAULT)
    return {k for k in data["elements"] if k not in exclude}


def in_pool(metals: str, pool: set[str]) -> bool:
    return all(m in pool for m in str(metals).split("-"))


def main() -> None:
    args = parse_args()
    data = load_data(args.data)
    pool = pool_set(data)
    t_k = float(args.t_hold) if args.t_hold is not None else None
    kT = kT_sinter_meV() if t_k is None else kT_sinter_meV(t_k)
    out = Path(args.out)
    out = out.resolve() if out.is_absolute() else (ROOT / out).resolve()
    out.mkdir(parents=True, exist_ok=True)

    gate = pd.read_csv(args.gate)
    gate = gate[gate["pass_gate"].astype(bool)].copy()
    gate = gate[gate["metals"].map(lambda s: in_pool(s, pool))].copy()
    keep_g = [
        c
        for c in (
            "metals",
            "formula",
            "n",
            "n_F",
            "radius_SD_A",
            "delta_r_pct",
            "exp_label",
            "has_Yb",
            "has_Ce",
            "pitike_mu_meV",
            "pass_gate",
        )
        if c in gate.columns
    ]
    work = gate[keep_g].drop_duplicates("metals")

    ou = pd.read_csv(args.order)
    ou = ou.drop_duplicates("metals", keep="first")
    ou_cols = [
        c
        for c in (
            "dE_order_meV",
            "dE_unmix_meV",
            "dE_max_meV",
            "pass_order",
            "pass_unmix",
            "pass_ou",
            "rank_eligible",
            "delta_O",
            "x_host",
            "x_re",
            "kT_meV",
        )
        if c in ou.columns
    ]
    work = work.merge(ou[["metals"] + ou_cols], on="metals", how="left")

    sig = pd.read_csv(args.sigma)
    sig = sig[sig["source"] == "delta_fluorite"].drop_duplicates("metals", keep="first")
    sig = sig.rename(
        columns={
            "sigma_Ei_meV": "sigma_Ei_meV",
            "sigma_bond_A": "sigma_bond_A",
            "o_per_cation": "o_per_cation_delta",
        }
    )
    s_cols = [c for c in ("sigma_Ei_meV", "sigma_bond_A", "o_per_cation_delta") if c in sig.columns]
    work = work.merge(sig[["metals"] + s_cols], on="metals", how="left")

    pool_sigma = work.loc[work["sigma_Ei_meV"].notna(), "sigma_Ei_meV"]
    w_sigma = float(pool_sigma.median()) if len(pool_sigma) else float("nan")
    w_H = float(kT)

    def threat(row) -> float:
        vals = []
        for col in ("dE_order_meV", "dE_unmix_meV"):
            v = row.get(col)
            if v == v and v is not None:
                vals.append(float(v))
        if not vals:
            return float("nan")
        return max(max(vals), 0.0)

    work["kT_meV"] = w_H
    work["w_sigma_meV"] = w_sigma
    work["dE_threat_meV"] = work.apply(threat, axis=1)
    work["rho_F"] = [
        rho_dicks(s / 1000.0, h / 1000.0, w_sigma / 1000.0, w_H / 1000.0)
        if s == s and h == h and w_sigma == w_sigma
        else float("nan")
        for s, h in zip(work["sigma_Ei_meV"], work["dE_threat_meV"])
    ]
    work["has_energy"] = work["dE_order_meV"].notna() & work["dE_unmix_meV"].notna()
    work["has_sigma"] = work["sigma_Ei_meV"].notna()
    # 能量门槛：与竞相表 pass_ou 一致；缺表则用 kT 现算。
    if "pass_ou" in work.columns:
        energy_pass = work["pass_ou"].fillna(False).astype(bool)
        missing = work["has_energy"] & work["pass_ou"].isna()
        energy_pass = energy_pass | (
            missing
            & (work["dE_order_meV"] <= w_H)
            & (work["dE_unmix_meV"] <= w_H)
        )
    else:
        energy_pass = (
            work["has_energy"]
            & (work["dE_order_meV"] <= w_H)
            & (work["dE_unmix_meV"] <= w_H)
        )
    work["pass_energy"] = energy_pass
    work["pass_screen"] = work["pass_gate"].astype(bool) & work["pass_energy"]
    work["rank_rho_eligible"] = work["pass_screen"] & work["has_sigma"] & (work["has_Yb"].fillna(0).astype(int) == 0)

    work = work.sort_values(
        ["pass_screen", RANK_COL],
        ascending=[False, True],
        kind="mergesort",
    ).reset_index(drop=True)
    work.insert(0, "rank_SD", np.arange(1, len(work) + 1))
    passed = work[work["pass_screen"]].copy().reset_index(drop=True)
    passed.insert(0, "rank_screen_SD", np.arange(1, len(passed) + 1))
    work = work.merge(passed[["metals", "rank_screen_SD"]], on="metals", how="left")
    rho_ok = (
        work[work["rank_rho_eligible"]]
        .sort_values("rho_F", kind="mergesort")
        .reset_index(drop=True)
    )
    rho_ok.insert(0, "rank_rho_F", np.arange(1, len(rho_ok) + 1))
    work = work.merge(rho_ok[["metals", "rank_rho_F"]], on="metals", how="left")
    passed = work[work["pass_screen"]].sort_values("rank_screen_SD").reset_index(drop=True)
    rho_ok = work[work["rank_rho_eligible"]].sort_values("rank_rho_F").reset_index(drop=True)

    all_path = out / "ranked_pool.csv"
    sd_path = out / "ranked_pass_energy_SD.csv"
    rho_path = out / "ranked_pass_energy_rhoF.csv"
    work.to_csv(all_path, index=False)
    passed.to_csv(sd_path, index=False)
    rho_ok.to_csv(rho_path, index=False)

    xrd = work[work["exp_label"].isin(("single_phase", "multi_phase"))][
        [
            c
            for c in (
                "metals",
                "exp_label",
                "n_F",
                "radius_SD_A",
                "sigma_Ei_meV",
                "dE_order_meV",
                "dE_unmix_meV",
                "dE_threat_meV",
                "rho_F",
                "pass_energy",
                "rank_screen_SD",
                "rank_rho_F",
            )
            if c in work.columns
        ]
    ]
    xrd.to_csv(out / "xrd_holdout.csv", index=False)

    n_pool = int(len(work))
    n_energy = int(work["has_energy"].sum())
    n_pass = int(work["pass_screen"].sum())
    n_rho = int(work["rank_rho_eligible"].sum())
    n_sigma_miss = int((work["pass_energy"] & ~work["has_sigma"]).sum())
    summary = {
        "pool": sorted(pool),
        "n_pool_pass_gate": n_pool,
        "n_with_energy": n_energy,
        "n_pass_energy": n_pass,
        "n_rho_eligible": n_rho,
        "n_pass_energy_missing_sigma": n_sigma_miss,
        "n_F_pass_energy": passed["n_F"].value_counts().sort_index().to_dict() if len(passed) else {},
        "kT_meV": w_H,
        "w_sigma_meV": w_sigma,
        "w_note": (
            "w_H = k_B T at 1000 C hold (same as order_unmix). "
            "w_σ = median compensating-δ fluorite σ_Ei in the pool. "
            "Not fitted to XRD singles. ΔE_threat = max(ΔE_order, ΔE_unmix, 0)."
        ),
        "rank": (
            "Primary rank among pass_energy: radius_SD_A ascending. "
            "Secondary table: ρ_F ascending, Yb excluded from ρ rank."
        ),
        "not_rewriting_pass_gate": True,
        "xrd_holdout": True,
    }
    (out / "summary.json").write_text(
        json.dumps(json_ready(summary), indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(json_ready(summary), indent=2, ensure_ascii=False), flush=True)
    print(f"Wrote {all_path}", flush=True)
    print(f"Wrote {sd_path}  n={n_pass}", flush=True)
    print(f"Wrote {rho_path}  n={n_rho}", flush=True)
    if not xrd.empty:
        print("XRD hold-out:", flush=True)
        print(xrd.to_string(index=False), flush=True)


if __name__ == "__main__":
    main()
