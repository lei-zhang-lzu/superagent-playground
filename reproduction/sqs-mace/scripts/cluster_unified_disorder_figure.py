"""Scheme C passers on the unified dimensionless disorder plane.

Both axes use the same dimensionless form

    Gamma_q = sum_i x_i (1 - q_i / qbar)^2,

with q = Shannon CN=8 cation radius (Gamma_r) or atomic mass (Gamma_M).
The cluster labels are the established Ward groups from standardized
(SD, Gamma_M), i.e. `sd_gamma_clusters_pass_C.csv`.  This figure keeps that
grouping -- the same one used by the paper's Fig. 2 -- and only changes the
display coordinates to the two unified disorder degrees.  Each cluster gets a
smoothed covering envelope drawn around its own members, so no foreign point
is enclosed by another cluster's region.

    python scripts/cluster_unified_disorder_figure.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.path import Path as MplPath
from matplotlib.ticker import MultipleLocator
from scipy.interpolate import splprep, splev
from scipy.spatial import ConvexHull

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import cluster_sd_gamma_figure as cfg  # noqa: E402

CLUSTERS = cfg.TABLE
KAPPA = cfg.KAPPA
OUT = cfg.OUT
STEM = OUT / "fig_unified_disorder_clusters"
CSV_OUT = (
    ROOT
    / "outputs"
    / "he_ceramic_screen"
    / "dicks_c_synth"
    / "unified_disorder_clusters_pass_C.csv"
)

X_SPAN = 0.019
Y_SPAN = 0.088
MIN_BOX = 0.035  # normalized minimum envelope size, keeps tiny clusters visible


def convex_hull(points: np.ndarray) -> np.ndarray:
    """Andrew monotone chain; returns hull vertices in counter-clockwise order."""
    pts = np.unique(np.asarray(points, dtype=float), axis=0)
    if len(pts) <= 2:
        return pts

    def cross(o: np.ndarray, a: np.ndarray, b: np.ndarray) -> float:
        return float((a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]))

    lower: list[np.ndarray] = []
    for point in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], point) <= 0:
            lower.pop()
        lower.append(point)
    upper: list[np.ndarray] = []
    for point in pts[::-1]:
        while len(upper) >= 2 and cross(upper[-2], upper[-1], point) <= 0:
            upper.pop()
        upper.append(point)
    return np.array(lower[:-1] + upper[:-1], dtype=float)


def spline_envelope(points: np.ndarray, x_span: float, y_span: float) -> np.ndarray:
    """Smooth closed curve through the cluster's convex hull, grown to cover it."""
    span = np.array([x_span, y_span])
    norm = np.asarray(points, dtype=float) / span
    hull = convex_hull(norm)
    if len(hull) < 3:
        raise ValueError("a covering envelope needs at least three points")
    closed = np.vstack([hull, hull[:1]])
    tck, _ = splprep([closed[:, 0], closed[:, 1]], s=0, per=True, k=min(3, len(hull) - 1))
    sample = np.linspace(0.0, 1.0, 240, endpoint=False)
    curve = np.column_stack(splev(sample, tck))
    center = curve.mean(axis=0)
    scale = 1.0
    for _ in range(60):
        scaled = center + (curve - center) * scale
        if MplPath(np.vstack([scaled, scaled[:1]])).contains_points(norm).all():
            break
        scale *= 1.02
    curve = center + (curve - center) * scale
    width, height = curve.max(axis=0) - curve.min(axis=0)
    grow = max(MIN_BOX / max(width, 1e-12), MIN_BOX / max(height, 1e-12), 1.0)
    curve = center + (curve - center) * grow * 1.03
    curve = np.vstack([curve, curve[:1]])
    return curve * span


def main() -> None:
    df = pd.read_csv(CLUSTERS)
    kappa = pd.read_csv(KAPPA)[["metals", "gamma_r"]]
    df = df.merge(kappa, on="metals", how="left")
    if df["gamma_r"].isna().any():
        raise SystemExit("missing gamma_r after merge")
    if len(df) != 129:
        raise SystemExit(f"expected 129 Ce-containing pass_C rows, found {len(df)}")

    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["DejaVu Sans", "Microsoft YaHei", "SimHei"],
            "mathtext.fontset": "dejavusans",
            "axes.unicode_minus": False,
            "font.size": 10,
            "axes.labelsize": 11,
            "figure.dpi": 150,
            "savefig.dpi": 300,
            "savefig.bbox": "tight",
            "axes.edgecolor": cfg.NAVY,
            "axes.labelcolor": cfg.INK,
            "xtick.color": cfg.INK,
            "ytick.color": cfg.INK,
            "text.color": cfg.INK,
        }
    )

    fig, ax = plt.subplots(figsize=(7.4, 5.6))
    order = df.groupby("cluster")["gamma_M"].median().sort_values(ascending=False).index
    handles = []
    for cid in order:
        sub = df[df["cluster"] == cid]
        role = str(sub["role"].iloc[0])
        label = str(sub["commonality"].iloc[0])
        color = cfg.ROLE_COLOR.get(role, cfg.INK)
        points = sub[["gamma_r", "gamma_M"]].to_numpy()
        poly = spline_envelope(points, X_SPAN, Y_SPAN)
        path = MplPath(poly)
        if not path.contains_points(points).all():
            raise SystemExit(f"cluster {label!r}: envelope misses one of its own points")
        foreign = df.loc[df["cluster"] != cid, ["gamma_r", "gamma_M"]].to_numpy()
        if path.contains_points(foreign).any():
            raise SystemExit(f"cluster {label!r}: envelope encloses a foreign composition")
        ax.fill(poly[:, 0], poly[:, 1], color=color, alpha=0.09, zorder=1, linewidth=0)
        ax.plot(poly[:, 0], poly[:, 1], color=color, linewidth=1.15, alpha=0.85, zorder=2)
        ax.scatter(
            sub["gamma_r"],
            sub["gamma_M"],
            c=color,
            s=30,
            alpha=0.95,
            edgecolors="white",
            linewidths=0.35,
            zorder=3,
        )
        handles.append(
            Line2D(
                [0],
                [0],
                marker="o",
                color="none",
                markerfacecolor=color,
                markeredgecolor="white",
                markeredgewidth=0.4,
                markersize=6.5,
                label=label,
            )
        )

    ax.set_xlim(0.0, X_SPAN)
    ax.set_ylim(0.0, Y_SPAN)
    ax.set_xlabel(r"Size disorder $\Gamma_r$")
    ax.set_ylabel(r"Mass disorder $\Gamma_M$")
    ax.xaxis.set_major_locator(MultipleLocator(0.005))
    ax.yaxis.set_major_locator(MultipleLocator(0.02))
    ax.grid(True, linestyle=":", color=cfg.GRID)
    ax.set_axisbelow(True)
    ax.text(
        0.0004,
        0.023,
        r"$\Gamma_q=\sum_i x_i\,(1-q_i/\bar q)^2$" + "\n" + r"$n=129$ ($\rho_C\leq 1$)",
        fontsize=8.5,
        color="#5A6673",
        va="bottom",
        ha="left",
        linespacing=1.5,
    )
    ax.legend(
        handles=handles,
        frameon=False,
        loc="lower right",
        fontsize=9,
        handletextpad=0.5,
        labelspacing=0.35,
    )
    fig.tight_layout()

    STEM.parent.mkdir(parents=True, exist_ok=True)
    for suffix in (".png", ".pdf"):
        fig.savefig(STEM.with_suffix(suffix), facecolor="white")
        print(f"Wrote {STEM.with_suffix(suffix)}")
    plt.close(fig)

    keep = [
        "rank_kappa",
        "metals",
        "re_tag",
        "n_F",
        "host",
        "cluster",
        "role",
        "commonality",
        "gamma_r",
        "gamma_M",
        "rho_C",
        "exp_label",
    ]
    out = df[keep].sort_values(["cluster", "gamma_M"], ascending=[True, False], kind="mergesort")
    CSV_OUT.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(CSV_OUT, index=False)
    print(f"Wrote {CSV_OUT}  ({len(out)} rows, {df['cluster'].nunique()} clusters)")


if __name__ == "__main__":
    main()
