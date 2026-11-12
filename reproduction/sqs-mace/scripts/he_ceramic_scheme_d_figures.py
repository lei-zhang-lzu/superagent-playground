# -*- coding: utf-8 -*-
"""Scheme D figures: literature rank vs Gamma_M rank.

Does not rewrite pass_C. Reads ranked_scheme_d.csv only.

    python scripts/he_ceramic_scheme_d_figures.py
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
CSV = ROOT / "outputs" / "he_ceramic_screen" / "scheme_d" / "ranked_scheme_d.csv"
OUT = ROOT / "outputs" / "he_ceramic_screen" / "scheme_d"
PAPER = ROOT / "docs" / "paper" / "figures" / "scheme_d"

NAVY = "#0F2C4C"
INK = "#1C1C1C"
GRID = "#D0D7DE"
MUTED = "#5A6470"
VERDICT_COLOR = {
    "support": "#0072B2",
    "weak_support": "#E69F00",
    "ignorance": "#999999",
    "conflict": "#D55E00",
}
VERDICT_LABEL = {
    "support": "support (overlap >= 4)",
    "weak_support": "weak support",
    "ignorance": "ignorance",
    "conflict": "conflict",
}
HOLD_OUT = "Zr-Hf-Ce-Y-Gd"


def style() -> None:
    plt.rcParams.update(
        {
            "font.sans-serif": ["DejaVu Sans", "Arial", "Microsoft YaHei"],
            "axes.unicode_minus": False,
            "font.size": 10,
            "axes.labelsize": 11,
            "figure.dpi": 150,
            "savefig.dpi": 300,
            "savefig.bbox": "tight",
            "axes.edgecolor": NAVY,
            "axes.labelcolor": INK,
            "xtick.color": INK,
            "ytick.color": INK,
            "text.color": INK,
        }
    )


def save(fig: plt.Figure, stem: Path) -> None:
    stem.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(stem.with_suffix(".png"))
    fig.savefig(stem.with_suffix(".pdf"))
    plt.close(fig)


def short(metals: str) -> str:
    return str(metals).replace("Zr-Hf-Ce-", "").replace("Zr-Ce-", "ZrCe-")


def main() -> None:
    df = pd.read_csv(CSV)
    style()
    lit10 = set(df.nsmallest(10, "rank_lit")["metals"])
    kap10 = set(df.nsmallest(10, "rank_kappa")["metals"])

    fig, axes = plt.subplots(1, 2, figsize=(10.4, 4.6))

    ax = axes[0]
    ax.set_axisbelow(True)
    ax.grid(True, color=GRID, linewidth=0.6)
    ax.plot([1, 129], [1, 129], color=MUTED, ls="--", lw=0.9, zorder=1)
    for verdict, sub in df.groupby("verdict_informed"):
        ax.scatter(
            sub["rank_kappa"],
            sub["rank_lit"],
            c=VERDICT_COLOR.get(verdict, INK),
            s=22,
            alpha=0.92,
            edgecolors="white",
            linewidths=0.3,
            zorder=3,
            label=VERDICT_LABEL.get(verdict, verdict),
        )
    hold = df[df["metals"] == HOLD_OUT].iloc[0]
    ax.scatter(
        hold["rank_kappa"],
        hold["rank_lit"],
        facecolors="none",
        edgecolors=INK,
        s=90,
        linewidths=1.2,
        zorder=5,
        label="YGd hold-out",
    )
    ax.annotate(
        "YGd",
        (hold["rank_kappa"], hold["rank_lit"]),
        xytext=(8, -10),
        textcoords="offset points",
        fontsize=8,
        color=INK,
    )
    discord = df[df["metals"] == "Zr-Hf-Ce-Er-Yb"].iloc[0]
    ax.annotate(
        "ErYb",
        (discord["rank_kappa"], discord["rank_lit"]),
        xytext=(6, -8),
        textcoords="offset points",
        fontsize=8,
        color=INK,
    )
    ax.set_xlim(0, 135)
    ax.set_ylim(135, 0)
    ax.set_xlabel(r"$\Gamma_M$ rank")
    ax.set_ylabel("literature rank")
    ax.legend(frameon=False, loc="lower left", fontsize=8)

    ax = axes[1]
    ax.set_axisbelow(True)
    ax.grid(True, color=GRID, linewidth=0.6)
    for verdict, sub in df.groupby("verdict_informed"):
        ax.scatter(
            sub["gamma_M"],
            sub["s_thermal_barrier"],
            c=VERDICT_COLOR.get(verdict, INK),
            s=22,
            alpha=0.92,
            edgecolors="white",
            linewidths=0.3,
            zorder=3,
            label=VERDICT_LABEL.get(verdict, verdict),
        )
    ax.scatter(
        hold["gamma_M"],
        hold["s_thermal_barrier"],
        facecolors="none",
        edgecolors=INK,
        s=90,
        linewidths=1.2,
        zorder=5,
        label="YGd hold-out",
    )
    ax.annotate(
        "YGd",
        (hold["gamma_M"], hold["s_thermal_barrier"]),
        xytext=(6, -10),
        textcoords="offset points",
        fontsize=8,
        color=INK,
    )
    ax.set_xlabel(r"Mass disorder $\Gamma_M$")
    ax.set_ylabel(r"$s$(thermal_barrier)")
    ax.legend(frameon=False, loc="lower right", fontsize=8)

    fig.tight_layout(w_pad=2.2)
    PAPER.mkdir(parents=True, exist_ok=True)
    save(fig, OUT / "fig_d_rerank")
    for suffix in (".png", ".pdf"):
        src = (OUT / "fig_d_rerank").with_suffix(suffix)
        (PAPER / "fig_d_rerank").with_suffix(suffix).write_bytes(src.read_bytes())

    top = df.nsmallest(10, "rank_lit").copy()
    fig, ax = plt.subplots(figsize=(7.2, 4.8))
    y = np.arange(len(top))
    colors = [
        VERDICT_COLOR["support"] if m in kap10 else VERDICT_COLOR["weak_support"]
        for m in top["metals"]
    ]
    ax.barh(y, top["s_thermal_barrier"], color=colors, height=0.62, zorder=3)
    ax.set_yticks(y)
    ax.set_yticklabels([short(m) for m in top["metals"]])
    ax.invert_yaxis()
    ax.set_xlabel(r"$s$(thermal_barrier)")
    ax.set_xlim(0.44, 0.50)
    ax.grid(True, axis="x", color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    for i, row in enumerate(top.itertuples()):
        tag = r"also $\Gamma_M$ top-10" if row.metals in kap10 else rf"$\Gamma_M$ rank {int(row.rank_kappa)}"
        ax.text(
            row.s_thermal_barrier + 0.0012,
            i,
            tag,
            va="center",
            fontsize=8,
            color=INK,
        )
    from matplotlib.patches import Patch

    ax.legend(
        handles=[
            Patch(facecolor=VERDICT_COLOR["support"], label=r"also in $\Gamma_M$ top-10"),
            Patch(facecolor=VERDICT_COLOR["weak_support"], label=r"literature only"),
        ],
        frameon=False,
        loc="lower right",
        fontsize=8,
    )
    save(fig, OUT / "fig_d_lit_top10")
    for suffix in (".png", ".pdf"):
        src = (OUT / "fig_d_lit_top10").with_suffix(suffix)
        dst = (PAPER / "fig_d_lit_top10").with_suffix(suffix)
        dst.write_bytes(src.read_bytes())

    print("both", sorted(lit10 & kap10))
    print("lit_only", sorted(lit10 - kap10))
    print("kap_only", sorted(kap10 - lit10))
    print("wrote", OUT / "fig_d_rerank.png")
    print("wrote", OUT / "fig_d_lit_top10.png")


if __name__ == "__main__":
    main()
