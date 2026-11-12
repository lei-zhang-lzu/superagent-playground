#!/usr/bin/env python3
"""Check the public dataset sizes cited by the 2024 PT/FT paper.

Section 2.2 names seven source collections. Two of them are distributed by
matminer at the same size the paper quotes (dielectric constant, piezoelectric
modulus). The others are filtered snapshots of Materials Project or experimental
compilations; current matminer builds are counted and compared, not treated as
the authors' exact training split. ALIGNN pre-training is not repeated.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from matminer.datasets import load_dataset

PKG = Path(__file__).resolve().parents[1]
RESULTS = PKG / "results"

# Paper Section 2.2. matminer_name is None when no current dataset is the same
# collection at a comparable size.
SOURCES = [
    {
        "code": "GV",
        "paper_n": 10987,
        "matminer": None,
        "note": "DFT shear moduli from a Materials Project snapshot; matminer elastic_tensor_2015 has 1,181 rows and is an older subset.",
    },
    {
        "code": "PH",
        "paper_n": 1265,
        "matminer": "phonon_dielectric_mp",
        "note": "Petretto phonon set. matminer distributes 1,296 compounds; the paper uses 1,265.",
    },
    {
        "code": "FE",
        "paper_n": 132752,
        "matminer": None,
        "note": "Materials Project formation energies. The full snapshot is not re-downloaded.",
    },
    {
        "code": "BG",
        "paper_n": 106113,
        "matminer": None,
        "note": "Materials Project PBE band gaps. The full snapshot is not re-downloaded.",
    },
    {
        "code": "PZ",
        "paper_n": 941,
        "matminer": "piezoelectric_tensor",
        "note": "de Jong piezoelectric tensor set.",
    },
    {
        "code": "DC",
        "paper_n": 1056,
        "matminer": "dielectric_constant",
        "note": "Petousis dielectric tensor set.",
    },
    {
        "code": "EBG",
        "paper_n": 4604,
        "matminer": "expt_gap",
        "note": "Kingsbury experimental gaps. Current matminer expt_gap is larger than the filtered 4,604-row table used in the paper.",
    },
]


def main() -> int:
    rows = []
    for source in SOURCES:
        measured = None
        error = None
        if source["matminer"]:
            print(f"loading {source['matminer']}", flush=True)
            try:
                frame = load_dataset(source["matminer"])
                measured = int(len(frame))
            except Exception as exc:  # dataset download or schema failure
                error = f"{type(exc).__name__}: {exc}"
        match = measured == source["paper_n"] if measured is not None else None
        rows.append(
            {
                "code": source["code"],
                "paper_n": source["paper_n"],
                "matminer": source["matminer"],
                "measured_n": measured,
                "match": match,
                "note": source["note"],
                "error": error,
            }
        )
        print(
            f"  {source['code']}: paper {source['paper_n']} measured {measured} match {match}",
            flush=True,
        )

    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "source_sizes.json").write_text(json.dumps(rows, indent=2))
    lines = [
        "# Reproduction report",
        "",
        "**Paper:** R. Devi, K. T. Butler, G. Sai Gautam, *Optimal pre-train/fine-tune "
        "strategies for accurate material property predictions*, npj Computational "
        "Materials **10**, 300 (2024), doi:10.1038/s41524-024-01486-1.",
        "",
        "The training result of the paper is that pair-wise pre-train/fine-tune "
        "ALIGNN models beat models trained from scratch on the target property, and "
        "that a model pre-trained on the other six properties at once (MPT) has a "
        "lower MAE than pair-wise transfer on 5 of the 7 targets, including a "
        "JARVIS-DFT 2D band-gap set that was not part of pre-training. Those model "
        "runs are not repeated. Checkpoints and `prediction_results_*.csv` files "
        "are distributed from the authors' OneDrive link, not from the git tree.",
        "",
        "The cumulative multi-property table is quoted as 132,270 structures. "
        "Fine-tuning used a learning rate of 10^-3, a 90:10 train/test split, and "
        "a further 90:10 train/validation split of the training portion.",
        "",
        "| code | paper N | matminer dataset | measured N | verdict |",
        "|---|---:|---|---:|---|",
    ]
    for row in rows:
        measured = "—" if row["measured_n"] is None else str(row["measured_n"])
        if row["error"]:
            status = "download failed"
        elif row["matminer"] is None:
            status = "not re-downloaded"
        elif row["match"]:
            status = "match"
        else:
            status = "different snapshot"
        lines.append(
            f"| {row['code']} | {row['paper_n']} | {row['matminer'] or '—'} | {measured} | {status} |"
        )
    lines.append("")
    for row in rows:
        lines.append(f"- **{row['code']}.** {row['note']}")
    lines.append("")
    text = "\n".join(lines)
    (PKG / "REPORT.md").write_text(text)
    print(f"wrote {PKG / 'REPORT.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
