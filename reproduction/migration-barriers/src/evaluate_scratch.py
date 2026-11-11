#!/usr/bin/env python3
"""Step 2b - evaluate the released SCRATCH (no pre-training) checkpoints.

The scratch models are dual-input ALIGNN models trained from random
initialisation on the same initial/final structure pairs; they give the
"training from scratch" baseline of the paper's Fig. 1b / Table S5.
"""
from __future__ import annotations

import json
import pickle
import sys
from pathlib import Path

import numpy as np

from common import (
    RESULTS_DIR,
    bootstrap_metrics,
    classifier_metrics,
    pair_split,
    paper_dir,
)
from alignn_models import (
    BandGraphBuilder,
    load_checkpoint,
    load_module,
    predict_pairs,
)

SPECS = {
    "SCRATCH-CC": "alignn_dual_cc.py",
    "SCRATCH-ADD": "alignn_dual.py",
}
PAPER = {
    "SCRATCH-CC": (0.777, 0.157, -1.241, 0.536),
    "SCRATCH-ADD": (0.575, 0.203, -0.035, 0.451),
}


def main() -> int:
    import torch
    from contextlib import redirect_stdout
    import io

    results = []
    lo, hi = 0.0035, 8.77
    train, test = pair_split("train")[:64], pair_split("test")
    builder = BandGraphBuilder(paper_dir() / "MODEL-1-CC")
    with open(RESULTS_DIR / "cache/pair_train64_BandGraphBuilder.pkl", "rb") as fh:
        train_graphs = pickle.load(fh)
    with open(RESULTS_DIR / "cache/pair_test_BandGraphBuilder.pkl", "rb") as fh:
        test_graphs = pickle.load(fh)

    # The released scratch sources import Literal from pydantic.typing, which
    # newer pydantic 1.x builds no longer re-export; restore it.
    import typing
    import pydantic.typing

    if not hasattr(pydantic.typing, "Literal"):
        pydantic.typing.Literal = typing.Literal

    for name, source in SPECS.items():
        directory = paper_dir() / "train_files/SCRATCH"
        mod = load_module(directory / source, f"scratch_{name.replace('-', '_')}")
        model = mod.ALIGNN()
        model.load_state_dict(load_checkpoint(directory.parent.parent / name / "checkpoint_500.pt.bz2"))
        model.eval()
        with torch.no_grad(), redirect_stdout(io.StringIO()):
            train_pred = np.array(predict_pairs(model, train_graphs, batch_size=8))
            test_pred = np.array(predict_pairs(model, test_graphs, batch_size=8))
        e_train = (train_pred + 1) / 2 * (hi - lo) + lo
        e_test = (test_pred + 1) / 2 * (hi - lo) + lo
        y_train = np.array([float(e["target"]) for e in train])
        y_test = np.array([float(e["target"]) for e in test])
        res = {
            "name": name,
            "checkpoint": "checkpoint_500.pt.bz2",
            "train": bootstrap_metrics(y_train, e_train),
            "test": bootstrap_metrics(y_test, e_test),
            "classifier_test": classifier_metrics(y_test, e_test),
            "paper_train": {"r2": PAPER[name][0], "mae": PAPER[name][1]},
            "paper_test": {"r2": PAPER[name][2], "mae": PAPER[name][3]},
            "per_datum": {
                "test": {
                    "jid": [e["jid"] for e in test],
                    "target": y_test.tolist(),
                    "pred": e_test.tolist(),
                }
            },
        }
        results.append(res)
        print(
            f"{name}: train R2={res['train']['r2']:.3f} MAE={res['train']['mae']:.3f} "
            f"(paper {PAPER[name][0]:.3f}/{PAPER[name][1]:.3f}) | "
            f"test R2={res['test']['r2']:.3f}+-{res['test']['r2_std']:.3f} "
            f"MAE={res['test']['mae']:.3f}+-{res['test']['mae_std']:.3f} "
            f"(paper {PAPER[name][2]:.3f}/{PAPER[name][3]:.3f})"
        )

    out = RESULTS_DIR / "scratch_model_metrics.json"
    out.write_text(json.dumps(results, indent=2))
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
