"""3D companion to the SD–Γ_M cluster scatter.

The third axis is the larger of ΔE_order and ΔE_unmix. For these 495 that
value is ΔE_unmix except for 13 compositions.

    python scripts/cluster_sd_gamma_energy_3d.py
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
CLUSTERS = ROOT / "outputs" / "he_ceramic_screen" / "kappa" / "sd_gamma_clusters_k7.csv"
ORDER = ROOT / "outputs" / "he_ceramic_screen" / "fluorite_delta_pyro_ctype" / "ranked_order_unmix.csv"
OUT = ROOT / "docs" / "paper" / "figures"
STEM = OUT / "fig6_sd_gamma_energy_3d"

NAVY = "#0F2C4C"
INK = "#1C1C1C"
COLORS = {
    1: "#C4A35A",
    2: "#8C6A12",
    3: "#7E97AB",
    4: "#C45C26",
    5: "#1A6B6B",
    6: "#0F2C4C",
    7: "#5C6B7A",
}
SHORT = {
    1: "C1  Ce+Y",
    2: "C2  Ce",
    3: r"C3  低 $\Gamma_M$",
    4: "C4  混合",
    5: r"C5  高 $\Gamma_M$",
    6: "C6  含 La",
    7: "C7  HfCe+La",
}


def main() -> None:
    clusters = pd.read_csv(CLUSTERS)
    order = pd.read_csv(ORDER)
    df = clusters.merge(
        order[["metals", "dE_order_meV", "dE_unmix_meV", "dE_max_meV", "kT_meV"]],
        on="metals",
        how="left",
    )
    if df["dE_max_meV"].isna().any():
        raise SystemExit("order/unmix energy is missing for some hard-gate rows")

    plt.rcParams.update(
        {
            "font.sans-serif": ["Microsoft YaHei", "SimHei", "DejaVu Sans"],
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

    fig = plt.figure(figsize=(8.2, 6.4))
    ax = fig.add_subplot(111, projection="3d")
    for cid in range(1, 8):
        sub = df[df["cluster"] == cid]
        ax.scatter(
            sub["radius_SD_A"],
            sub["gamma_M"],
            sub["dE_max_meV"],
            c=COLORS[cid],
            s=22,
            alpha=0.88,
            depthshade=False,
            edgecolors="white",
            linewidths=0.25,
            label=f"{SHORT[cid]}（{len(sub)}）",
        )

    kt = float(df["kT_meV"].iloc[0])
    xs = np.linspace(df["radius_SD_A"].min() - 0.004, df["radius_SD_A"].max() + 0.004, 2)
    ys = np.linspace(0.0, df["gamma_M"].max() + 0.004, 2)
    xx, yy = np.meshgrid(xs, ys)
    ax.plot_surface(
        xx,
        yy,
        np.full_like(xx, kt),
        color="#A33B3B",
        alpha=0.08,
        linewidth=0,
        shade=False,
    )

    singles = df[df["exp_label"] == "single_phase"]
    multi = df[df["exp_label"] == "multi_phase"]
    for sub, marker, size in ((singles, "o", 70), (multi, "s", 64)):
        ax.scatter(
            sub["radius_SD_A"],
            sub["gamma_M"],
            sub["dE_max_meV"],
            facecolors="none",
            edgecolors=NAVY,
            s=size,
            linewidths=1.05,
            marker=marker,
            depthshade=False,
        )
        ax.scatter(
            sub["radius_SD_A"],
            sub["gamma_M"],
            sub["dE_max_meV"],
            c=[COLORS[int(cid)] for cid in sub["cluster"]],
            s=22,
            depthshade=False,
            edgecolors="white",
            linewidths=0.25,
        )
    shifts = {
        "YYb": (0.0, 0.006, 28),
        "YEr": (-0.012, 0.004, 8),
        "YDy": (0.008, 0.008, 6),
        "YGd": (0.010, -0.006, 22),
        "YSm": (0.012, 0.0, -16),
        "YLa": (0.008, 0.004, 16),
    }
    for _, row in pd.concat([singles, multi]).iterrows():
        tag = str(row["re_tag"])
        dx, dy, dz = shifts.get(tag, (0.006, 0.004, 16))
        ax.text(
            row["radius_SD_A"] + dx,
            row["gamma_M"] + dy,
            row["dE_max_meV"] + dz,
            tag,
            fontsize=8,
            color=NAVY,
        )
    ax.text(
        float(xs.max()),
        float(ys.min()),
        kt + 24,
        r"$k_{\mathrm{B}}T$",
        fontsize=8,
        color="#A33B3B",
    )

    ax.set_xlabel("阳离子半径 SD / Å", labelpad=10)
    ax.set_ylabel(r"$\Gamma_M$", labelpad=10)
    ax.set_zlabel("")
    fig.text(
        0.96,
        0.52,
        "max(ΔE_order, ΔE_unmix) / meV",
        rotation=90,
        va="center",
        ha="left",
        fontsize=11,
        color=INK,
    )
    ax.view_init(elev=18, azim=-58)
    ax.set_box_aspect((1.35, 1.05, 0.95))
    for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
        axis.pane.set_facecolor("white")
        axis.pane.set_edgecolor("#D0D7DE")
    ax.legend(frameon=False, fontsize=8, loc="upper left", bbox_to_anchor=(0.0, 0.98))
    fig.tight_layout()
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(STEM.with_suffix(".png"), facecolor="white")
    fig.savefig(STEM.with_suffix(".pdf"), facecolor="white")
    plt.close(fig)
    print(f"n={len(df)} kT={kt:.1f}")
    print(f"Wrote {STEM.with_suffix('.png')}")


if __name__ == "__main__":
    main()
