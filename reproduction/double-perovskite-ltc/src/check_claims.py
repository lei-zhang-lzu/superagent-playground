#!/usr/bin/env python3
"""Check the numerical claims in Anam et al., Adv. Sci. 13, e15766 (2026).

The Elemental-SDNNFF weights and the 9709-structure conductivity table
are not released as code or as a machine-readable file. This script
recomputes relations that the main text states explicitly.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
RESULTS = PKG / "results"

# Main-text values. Units are eV or W m^-1 K^-1 unless noted.
KAPPA_P = 0.018
KAPPA_C = 0.053
KAPPA_TOTAL = 0.071
KAPPA_AGOS = 0.063
KAPPA_MD = 0.072
KAPPA_700K = 0.035
AIR_300K = 0.026  # dry air, standard value near 300 K
AIR_700K_PAPER = 0.05
N_SCREENED = 9709
N_STABLE = 1597
N_ULTRALOW = 47
N_IFC_COMPARE = 118
N_KAPPA_COMPARE = 100
N_FORCE_TEST = 6157
SUPERCELL = 6
ATOMS_PER_PRIMITIVE = 10  # ABC2D6
PAPER_SUPERCELL_ATOMS = 2160
BANDGAP_EV = 0.35
OQMD_BANDGAP_EV = 0.418
FORCE_RMSE_MEV_A = 55.1
FORCE_R2 = 0.98
IFC2_RMSE = 0.13
IFC3_RMSE = 0.95
KAPPA_LOG_MAE = 0.204


def check(name: str, ok: bool, detail: str) -> dict:
    return {"name": name, "ok": ok, "detail": detail}


def main() -> int:
    kappa_sum = KAPPA_P + KAPPA_C
    off_diagonal_pct = 100.0 * KAPPA_C / KAPPA_TOTAL
    air_ratio = KAPPA_TOTAL / AIR_300K
    md_abs_diff = abs(KAPPA_MD - KAPPA_TOTAL)
    supercell_atoms = SUPERCELL ** 3 * ATOMS_PER_PRIMITIVE
    stable_pct = 100.0 * N_STABLE / N_SCREENED
    # 70% of the reported MD total, for comparison with the printed kappa_c ~ 0.5.
    md_kappa_c_if_70pct = 0.70 * KAPPA_MD

    checks = [
        check(
            "kappa_p + kappa_c equals the reported total",
            abs(kappa_sum - KAPPA_TOTAL) < 5e-4,
            f"{KAPPA_P} + {KAPPA_C} = {kappa_sum:.3f}; paper total {KAPPA_TOTAL}",
        ),
        check(
            "off-diagonal share is about 70 percent",
            abs(off_diagonal_pct - 70.0) < 5.0,
            f"{KAPPA_C} / {KAPPA_TOTAL} = {off_diagonal_pct:.1f}% (paper: approximately 70% at 300 K)",
        ),
        check(
            "300 K total is about three times dry air",
            abs(air_ratio - 3.0) < 0.4,
            f"{KAPPA_TOTAL} / {AIR_300K} = {air_ratio:.2f} (paper: just 3 times air)",
        ),
        check(
            "DynaPhoPy total matches the ShengBTE total",
            md_abs_diff <= 0.002,
            f"|{KAPPA_MD} - {KAPPA_TOTAL}| = {md_abs_diff:.3f} W m^-1 K^-1",
        ),
        check(
            "6x6x6 primitive supercell has 2160 atoms",
            supercell_atoms == PAPER_SUPERCELL_ATOMS,
            f"{SUPERCELL}^3 x {ATOMS_PER_PRIMITIVE} = {supercell_atoms}",
        ),
        check(
            "700 K total is below the paper's air value",
            KAPPA_700K < AIR_700K_PAPER,
            f"{KAPPA_700K} < {AIR_700K_PAPER} W m^-1 K^-1",
        ),
        check(
            "Cs2HgPtCl6 is strictly the lowest quoted 4-phonon total",
            KAPPA_TOTAL < KAPPA_AGOS,
            f"Cs2HgPtCl6 {KAPPA_TOTAL} vs Cs2AgOsBr6 {KAPPA_AGOS}",
        ),
        check(
            "printed DynaPhoPy kappa_c is 70 percent of the printed total",
            abs(0.5 - md_kappa_c_if_70pct) < 0.02,
            f"paper prints kappa_c ~ 0.5 and ~70% of the total; 70% of {KAPPA_MD} is {md_kappa_c_if_70pct:.3f}",
        ),
    ]

    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "checks.json").write_text(json.dumps(checks, indent=2))

    lines = [
        "# Reproduction report",
        "",
        "**Paper:** M. Z. Anam, A. Rodriguez, R. Rurali, M. Hu, *Machine learning "
        "discovery of record-low lattice thermal conductivity in double perovskites*, "
        "Advanced Science **13**, e15766 (2026), doi:10.1002/advs.202515766.",
        "",
        "Elemental-SDNNFF was not retrained, and ShengBTE was not rerun. The "
        "authors state that the supporting data are in the supplementary Word "
        "file (`advs73904-sup-0001-SuppMat.docx`), including Table S1 for the "
        f"{N_ULTRALOW} ultralow-conductivity structures. That file is not a "
        "versioned dataset, so the checks below use only numbers printed in "
        "the main text.",
        "",
        "## Screening counts stated in the text",
        "",
        f"- {N_SCREENED} cubic Fm-3m double perovskites from OQMD, {N_STABLE} "
        f"dynamically stable ({stable_pct:.1f}%), imaginary-frequency cutoff −0.01 THz.",
        f"- Force test on {N_FORCE_TEST} unseen configurations: RMSE "
        f"{FORCE_RMSE_MEV_A} meV/Å, R² {FORCE_R2}.",
        f"- Second- and third-order IFC RMSE on {N_IFC_COMPARE} structures: "
        f"{IFC2_RMSE} eV/Å² and {IFC3_RMSE} eV/Å³.",
        f"- log κ total MAE on {N_KAPPA_COMPARE} structures versus DFT: "
        f"{KAPPA_LOG_MAE} log(W m⁻¹ K⁻¹).",
        f"- {N_ULTRALOW} ML structures had κ total < 0.1 W m⁻¹ K⁻¹ with "
        "three-phonon scattering; the paper says none of those stayed below "
        "0.1 after a three-phonon DFT recalculation.",
        f"- Cs2HgPtCl6 band gap {BANDGAP_EV} eV in this work, {OQMD_BANDGAP_EV} eV in OQMD.",
        "",
        "## Relations recomputed from the printed Cs2HgPtCl6 numbers",
        "",
        "| check | result | detail |",
        "|---|---|---|",
    ]
    for item in checks:
        status = "holds" if item["ok"] else "does not hold"
        lines.append(f"| {item['name']} | {status} | {item['detail']} |")
    lines.extend(
        [
            "",
            "## Where the main text disagrees with itself",
            "",
            "The abstract and the conclusion call 0.071 W m⁻¹ K⁻¹ the record-low "
            "room-temperature conductivity and say Cs2HgPtCl6 is the lowest of "
            f"the {N_ULTRALOW} four-phonon calculations. The same section also "
            "prints Cs2AgOsBr6 at 0.063 W m⁻¹ K⁻¹. Those two statements cannot "
            "both be true. Table S1 is the place that would resolve the ordering, "
            "and it is not in a form this script can read.",
            "",
            "The DynaPhoPy paragraph says κc ∼ 0.5 W m⁻¹ K⁻¹ is almost 70% of "
            f"the total, and then gives the total as {KAPPA_MD} W m⁻¹ K⁻¹. "
            f"Seventy percent of {KAPPA_MD} is {md_kappa_c_if_70pct:.3f}, not 0.5. "
            "The ShengBTE split 0.018 + 0.053 = 0.071 does make the off-diagonal "
            f"part {off_diagonal_pct:.1f}% of the total, which is the "
            "“approximately 70%” stated for the four-phonon ShengBTE result.",
            "",
            f"Dry air near 300 K is about {AIR_300K} W m⁻¹ K⁻¹, so 0.071 is "
            f"{air_ratio:.2f} times that value. The paper describes this as "
            "just 3 times the conductivity of air. At 700 K the paper's own "
            f"air figure is about {AIR_700K_PAPER} W m⁻¹ K⁻¹, and 0.035 is below it.",
            "",
        ]
    )
    text = "\n".join(lines)
    (PKG / "REPORT.md").write_text(text)
    failed = [item["name"] for item in checks if not item["ok"]]
    print(text)
    print(f"wrote {PKG / 'REPORT.md'}")
    print(f"relations that do not hold: {len(failed)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
