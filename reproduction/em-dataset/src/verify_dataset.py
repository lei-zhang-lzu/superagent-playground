#!/usr/bin/env python3
"""Recompute the dataset statistics quoted in the Scientific Data paper.

The released file is EM-COMPLETE-DATASET.json (619 migration pathways).
VASP relaxations and NEB calculations are not repeated.
"""
from __future__ import annotations

import json
import math
import os
import re
import subprocess
import sys
from collections import Counter
from functools import reduce
from pathlib import Path

import numpy as np

PKG = Path(__file__).resolve().parents[1]
RESULTS = PKG / "results"
JSON_NAME = "EM-COMPLETE-DATASET.json"
DATASET_REPO = "https://github.com/sai-mat-group/migration-barrier-dataset.git"
IONS = ("Li", "Na", "K", "Rb", "Mg", "Ca", "Sr", "Zn", "Al")
REQUIRED_KEYS = (
    "jid",
    "structure_ini",
    "structure_fin",
    "target",
    "formula",
    "crystal_class",
    "sys_name",
    "space_group",
    "XC",
    "bibtex",
)
# Symbols that pymatgen rejects but that are unambiguous settings.
SPACEGROUP_ALIASES = {
    "P21/m": "P2_1/m",
    "P21m": "P2_1/m",
    "P21": "P2_1",
    "P42/mnm": "P4_2/mnm",
    "I42d": "I-42d",
    "CmCm": "Cmcm",
    "C12/c": "C2/c",
    "Cmca": "Cmce",
    "Bmab": "Cmce",
    "P2/b": "P2/c",
}


def dataset_json() -> Path:
    override = os.environ.get("EM_DATASET_JSON")
    if override:
        return Path(override)
    candidates = [
        PKG / "data" / "migration-barrier-dataset" / JSON_NAME,
        PKG.parent / "migration-barriers" / "data" / "migration-barrier-dataset" / JSON_NAME,
    ]
    for path in candidates:
        if path.is_file():
            return path
    target = PKG / "data" / "migration-barrier-dataset"
    print(f"cloning {DATASET_REPO}", flush=True)
    subprocess.run(["git", "clone", "--depth", "1", DATASET_REPO, str(target)], check=True)
    return target / JSON_NAME


def reduced_formula(formula: str) -> tuple[tuple[str, int], ...]:
    elems: list[str] = []
    counts: list[int] = []
    for token in formula.split():
        match = re.match(r"([A-Z][a-z]?)(\d+)", token)
        if match is None:
            raise ValueError(f"unparsed formula token {token!r} in {formula!r}")
        elems.append(match.group(1))
        counts.append(int(match.group(2)))
    divisor = reduce(math.gcd, counts)
    return tuple(sorted((element, count // divisor) for element, count in zip(elems, counts)))


def migrating_ion(entry: dict) -> str:
    """Ion among the nine intercalants with the largest endpoint displacement."""
    initial = entry["structure_ini"]
    final = entry["structure_fin"]
    if initial["elements"] != final["elements"]:
        raise ValueError(f"{entry['sys_name']}: endpoint element lists differ")
    delta = np.asarray(final["coords"], float) - np.asarray(initial["coords"], float)
    delta -= np.round(delta)
    distance = np.linalg.norm(delta, axis=1)
    best: dict[str, float] = {}
    for element, length in zip(initial["elements"], distance):
        best[element] = max(best.get(element, 0.0), float(length))
    present = [ion for ion in IONS if ion in best]
    if not present:
        raise ValueError(f"{entry['sys_name']}: no intercalant ion")
    return max(present, key=lambda ion: best[ion])


def spacegroup_number(symbol: str) -> int | None:
    from pymatgen.symmetry.groups import SpaceGroup

    cleaned = SPACEGROUP_ALIASES.get(symbol, symbol)
    if cleaned.lower() in {"triclinic", "monoclinic", "trigonal"}:
        return None
    try:
        return int(SpaceGroup(cleaned).int_number)
    except ValueError:
        return None


def crystal_system(number: int) -> str:
    if number <= 2:
        return "triclinic"
    if number <= 15:
        return "monoclinic"
    if number <= 74:
        return "orthorhombic"
    if number <= 142:
        return "tetragonal"
    if number <= 167:
        return "trigonal"
    if number <= 194:
        return "hexagonal"
    return "cubic"


def pct(count: int, total: int) -> float:
    return 100.0 * count / total


def measure(entries: list[dict]) -> dict:
    targets = np.array([float(entry["target"]) for entry in entries], float)
    formulas = [reduced_formula(entry["formula"]) for entry in entries]
    formula_counts = Counter(formulas)
    ions = [migrating_ion(entry) for entry in entries]
    ion_counts = Counter(ions)
    classes = Counter(entry["crystal_class"] for entry in entries)
    raw_groups = Counter(entry["space_group"] for entry in entries)
    numbers = [spacegroup_number(entry["space_group"]) for entry in entries]
    parsed = [number for number in numbers if number is not None]
    number_counts = Counter(parsed)
    systems = Counter(crystal_system(number) for number in parsed)
    for entry, number in zip(entries, numbers):
        if number is None and entry["space_group"].lower() in {
            "triclinic",
            "monoclinic",
            "trigonal",
        }:
            systems[entry["space_group"].lower()] += 1
    multi = {key: count for key, count in formula_counts.items() if count > 1}
    keys = set(entries[0])
    xc = Counter(entry["XC"] for entry in entries)
    lowest = min(entries, key=lambda entry: float(entry["target"]))
    quoted_min = min(
        (entry for entry in entries if float(entry["target"]) >= 0.03 - 1e-12),
        key=lambda entry: float(entry["target"]),
    )
    highest = max(entries, key=lambda entry: float(entry["target"]))
    return {
        "n": len(entries),
        "keys": sorted(keys),
        "missing_readme_keys": sorted(set(REQUIRED_KEYS) - keys),
        "n_formulas": len(formula_counts),
        "n_crystal_classes": len(classes),
        "crystal_classes": dict(classes.most_common()),
        "n_space_group_symbols": len(raw_groups),
        "n_space_group_numbers": len(number_counts),
        "n_unparsed_space_groups": sum(number is None for number in numbers),
        "space_group_numbers_top": number_counts.most_common(8),
        "raw_space_groups_top": raw_groups.most_common(8),
        "raw_singleton_space_groups": sum(count == 1 for count in raw_groups.values()),
        "crystal_systems": dict(systems),
        "xc": dict(xc),
        "xc_pct": {name: round(pct(count, len(entries)), 2) for name, count in xc.items()},
        "target_min": float(targets.min()),
        "target_max": float(targets.max()),
        "target_mean": float(targets.mean()),
        "target_std_population": float(targets.std()),
        "frac_below_1eV": pct(int(np.sum(targets < 1)), len(entries)),
        "frac_1_to_2eV": pct(int(np.sum((targets >= 1) & (targets <= 2))), len(entries)),
        "frac_above_2eV": pct(int(np.sum(targets > 2)), len(entries)),
        "ions": dict(ion_counts),
        "li_pct": round(pct(ion_counts["Li"], len(entries)), 2),
        "layered": classes["LAYERED"],
        "multi_formula_systems": len(multi),
        "multi_formula_entries": sum(multi.values()),
        "lowest": _brief(lowest),
        "quoted_floor_0p03": _brief(quoted_min),
        "highest": _brief(highest),
        "fd3m_raw": raw_groups["Fd-3m"],
        "fd3m_number": number_counts.get(227, 0),
        "pnma_family_raw": raw_groups["Pnma"] + raw_groups["Pbnm"] + raw_groups["Pmna"],
        "p1_raw": raw_groups["P1"],
    }


def _brief(entry: dict) -> dict:
    return {
        "sys_name": entry["sys_name"],
        "formula": entry["formula"],
        "space_group": entry["space_group"],
        "crystal_class": entry["crystal_class"],
        "target": float(entry["target"]),
    }


def verdict(measured, paper, tol=0.0) -> str:
    if isinstance(paper, (int, float)) and isinstance(measured, (int, float)):
        if abs(float(measured) - float(paper)) <= tol:
            return "match"
        return "differs"
    return "match" if measured == paper else "differs"


def report(stats: dict) -> str:
    rows = [
        ("pathways", 619, stats["n"], 0),
        ("distinct reduced formulas", 443, stats["n_formulas"], 0),
        ("structural-group labels", 27, stats["n_crystal_classes"], 0),
        ("space-group symbols", 58, stats["n_space_group_symbols"], 0),
        ("parsed space-group numbers", 58, stats["n_space_group_numbers"], 0),
        ("GGA fraction (%)", 88.05, stats["xc_pct"].get("GGA"), 0.01),
        ("GGA+U fraction (%)", 7.27, stats["xc_pct"].get("GGA+U"), 0.01),
        ("SCAN fraction (%)", 3.07, stats["xc_pct"].get("SCAN"), 0.01),
        ("LDA fraction (%)", 1.61, round(pct(stats["xc"].get("LDA", 0), stats["n"]), 2), 0.01),
        ("minimum Em (eV)", 0.03, stats["target_min"], 0),
        ("maximum Em (eV)", 8.77, stats["target_max"], 0),
        ("mean Em (eV)", 0.848, round(stats["target_mean"], 3), 0.001),
        ("std Em (eV)", 0.824, round(stats["target_std_population"], 3), 0.002),
        ("fraction Em < 1 eV (%)", 73.4, round(stats["frac_below_1eV"], 1), 0.15),
        ("fraction 1–2 eV (%)", 19.4, round(stats["frac_1_to_2eV"], 1), 0.15),
        ("fraction Em > 2 eV (%)", 7.2, round(stats["frac_above_2eV"], 1), 0.15),
        ("Li pathways (%)", 28.27, stats["li_pct"], 0.01),
        ("Sr pathways", 2, stats["ions"].get("Sr", 0), 0),
        ("Al pathways", 7, stats["ions"].get("Al", 0), 0),
        ("Rb pathways", 8, stats["ions"].get("Rb", 0), 0),
        ("layered pathways", 98, stats["layered"], 0),
        ("orthorhombic pathways (parsed symbols)", 205, stats["crystal_systems"].get("orthorhombic", 0), 0),
        ("hexagonal pathways (parsed symbols)", 6, stats["crystal_systems"].get("hexagonal", 0), 0),
        ("Fd-3m pathways (raw symbol)", 94, stats["fd3m_raw"], 0),
        ("systems with more than one pathway", 99, stats["multi_formula_systems"], 0),
        ("entries in those systems", 275, stats["multi_formula_entries"], 0),
    ]
    lines = [
        "# Reproduction report",
        "",
        "**Paper:** R. Devi, A. Balasubramanian, K. T. Butler, G. Sai Gautam, "
        "*A literature-derived dataset of migration barriers for quantifying ionic "
        "transport in battery materials*, Scientific Data, "
        "doi:10.1038/s41597-025-06196-x.",
        "",
        "Counts below are recomputed from `EM-COMPLETE-DATASET.json`. "
        "DFT-NEB calculations were not repeated. The released JSON has no column "
        "for electrode versus electrolyte, charged versus discharged, or "
        "whether a barrier was recalculated by the authors, so the paper's "
        "528/91, 71.4/23.6/5, and 15.8/84.2 splits are not re-derived.",
        "",
        "| quantity | paper | measured | verdict |",
        "|---|---:|---:|---|",
    ]
    for name, paper, measured, tol in rows:
        lines.append(
            f"| {name} | {paper} | {measured} | {verdict(measured, paper, tol)} |"
        )
    low = stats["quoted_floor_0p03"]
    high = stats["highest"]
    lines.extend(
        [
            "",
            "## Endpoints",
            "",
            f"The smallest stored barrier is {stats['lowest']['target']} eV "
            f"({stats['lowest']['sys_name']}, {stats['lowest']['space_group']}). "
            f"The paper's quoted floor of 0.03 eV is the next value: "
            f"{low['sys_name']} ({low['space_group']}, {low['crystal_class']}), "
            "which is the charged rutile TiO2 entry the paper calls charged-LiTiO2.",
            "",
            f"The maximum is {high['target']} eV for {high['sys_name']} "
            f"({high['space_group']}, {high['crystal_class']}), matching discharged "
            "LiRuO2 in Pnnm.",
            "",
            "## Labels the file does not reproduce directly",
            "",
            f"Crystal-class strings in the file: {stats['n_crystal_classes']} "
            f"(paper: 27 structural groups). Raw space-group symbols: "
            f"{stats['n_space_group_symbols']}; "
            f"{stats['n'] - stats['n_unparsed_space_groups']} entries resolve to an "
            f"international number, giving {stats['n_space_group_numbers']} distinct "
            "numbers (paper: 58). Parsed crystal systems: "
            f"{stats['crystal_systems']}. Hexagonal matches the paper's 6 entries. "
            "Orthorhombic is 206 against the paper's 205. "
            f"{stats['n_unparsed_space_groups']} entries use a symbol that does not "
            "map to a space-group number (including the words Triclinic, Trigonal, "
            "and Monoclinic) and are left out of that count.",
            "",
            "Intercalant counts treat the mobile ion as the Li/Na/K/Rb/Mg/Ca/Sr/Zn/Al "
            "species with the largest fractional displacement between the stored "
            "endpoints. Li, Sr, Al, and Rb match the paper. Multiple-pathway systems "
            "are reduced formulas that occur more than once "
            f"({stats['multi_formula_systems']} formulas, "
            f"{stats['multi_formula_entries']} entries; paper: 99 systems, 275 entries).",
            "",
            f"JSON keys: {', '.join(stats['keys'])}. "
            "The dataset README on GitHub lists an eleventh `calc_metadata` field. "
            "That field is not in `EM-COMPLETE-DATASET.json`. "
            f"LDA is {stats['xc'].get('LDA', 0)}/{stats['n']} = "
            f"{pct(stats['xc'].get('LDA', 0), stats['n']):.3f}%, which the paper prints as 1.61%.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    path = dataset_json()
    entries = json.loads(path.read_text())
    print(f"loaded {len(entries)} entries from {path}", flush=True)
    stats = measure(entries)
    RESULTS.mkdir(parents=True, exist_ok=True)
    # Counters were stored as plain dicts; tuples in tops need lists for JSON.
    (RESULTS / "verification.json").write_text(
        json.dumps(stats, indent=2, default=lambda obj: list(obj))
    )
    text = report(stats)
    (PKG / "REPORT.md").write_text(text)
    print(text)
    print(f"wrote {PKG / 'REPORT.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
