#!/usr/bin/env python3
"""Step 4 - build the figures/tables used in the reproduction report."""
from __future__ import annotations

import json
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from common import RESULTS_DIR, band_split


def parity_plot():
    res = json.loads((RESULTS_DIR / "released_model_metrics.json").read_text())
    entry = next(r for r in res if r["name"] == "MODEL-3")
    fig, axes = plt.subplots(1, 2, figsize=(9, 4.2), sharex=True, sharey=True)
    for ax, split in zip(axes, ("train", "test")):
        d = entry["per_datum"][split]
        target = np.array(d["target"])
        pred = np.array(d["pred"])
        ax.scatter(target, pred, s=16, alpha=0.7, edgecolor="none")
        lim = [0, max(target.max(), pred.max()) * 1.05]
        ax.plot(lim, lim, "k--", lw=1)
        m = entry[split]
        ax.set_title(f"{split} (n={len(target)})  R$^2$={m['r2']:.3f}  MAE={m['mae']:.3f} eV")
        ax.set_xlabel("DFT-NEB $E_m$ (eV)")
        ax.set_xlim(lim)
        ax.set_ylim(lim)
        ax.grid(alpha=0.3)
    axes[0].set_ylabel("MODEL-3 prediction (eV)")
    fig.tight_layout()
    fig.savefig(RESULTS_DIR / "fig_model3_parity.png", dpi=200)
    print("wrote fig_model3_parity.png")


def comparison_bars():
    res = json.loads((RESULTS_DIR / "released_model_metrics.json").read_text())
    others = RESULTS_DIR / "released_model_metrics_others.json"
    if others.exists():
        res += json.loads(others.read_text())
    names = [r["name"] for r in res]
    paper_r2 = [r["paper_test"]["r2"] for r in res]
    our_r2 = [r["test"]["r2"] for r in res]
    paper_mae = [r["paper_test"]["mae"] for r in res]
    our_mae = [r["test"]["mae"] for r in res]
    x = np.arange(len(names))
    fig, axes = plt.subplots(2, 1, figsize=(10, 6.5), sharex=True)
    for ax, paper, ours, title in (
        (axes[0], paper_r2, our_r2, "test R$^2$ (higher is better)"),
        (axes[1], paper_mae, our_mae, "test MAE in eV (lower is better)"),
    ):
        ax.bar(x - 0.2, paper, width=0.4, label="paper", color="#9ecae1")
        ax.bar(x + 0.2, ours, width=0.4, label="reproduced", color="#3182bd")
        ax.set_ylabel(title)
        ax.grid(axis="y", alpha=0.3)
        ax.legend(frameon=False)
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(names, rotation=20, ha="right")
    fig.tight_layout()
    fig.savefig(RESULTS_DIR / "fig_model_comparison.png", dpi=200)
    print("wrote fig_model_comparison.png")


def dataset_distribution():
    train, test = band_split("train"), band_split("test")
    ions = ["Li", "Ca", "Na", "Mg", "K", "Zn", "Rb", "Al", "Sr"]
    classes = sorted({e["class"] for e in train} | {e["class"] for e in test})
    fig, axes = plt.subplots(1, 2, figsize=(13, 5), sharey=True)
    colors = plt.cm.tab10(np.linspace(0, 1, len(ions)))
    for ax, data, title in ((axes[0], train, "train (559)"), (axes[1], test, "test (60)")):
        bottom = np.zeros(len(classes))
        for ion, color in zip(ions, colors):
            counts = np.array(
                [sum(1 for e in data if e["class"] == c and e["atoms"]["elements"][0] == ion) for c in classes]
            )
            ax.barh(classes, counts, left=bottom, color=color, label=ion)
            bottom += counts
        ax.set_title(title)
        ax.grid(axis="x", alpha=0.3)
    axes[1].legend(title="migrating ion", bbox_to_anchor=(1.02, 1), loc="upper left", frameon=False)
    fig.tight_layout()
    fig.savefig(RESULTS_DIR / "fig_dataset_distribution.png", dpi=200, bbox_inches="tight")
    print("wrote fig_dataset_distribution.png")


def classifier_confusion():
    res = json.loads((RESULTS_DIR / "released_model_metrics.json").read_text())
    entry = next(r for r in res if r["name"] == "MODEL-3")
    cm = entry["classifier_test"]
    mat = np.array([[cm["tn"], cm["fp"]], [cm["fn"], cm["tp"]]])
    fig, ax = plt.subplots(figsize=(3.6, 3.2))
    ax.imshow(mat, cmap="Blues")
    labels = ["E$_m$ \u2265 0.65 eV", "E$_m$ < 0.65 eV"]
    for i in range(2):
        for j in range(2):
            ax.text(j, i, str(mat[i, j]), ha="center", va="center", color="black")
    ax.set_xticks([0, 1], labels, rotation=20, ha="right")
    ax.set_yticks([0, 1], labels)
    ax.set_xlabel("predicted")
    ax.set_ylabel("true")
    ax.set_title(
        f"MODEL-3 classifier @0.65 eV\nacc={cm['accuracy']:.3f} prec={cm['precision']:.3f}"
    )
    fig.tight_layout()
    fig.savefig(RESULTS_DIR / "fig_classifier.png", dpi=200)
    print("wrote fig_classifier.png")


def main() -> int:
    parity_plot()
    comparison_bars()
    dataset_distribution()
    classifier_confusion()
    return 0


if __name__ == "__main__":
    sys.exit(main())
