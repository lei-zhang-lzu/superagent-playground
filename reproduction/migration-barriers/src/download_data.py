#!/usr/bin/env python3
"""Download the public artefacts released with the paper.

Paper: "Leveraging transfer learning for accurate estimation of ionic
migration barriers in solids" (Devi, Butler, Sai Gautam, npj Comput. Mater. 2026)
DOI: 10.1038/s41524-026-01972-8

Two public GitHub repositories are used:
  * sai-mat-group/migration-barrier-dataset  -- the curated 619-entry E_m dataset
  * sai-mat-group/predicting-migration-barriers -- trained models, raw train/test
    structures and the tabulated predictions used in the paper's figures.

Nothing is copied into these results: the paper repo is ~850 MB because it
contains every checkpoint, so the download is a sparse checkout.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from common import DATA_DIR, ensure_dirs

DATASET_REPO = "https://github.com/sai-mat-group/migration-barrier-dataset.git"
PAPER_REPO = "https://github.com/sai-mat-group/predicting-migration-barriers.git"

# Directories needed to evaluate the released models and to rebuild every
# table/figure claim in the paper.
PAPER_SPARSE_DIRS = [
    "DATA_FILES",
    "MODEL-3",
    "MODEL-4",
    "MODEL-1-CC",
    "MODEL-1-ADD",
    "MODEL-1-SUB",
    "MODEL-2",
    "MODEL-1-CC-SINGLE-PATH",
    "SCRATCH-ADD",
    "SCRATCH-CC",
    "SCRATCH-SUB",
    "SCRATCH-SINGLE-PATH",
    "train_files",
]


def run(cmd: list[str], cwd: Path | None = None) -> None:
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=cwd, check=True)


def clone_dataset() -> None:
    target = DATA_DIR / "migration-barrier-dataset"
    if target.exists():
        print(f"[skip] {target} already present")
        return
    run(["git", "clone", "--depth", "1", DATASET_REPO, str(target)])


def clone_paper_repo() -> None:
    target = DATA_DIR / "predicting-migration-barriers"
    if not target.exists():
        run(
            [
                "git",
                "clone",
                "--depth",
                "1",
                "--filter=blob:none",
                "--sparse",
                PAPER_REPO,
                str(target),
            ]
        )
    run(["git", "sparse-checkout", "set", "--skip-checks", *PAPER_SPARSE_DIRS], cwd=target)
    run(["git", "checkout", "--quiet"], cwd=target)


def fetch_root_files() -> None:
    """The tabulation workbook sits at the repository root (not sparse-checked)."""
    dest = DATA_DIR / "predicting-migration-barriers" / "TABULATION-GIT-HUB.xlsx"
    if dest.exists() and dest.stat().st_size > 100_000:
        print(f"[skip] {dest}")
        return
    url = (
        "https://raw.githubusercontent.com/sai-mat-group/"
        "predicting-migration-barriers/main/TABULATION-GIT-HUB.xlsx"
    )
    curl = shutil.which("curl")
    run([curl, "-sL", url, "-o", str(dest)])


def verify() -> None:
    import json

    ds = DATA_DIR / "migration-barrier-dataset" / "EM-COMPLETE-DATASET.json"
    tr = DATA_DIR / "predicting-migration-barriers/DATA_FILES/MODEL-3-4/RAW/RAW-Em-5-images-TRAIN.json"
    te = DATA_DIR / "predicting-migration-barriers/DATA_FILES/MODEL-3-4/RAW/RAW-Em-5-images-TEST.json"
    n_ds = len(json.loads(ds.read_text()))
    n_tr = len(json.loads(tr.read_text()))
    n_te = len(json.loads(te.read_text()))
    print(f"dataset entries: {n_ds} | train: {n_tr} | test: {n_te}")
    assert n_ds == 619, n_ds
    assert (n_tr, n_te) == (559, 60), (n_tr, n_te)
    print("download verified")


def main() -> int:
    global DATA_DIR
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    args = parser.parse_args()
    DATA_DIR = args.data_dir
    ensure_dirs()
    clone_dataset()
    clone_paper_repo()
    fetch_root_files()
    verify()
    return 0


if __name__ == "__main__":
    sys.exit(main())
