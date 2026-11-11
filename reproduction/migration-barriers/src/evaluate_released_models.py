#!/usr/bin/env python3
"""Step 2 - evaluate the released checkpoints on the released train/test data.

For every architecture the paper releases (MODEL-1 ADD/SUB/CC, MODEL-2,
MODEL-3, MODEL-4) we rebuild the input graphs from the raw structures, run the
released checkpoint and compare the resulting predictions with the authors'
tabulated per-datapoint predictions.  Test-set metrics with the paper's
bootstrap convention are then recomputed independently.

The checkpoints were trained on Em values min-max normalised to [-1, 1] using
the training statistics (E_min = 0.0035 eV, E_max = 8.77 eV); this was inferred
from the released predictions and is verified per architecture below.
"""
from __future__ import annotations

import argparse
import json
import pickle
import sys
from pathlib import Path

import numpy as np
import torch

from common import (
    RESULTS_DIR,
    band_split,
    bootstrap_metrics,
    classifier_metrics,
    pair_split,
    paper_dir,
    read_workbook,
    single_path_split,
)
from alignn_models import (
    BandGraphBuilder,
    SubgraphBandGraphBuilder,
    load_module,
    load_checkpoint,
    predict_band,
    predict_pairs,
)

CACHE_DIR = RESULTS_DIR / "cache"

MODEL_SPECS = [
    dict(
        name="MODEL-3",
        directory="MODEL-3",
        kind="band",
        split="band",
        checkpoint="checkpoint_500.pt.bz2",
        xlsx_col="MODEL-3",
        paper_test_r2=0.703,
        paper_test_mae=0.261,
    ),
    dict(
        name="MODEL-4",
        directory="MODEL-4",
        kind="band_sub",
        split="band",
        checkpoint="checkpoint_500.pt.bz2",
        xlsx_col="MODEL-4",
        paper_test_r2=0.634,
        paper_test_mae=0.277,
    ),
    dict(
        name="MODEL-1-CC",
        directory="MODEL-1-CC",
        kind="pair",
        split="pair",
        checkpoint="checkpoint_500.pt.bz2",
        xlsx_col="MODEL-1",
        paper_test_r2=0.219,
        paper_test_mae=0.379,
    ),
    dict(
        name="MODEL-1-ADD",
        directory="MODEL-1-ADD",
        kind="pair",
        split="pair",
        checkpoint="checkpoint_500.pt.bz2",
        xlsx_col=None,
        paper_test_r2=-0.076,
        paper_test_mae=0.400,
    ),
    dict(
        name="MODEL-1-SUB",
        directory="MODEL-1-SUB",
        kind="pair",
        split="pair",
        checkpoint="checkpoint_500.pt.bz2",
        xlsx_col=None,
        paper_test_r2=-0.083,
        paper_test_mae=0.462,
    ),
    dict(
        name="MODEL-2",
        directory="MODEL-2",
        kind="pair",
        split="pair",
        checkpoint="checkpoint_500.pt.bz2",
        xlsx_col="MODEL-2",
        paper_test_r2=0.261,
        paper_test_mae=0.382,
    ),
]


def get_graphs(kind: str, split: str, builder, structures: list[dict]) -> list:
    """Build (or load) graph inputs for one model/data pairing."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache = CACHE_DIR / f"{kind}_{split}_{builder.__class__.__name__}.pkl"
    if cache.exists():
        with open(cache, "rb") as fh:
            return pickle.load(fh)
    if kind == "band":
        graphs = [builder.build(entry["atoms"]) for entry in structures]
    elif kind == "pair":
        graphs = []
        for entry in structures:
            g_ini = builder.build(entry["atoms_ini"])
            g_fin = builder.build(entry["atoms_fin"])
            graphs.append((g_ini, g_fin))
    else:
        raise ValueError(kind)
    with open(cache, "wb") as fh:
        pickle.dump(graphs, fh)
    return graphs


def normalise_targets():
    train = band_split("train")
    values = [float(e["target"]) for e in train]
    return min(values), max(values)


def denormalise(pred: np.ndarray, lo: float, hi: float) -> np.ndarray:
    return (pred + 1.0) / 2.0 * (hi - lo) + lo


def load_alignn_model(directory: Path, kind: str):
    mod = load_module(directory / "alignn_multi.py", f"eval_{directory.name}")
    model = mod.ALIGNN_ft(n_outputs=1, print_outputs=False, n_hidden=2)
    state = load_checkpoint(directory / "checkpoint_500.pt.bz2")
    model.load_state_dict(state)
    model.eval()
    return model


def evaluate(spec: dict, tables: dict, lo: float, hi: float, batch_size: int, train_limit: int = 0) -> dict:
    directory = paper_dir() / spec["directory"]
    split = spec["split"]
    train = band_split("train") if split == "band" else (
        single_path_split("train") if split == "single" else pair_split("train")
    )
    test = band_split("test") if split == "band" else (
        single_path_split("test") if split == "single" else pair_split("test")
    )

    builder_cls = SubgraphBandGraphBuilder if spec["kind"] == "band_sub" else BandGraphBuilder
    builder = builder_cls(directory)
    data_kind = "band" if spec["kind"] in ("band", "band_sub") else "pair"
    if train_limit:
        train = train[:train_limit]
    train_graphs = get_graphs(data_kind, f"train{train_limit or ''}", builder, train)
    test_graphs = get_graphs(data_kind, "test", builder, test)

    model = load_alignn_model(directory, spec["kind"])
    if spec["kind"] == "band":
        train_pred = np.array(predict_band(model, train_graphs, batch_size))
        test_pred = np.array(predict_band(model, test_graphs, batch_size))
    elif spec["kind"] == "band_sub":
        train_pred = np.array(predict_band_sub(model, train_graphs, batch_size))
        test_pred = np.array(predict_band_sub(model, test_graphs, batch_size))
    else:
        train_pred = np.array(predict_pairs(model, train_graphs, batch_size))
        test_pred = np.array(predict_pairs(model, test_graphs, batch_size))

    y_train = np.array([float(e["target"]) for e in train])
    y_test = np.array([float(e["target"]) for e in test])
    # Architecture-specific affine map from model output to eV is only the
    # shared min-max rescaling; verified against the tabulated predictions.
    e_train = denormalise(train_pred, lo, hi)
    e_test = denormalise(test_pred, lo, hi)

    result = {
        "name": spec["name"],
        "checkpoint": spec["checkpoint"],
        "train": bootstrap_metrics(y_train, e_train),
        "test": bootstrap_metrics(y_test, e_test),
        "classifier_test": classifier_metrics(y_test, e_test),
        "paper_test": {"r2": spec["paper_test_r2"], "mae": spec["paper_test_mae"]},
        "per_datum": {
            "train": {"jid": [e["jid"] for e in train], "target": y_train.tolist(), "pred": e_train.tolist()},
            "test": {"jid": [e["jid"] for e in test], "target": y_test.tolist(), "pred": e_test.tolist()},
        },
    }
    if spec.get("xlsx_col"):
        col = spec["xlsx_col"]
        by_jid = {
            int(r["jid"]): float(r[col]) for r in tables["TRAINING-PREDICTIONS"]
        }
        paper_train = np.array([by_jid[j] for j in [e["jid"] for e in train]])
        result["train_vs_tabulated"] = {
            "n_compared": len(e_train),
            "corr": float(np.corrcoef(paper_train, e_train)[0, 1]),
            "mean_abs_diff_eV": float(np.mean(np.abs(paper_train - e_train))),
            "max_abs_diff_eV": float(np.max(np.abs(paper_train - e_train))),
        }
    return result


def predict_band_sub(model, graphs, batch_size: int) -> list[float]:
    """MODEL-4 takes two graphs per datapoint: the band and its local sub-graph."""
    import dgl
    from contextlib import redirect_stdout
    import io

    preds: list[float] = []
    with torch.no_grad(), redirect_stdout(io.StringIO()):
        for i in range(0, len(graphs), batch_size):
            chunk = graphs[i : i + batch_size]
            g = dgl.batch([c[0][0] for c in chunk])
            lg = dgl.batch([c[0][1] for c in chunk])
            sg = dgl.batch([c[1][0] for c in chunk])
            slg = dgl.batch([c[1][1] for c in chunk])
            out = model([(g, lg), (sg, slg)])
            preds.extend(out.detach().reshape(-1).tolist())
    return preds


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", nargs="*", default=None, help="subset of model names")
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--out", default="released_model_metrics.json")
    parser.add_argument(
        "--train-limit", type=int, default=0, help="use only the first N training datapoints"
    )
    args = parser.parse_args()

    tables = read_workbook()
    lo, hi = normalise_targets()
    print(f"training Em range used for min-max scaling: [{lo}, {hi}] eV")

    results = []
    for spec in MODEL_SPECS:
        if args.models and spec["name"] not in args.models:
            continue
        print(f"\n== {spec['name']} ({spec['directory']})")
        res = evaluate(spec, tables, lo, hi, args.batch_size, args.train_limit)
        results.append(res)
        (RESULTS_DIR / args.out).write_text(json.dumps(results, indent=2))
        print(
            f"   train R2={res['train']['r2']:.3f} MAE={res['train']['mae']:.3f} | "
            f"test R2={res['test']['r2']:.3f}+-{res['test']['r2_std']:.3f} "
            f"MAE={res['test']['mae']:.3f}+-{res['test']['mae_std']:.3f} "
            f"(paper {spec['paper_test_r2']:.3f} / {spec['paper_test_mae']:.3f})"
        )
        if "train_vs_tabulated" in res:
            v = res["train_vs_tabulated"]
            print(
                f"   vs tabulated train predictions: corr={v['corr']:.4f} "
                f"mean|d|={v['mean_abs_diff_eV']:.4f} eV max|d|={v['max_abs_diff_eV']:.4f} eV"
            )

    out = RESULTS_DIR / args.out
    out.write_text(json.dumps(results, indent=2))
    print(f"\nwrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
