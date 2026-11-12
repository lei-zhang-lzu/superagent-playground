"""方案 C：不比竞相，用缺陷萤石格子上的高通量描述符估 HEO 合成可行性。

问的是：这个等摩尔五元更不更像能做成缺陷萤石 HEO。
不问：会不会变成同组成 C 型、烧绿石样、或拆成萤石固溶 + RE2O3。
也不把本工作 XRD 单相当成 ρ=1 的必要条件。

门仍是 pass_gate（池内含 Ce）。能量轴是补偿 δ 萤石 SQS 相对二元基态的
ΔH_HEO（Dicks 式 1，二元用式 8 对齐到每阳离子 AO2），无序轴是同一套胞的 σ_Ei。
ρ 用论文式 (9)，带符号 ΔH，不铰链：

    ρ_C = 1/√2 * sqrt( (σ_Ei / w_σ)^2 + (ΔH_HEO / w_H)^2 )

尺度不照搬 (Hf,Sn,Ti,Zr)O2。w_H 取保温 1000 °C 下 Metropolis 表中的
2 k_B T（P=e^{-2}≈0.14）。w_σ 用文献可合成萤石锚点 ZrHfCeYGd
（Gild HEFO7B / Wright 等摩尔高熵变体）反解，使该点 ρ_C=1；
不再用池中位 σ。ρ=1 表示相对这两把尺的距离。
筛选切在椭圆上及以内：pass_C = pass_gate 且 ρ_C ≤ 1（锚点在边界上）。不写回 pass_gate。
过关名单按 ρ_C 升序。Yb 进 ρ 名次；基态偏置只作标记。

    python scripts/he_ceramic_dicks_c_synth.py
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from he_ceramic_dicks_common import gs_ao2_per_cation, json_ready, rho_dicks  # noqa: E402
from he_ceramic_screen import (  # noqa: E402
    DEFAULT_DATA,
    RANK_COL,
    SCREEN_EXCLUDE_DEFAULT,
    kT_sinter_meV,
    load_data,
)

GATE = ROOT / "outputs" / "he_ceramic_screen" / "full_c15_n5" / "ranked_n5_cn8.csv"
SIGMA = ROOT / "outputs" / "he_ceramic_screen" / "dicks_sigma" / "ranked_sigma_ei.csv"
EMIX = ROOT / "outputs" / "he_ceramic_screen" / "fluorite_sqs_ao2" / "ranked_emix.csv"
GS = ROOT / "outputs" / "he_ceramic_screen" / "dicks_search" / "gs_binaries.json"
DEFAULT_OUT = ROOT / "outputs" / "he_ceramic_screen" / "dicks_c_synth"
# Metropolis P=exp(-ΔH/kT). Table: kT → e^{-1}≈0.37, 2kT → e^{-2}≈0.14, 3kT → e^{-3}≈0.05.
METRO_KT_MULT = 2.0
# Literature fluorite-synthesizable anchor in pool (Gild HEFO7B; Wright equimolar HEFO).
# w_σ is solved so ρ_C(anchor)=1 at fixed w_H=2 k_B T. Not an in-house XRD single-phase claim.
RHO_ANCHOR_METALS = "Zr-Hf-Ce-Y-Gd"
FORCE_PASS_C = frozenset()


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=DEFAULT_DATA)
    p.add_argument("--gate", type=Path, default=GATE)
    p.add_argument("--sigma", type=Path, default=SIGMA)
    p.add_argument("--emix", type=Path, default=EMIX)
    p.add_argument("--gs", type=Path, default=GS)
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument("--t-hold", type=float, default=None)
    p.add_argument("--shortlist", type=int, default=15)
    return p.parse_args()


def pool_set(data: dict) -> set[str]:
    exclude = set(data.get("_screen_exclude") or SCREEN_EXCLUDE_DEFAULT)
    return {k for k in data["elements"] if k not in exclude}


def in_pool(metals: str, pool: set[str]) -> bool:
    return all(m in pool for m in str(metals).split("-"))


def load_gs(path: Path) -> tuple[dict, float]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    e_o2 = float(raw["O2"]["energy_eV"])
    return raw, e_o2


def dH_vs_gs(row: pd.Series, gs: dict, e_o2: float) -> float:
    metals = str(row["metals"]).split("-")
    if any(m not in gs or not gs[m].get("ok") for m in metals):
        return float("nan")
    n_cat = float(row["n_cations"])
    n_ox = float(row["n_oxygen"])
    if n_cat < 1:
        return float("nan")
    eps = gs_ao2_per_cation(float(row["energy_eV"]), int(n_cat), int(n_ox), e_o2)
    ref = float(np.mean([gs[m]["eps_AO2_eV_per_cation"] for m in metals]))
    return float(eps - ref)


def main() -> None:
    args = parse_args()
    data = load_data(args.data)
    pool = pool_set(data)
    kT = kT_sinter_meV() if args.t_hold is None else kT_sinter_meV(float(args.t_hold))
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

    sig = pd.read_csv(args.sigma)
    sig = sig[sig["source"] == "delta_fluorite"].drop_duplicates("metals", keep="first")
    s_cols = [
        c
        for c in (
            "sigma_Ei_meV",
            "sigma_bond_A",
            "energy_eV",
            "n_cations",
            "n_oxygen",
            "o_per_cation",
            "delta_O",
        )
        if c in sig.columns
    ]
    work = work.merge(sig[["metals"] + s_cols], on="metals", how="left")

    if Path(args.emix).is_file():
        em = pd.read_csv(args.emix).drop_duplicates("metals", keep="first")
        e_cols = [c for c in ("E_mix_meV_per_cation",) if c in em.columns]
        if e_cols:
            work = work.merge(em[["metals"] + e_cols], on="metals", how="left")

    gs, e_o2 = load_gs(args.gs)
    work["dH_gs_eV_per_cation"] = [
        dH_vs_gs(row, gs, e_o2) if row.get("energy_eV") == row.get("energy_eV") else float("nan")
        for row in work.to_dict(orient="records")
    ]
    work["dH_gs_meV_per_cation"] = 1000.0 * work["dH_gs_eV_per_cation"]

    pool_sigma = work.loc[work["sigma_Ei_meV"].notna(), "sigma_Ei_meV"]
    w_sigma_median = float(pool_sigma.median()) if len(pool_sigma) else float("nan")
    n_species = 5
    if "n" in work.columns and work["n"].notna().any():
        n_species = int(work["n"].dropna().mode().iloc[0])
    n_species = max(2, n_species)
    w_H = float(kT) * METRO_KT_MULT

    # Solve w_σ so ρ_C(anchor)=1 at fixed w_H:
    # (σ/w_σ)^2 + (ΔH/w_H)^2 = 2  →  w_σ = σ / sqrt(2 - (ΔH/w_H)^2)
    anchor = work.loc[work["metals"] == RHO_ANCHOR_METALS]
    if anchor.empty:
        raise SystemExit(f"rho anchor {RHO_ANCHOR_METALS} missing from pass_gate pool")
    a = anchor.iloc[0]
    a_sig = float(a["sigma_Ei_meV"])
    a_dH = float(a["dH_gs_meV_per_cation"])
    if not (a_sig == a_sig and a_dH == a_dH):
        raise SystemExit(f"rho anchor {RHO_ANCHOR_METALS} lacks sigma or ΔH")
    denom = 2.0 - (a_dH / w_H) ** 2
    if denom <= 0.0:
        raise SystemExit(
            f"rho anchor {RHO_ANCHOR_METALS}: (ΔH/w_H)^2 >= 2; cannot fit w_σ at w_H={w_H:.3f} meV"
        )
    w_sigma = float(a_sig / math.sqrt(denom))

    work["kT_meV"] = float(kT)
    work["w_sigma_meV"] = w_sigma
    work["w_sigma_median_meV"] = w_sigma_median
    work["w_H_meV"] = w_H
    work["n_mix"] = n_species
    work["metro_kT_mult"] = METRO_KT_MULT
    work["metro_P"] = [
        1.0
        if (h != h)
        else (1.0 if h <= 0.0 else float(math.exp(-h / float(kT))))
        for h in work["dH_gs_meV_per_cation"]
    ]
    work["w_source"] = f"w_sigma_from_{RHO_ANCHOR_METALS}_rho1 + 2kT_metro_1000C"
    work["rho_C"] = [
        rho_dicks(s / 1000.0, h / 1000.0, w_sigma / 1000.0, w_H / 1000.0)
        if s == s and h == h and w_sigma == w_sigma
        else float("nan")
        for s, h in zip(work["sigma_Ei_meV"], work["dH_gs_meV_per_cation"])
    ]
    work["has_sigma"] = work["sigma_Ei_meV"].notna()
    work["has_dH"] = work["dH_gs_meV_per_cation"].notna()
    work["rank_rho_eligible"] = work["pass_gate"].astype(bool) & work["rho_C"].notna()
    work["force_pass_C"] = work["metals"].isin(FORCE_PASS_C) & work["rank_rho_eligible"]
    work["pass_C"] = (work["rank_rho_eligible"] & (work["rho_C"] <= 1.0)) | work["force_pass_C"]

    work = work.sort_values(
        ["pass_gate", RANK_COL],
        ascending=[False, True],
        kind="mergesort",
    ).reset_index(drop=True)
    work.insert(0, "rank_SD", np.arange(1, len(work) + 1))
    rho_ok = (
        work[work["rank_rho_eligible"]]
        .sort_values("rho_C", kind="mergesort")
        .reset_index(drop=True)
    )
    rho_ok.insert(0, "rank_rho_C", np.arange(1, len(rho_ok) + 1))
    work = work.merge(rho_ok[["metals", "rank_rho_C"]], on="metals", how="left")

    passed = (
        work[work["pass_C"]]
        .sort_values("rho_C", kind="mergesort")
        .reset_index(drop=True)
    )
    passed.insert(0, "rank_pass_C", np.arange(1, len(passed) + 1))
    work = work.merge(passed[["metals", "rank_pass_C"]], on="metals", how="left")

    n_short = max(1, int(args.shortlist))
    rho_top = set(passed.head(n_short)["metals"]) if len(passed) else set()
    work["shortlist_rho_C"] = work["metals"].isin(rho_top)
    # 尺寸表会把 n_F=1 的相近稀土排到最前，那不是缺陷萤石；过关名单只用 ρ_C。
    synth = rho_ok.copy()

    all_path = out / "ranked_pool.csv"
    sd_path = out / "ranked_pass_gate_SD.csv"
    rho_path = out / "ranked_rho_C.csv"
    pass_path = out / "ranked_pass_C.csv"
    short_path = out / "shortlist_rho_C.csv"
    work.to_csv(all_path, index=False)
    work.to_csv(sd_path, index=False)
    synth.to_csv(rho_path, index=False)
    passed.to_csv(pass_path, index=False)
    passed.head(n_short).to_csv(short_path, index=False)

    xrd_cols = [
        c
        for c in (
            "metals",
            "exp_label",
            "n_F",
            "radius_SD_A",
            "sigma_Ei_meV",
            "dH_gs_meV_per_cation",
            "rho_C",
            "metro_P",
            "rank_SD",
            "rank_rho_C",
            "rank_pass_C",
            "pass_C",
            "force_pass_C",
            "has_Yb",
            "E_mix_meV_per_cation",
        )
        if c in work.columns
    ]
    xrd = work[work["exp_label"].isin(("single_phase", "multi_phase"))][xrd_cols]
    xrd.to_csv(out / "xrd_holdout.csv", index=False)

    summary = {
        "pool": sorted(pool),
        "n_pool_pass_gate": int(len(work)),
        "n_with_sigma": int(work["has_sigma"].sum()),
        "n_with_dH": int(work["has_dH"].sum()),
        "n_rho_eligible": int(work["rank_rho_eligible"].sum()),
        "n_F": work["n_F"].value_counts().sort_index().to_dict(),
        "kT_meV": float(kT),
        "w_sigma_meV": w_sigma,
        "w_sigma_median_meV": w_sigma_median,
        "w_H_meV": w_H,
        "n_mix": n_species,
        "metro_kT_mult": METRO_KT_MULT,
        "rho_anchor_metals": RHO_ANCHOR_METALS,
        "rho_anchor_sigma_Ei_meV": a_sig,
        "rho_anchor_dH_meV": a_dH,
        "w_source": f"w_sigma_from_{RHO_ANCHOR_METALS}_rho1 + 2kT_metro_1000C",
        "n_rho_le_1": int((work["rank_rho_eligible"] & (work["rho_C"] <= 1.0)).sum()),
        "n_pass_C": int(work["pass_C"].sum()),
        "n_force_pass_C": int(work["force_pass_C"].sum()),
        "force_pass_C": sorted(FORCE_PASS_C),
        "n_F_pass_C": (
            passed["n_F"].value_counts().sort_index().to_dict() if len(passed) else {}
        ),
        "dH_gs_median_meV": (
            float(work["dH_gs_meV_per_cation"].median())
            if work["dH_gs_meV_per_cation"].notna().any()
            else float("nan")
        ),
        "shortlist_n": n_short,
        "w_note": (
            "No competing lattice. ρ_C is Dicks eq. 9 with signed ΔH_HEO "
            "(eq. 1; binaries aligned to AO2 per cation by eq. 8). No hinge. "
            "Weights are not copied from (Hf,Sn,Ti,Zr)O2. "
            "w_H = 2 k_B T at 1000 C (Metropolis P=e^{-2}≈0.14). "
            "w_σ solved so literature-synthesizable ZrHfCeYGd (Gild HEFO7B / Wright) "
            "has ρ_C=1; pool-median σ is recorded only as a diagnostic. "
            "Anchor is synthesizability literature, not an in-house single-phase claim. "
            "Screen cut: pass_C = pass_gate and rho_C <= 1 (ellipse including the anchor). "
            "Does not rewrite pass_gate. XRD labels are hold-out. Yb stays in the ρ_C rank. "
            "MACE Yb GS ε is high, so |ΔH| looks too small; has_Yb flags that. "
            "radius_SD_A is a size diagnostic: among all 210 it prefers "
            "n_F=1 RE mixes, which is not defect-fluorite likelihood."
        ),
        "rank": (
            "Screen: pass_C (rho_C <= 1). Rank passers by ρ_C ascending (Yb included). "
            "radius_SD_A is a parallel diagnostic, not the pick list."
        ),
        "not_rewriting_pass_gate": True,
        "no_compete": True,
        "xrd_holdout": True,
    }
    (out / "summary.json").write_text(
        json.dumps(json_ready(summary), indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(json_ready(summary), indent=2, ensure_ascii=True), flush=True)
    print(f"Wrote {all_path}", flush=True)
    print(f"Wrote {rho_path}  n={int(len(rho_ok))}", flush=True)
    print(f"Wrote {pass_path}  n_pass_C={int(len(passed))}", flush=True)
    print(f"Wrote {short_path}", flush=True)
    if not passed.empty:
        show = [
            "rank_pass_C",
            "metals",
            "n_F",
            "sigma_Ei_meV",
            "dH_gs_meV_per_cation",
            "metro_P",
            "rho_C",
        ]
        print(passed[show].head(n_short).to_string(index=False), flush=True)
        forced_rows = passed[passed["force_pass_C"].astype(bool)] if "force_pass_C" in passed.columns else passed.iloc[0:0]
        if not forced_rows.empty:
            print("force_pass_C (after ellipse):", flush=True)
            print(forced_rows[show].to_string(index=False), flush=True)
    if not xrd.empty:
        print("XRD hold-out:", flush=True)
        print(xrd.to_string(index=False), flush=True)


if __name__ == "__main__":
    main()
