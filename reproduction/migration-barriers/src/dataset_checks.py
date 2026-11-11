#!/usr/bin/env python3
"""Step 1 - verify the dataset and the train/test split released with the paper.

Checks every dataset-level number the paper states in "Data description" and
"Methods -> Data processing", and verifies that the five-image migration bands
are built by adding four interpolated copies of the migrating ion to the
initial configuration (the MODEL-3/MODEL-4 inductive bias).
"""
from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

import numpy as np

from common import (
    RESULTS_DIR,
    band_split,
    dataset_dir,
    load_json,
    pair_split,
)

ALKALI = ["Li", "Na", "K", "Rb"]
ALKALINE = ["Mg", "Ca", "Sr", "Zn", "Al"]

# Numbers quoted in the paper (main text / SI) used as the reproduction target.
PAPER_CLAIMS = {
    "n_pathways": 619,
    "barrier_min_eV": 0.03,  # "ranging from 0.03 to 8.77 eV"
    "barrier_max_eV": 8.77,
    "n_space_groups": 58,
    "n_structural_groups": 27,
    "gga_fraction": 88.12,
    "discharged_fraction": 71.4,
    "charged_fraction": 23.6,
    "intermediate_fraction": 5.0,
    "li_fraction": 28.3,
    "train": 559,
    "test": 60,
    "test_structural_groups": 21,
}


def species_counts(elements: list[str]) -> collections.Counter:
    return collections.Counter(elements)


def spacegroup_numbers(dataset: list[dict]) -> dict[str, int] | None:
    """Distinct space groups using pymatgen's symbol -> number mapping."""
    try:
        from pymatgen.symmetry.groups import SpaceGroup  # type: ignore

        numbers = set()
        for entry in dataset:
            numbers.add(SpaceGroup(entry["space_group"]).int_number)
        return {"distinct_numbers": len(numbers)}
    except Exception as exc:  # pragma: no cover - pymatgen may be absent
        print(f"[warn] pymatgen space-group normalisation failed: {exc}")
        return None


def check_band_construction(band: list[dict], pairs: list[dict]) -> dict:
    """The 5-image band must equal the initial structure + 4 extra images."""
    pair_by_name = {p["sys_name"]: p for p in pairs}
    n_extra = collections.Counter()
    migrating_species = collections.Counter()
    mismatches = []
    for entry in band:
        pair = pair_by_name.get(entry["sys_name"])
        if pair is None:
            mismatches.append((entry["sys_name"], "missing pair"))
            continue
        ini = species_counts(pair["atoms_ini"]["elements"])
        fin = species_counts(pair["atoms_fin"]["elements"])
        got = species_counts(entry["atoms"]["elements"])
        delta = got - ini
        extra = sum(delta.values())
        n_extra[extra] += 1
        # The extra copies are the migrating ion: the species that also
        # hops between the initial and final configuration.
        hop_species = [s for s in ini if fin.get(s, 0) != ini[s]]
        hopping = [s for s in delta if delta[s] > 0]
        migrating_species[hopping[0] if hopping else "?"] += 1
        if extra != 4:
            mismatches.append(
                (entry["sys_name"], f"{extra} extra atoms; hop species {hop_species}")
            )
    return {
        "n_entries": len(band),
        "extra_atoms_histogram": dict(n_extra),
        "migrating_species": dict(migrating_species),
        "n_mismatches": len(mismatches),
        "mismatch_examples": mismatches[:10],
    }


def main() -> int:
    dataset = load_json(dataset_dir() / "EM-COMPLETE-DATASET.json")
    train = band_split("train")
    test = band_split("test")
    train_pairs = pair_split("train")
    test_pairs = pair_split("test")

    targets = np.array([float(e["target"]) for e in dataset])
    classes = collections.Counter(e["crystal_class"] for e in dataset)
    xc = collections.Counter(e["XC"] for e in dataset)
    intercalant = collections.Counter()
    for entry in dataset:
        els = set(entry["structure_ini"]["elements"])
        for ion in ALKALI + ALKALINE:
            if ion in els:
                intercalant[ion] += 1

    test_classes = collections.Counter(e["class"] for e in test)
    train_classes = collections.Counter(e["class"] for e in train)
    excluded_from_test = sorted(set(train_classes) - set(test_classes))

    measured = {
        "n_pathways": len(dataset),
        "barrier_min_eV": float(targets.min()),
        "barrier_max_eV": float(targets.max()),
        "barrier_mean_eV": float(targets.mean()),
        "n_space_group_symbols": len(set(e["space_group"] for e in dataset)),
        "spacegroup_numbers": spacegroup_numbers(dataset),
        "n_crystal_classes": len(classes),
        "crystal_classes": dict(classes.most_common()),
        "xc_counts": dict(xc),
        "xc_fractions_pct": {
            k: round(100.0 * v / len(dataset), 2) for k, v in xc.items()
        },
        "intercalant_presence_counts": dict(intercalant.most_common()),
        "intercalant_presence_pct": {
            k: round(100.0 * v / len(dataset), 2) for k, v in intercalant.most_common()
        },
        "n_train": len(train),
        "n_test": len(test),
        "n_train_classes": len(train_classes),
        "n_test_classes": len(test_classes),
        "test_classes": dict(test_classes.most_common()),
        "train_only_classes": excluded_from_test,
        "train_target_stats": {
            "n": len(train),
            "min": min(float(e["target"]) for e in train),
            "max": max(float(e["target"]) for e in train),
            "mean": float(np.mean([float(e["target"]) for e in train])),
            "std": float(np.std([float(e["target"]) for e in train])),
        },
        "test_target_stats": {
            "n": len(test),
            "min": min(float(e["target"]) for e in test),
            "max": max(float(e["target"]) for e in test),
            "mean": float(np.mean([float(e["target"]) for e in test])),
            "std": float(np.std([float(e["target"]) for e in test])),
        },
        "band_construction_train": check_band_construction(train, train_pairs),
        "band_construction_test": check_band_construction(test, test_pairs),
        "paper_claims": PAPER_CLAIMS,
    }

    # Compare the measurements against the paper's stated numbers.
    comparisons = [
        ("n pathways", len(dataset), 619),
        ("barrier min (eV)", f"{targets.min():.4f}", "0.03"),
        ("barrier max (eV)", f"{targets.max():.2f}", "8.77"),
        ("GGA fraction (%)", round(100.0 * xc["GGA"] / len(dataset), 2), 88.12),
        ("Li-containing (%)", round(100.0 * intercalant["Li"] / len(dataset), 2), 28.3),
        ("space-group symbols", len(set(e["space_group"] for e in dataset)), 58),
        (
            "space-group numbers",
            measured["spacegroup_numbers"]["distinct_numbers"]
            if measured["spacegroup_numbers"]
            else "n/a",
            58,
        ),
        ("crystal classes", len(classes), 27),
        ("train / test", f"{len(train)} / {len(test)}", "559 / 60"),
        ("classes in test", len(test_classes), 21),
    ]
    print("\nPaper claim vs measured")
    print(f"{'quantity':<24}{'paper':>12}{'measured':>14}")
    for name, got, claimed in comparisons:
        print(f"{name:<24}{str(claimed):>12}{str(got):>14}")

    print("\nClasses excluded from the test split:", ", ".join(excluded_from_test))
    print(
        "Band construction (test): extra-atom histogram =",
        measured["band_construction_test"]["extra_atoms_histogram"],
    )
    print(
        "Band construction (train): extra-atom histogram =",
        measured["band_construction_train"]["extra_atoms_histogram"],
    )
    print("Migrating species (test):", measured["band_construction_test"]["migrating_species"])

    out = RESULTS_DIR / "dataset_checks.json"
    out.write_text(json.dumps(measured, indent=2))
    print(f"\nwrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
