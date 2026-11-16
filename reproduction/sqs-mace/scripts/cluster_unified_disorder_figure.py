"""Scheme C passers on the unified dimensionless disorder plane.

Both axes use the same dimensionless form

    Gamma_q = sum_i x_i (1 - q_i / qbar)^2,

with q = Shannon CN=8 cation radius (Gamma_r) or atomic mass (Gamma_M).
The cluster labels are the established Ward groups from standardized
(SD, Gamma_M), i.e. `sd_gamma_clusters_pass_C.csv`.  This figure keeps that
grouping -- the same one used by the paper's Fig. 2 -- and only changes the
display coordinates to the two unified disorder degrees.  Each cluster gets a
soft covering envelope drawn around its own members, and the cluster names are
placed directly on the map instead of in a boxed legend.

    python scripts/cluster_unified_disorder_figure.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import font_manager, patheffects
from matplotlib.font_manager import FontProperties
from matplotlib.path import Path as MplPath
from matplotlib.ticker import FormatStrFormatter, MultipleLocator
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

# Softer palette than the Okabe-Ito set used by the other cluster figures.
PALETTE = {
    "zrhfce_y": "#2F6DB3",
    "zrce_y": "#2A9D8F",
    "zrhfce_la": "#A23B5A",
    "ce_y": "#E9B44C",
    "mid": "#8C9A5B",
    "zr_la": "#D9773A",
    "hfce_la": "#7B6AA8",
    "ce_hfce": "#5E6B78",
    "ce_sm": "#D48FA8",
}

# Direct label anchors (data coordinates), hand-tuned for this fixed 129-row set.
LABEL_POS = {
    "zrhfce_y": (0.0127, 0.0838),
    "zrce_y": (0.0038, 0.0792),
    "ce_y": (0.0008, 0.0492),
    "mid": (0.0060, 0.0534),
    "zr_la": (0.0128, 0.0578),
    "zrhfce_la": (0.0171, 0.0500),
    "hfce_la": (0.0118, 0.0150),
    "ce_hfce": (0.0042, 0.0132),
    "ce_sm": (0.0010, 0.0022),
}

INK = "#262626"
MUTED = "#6F6A61"
GRID = "#E6E1D6"
SPINE = "#C9C3B6"


def _pick_font() -> tuple[str, str]:
    """First installed body font from the cross-platform preference list."""
    available = {face.name for face in font_manager.fontManager.ttflist}
    body = next(
        (name for name in ("Segoe UI", "Helvetica Neue", "Arial", "Ubuntu", "DejaVu Sans") if name in available),
        "DejaVu Sans",
    )
    has_bold = any(
        face.name == body and int(face.weight) >= 700 for face in font_manager.fontManager.ttflist
    )
    return body, body if has_bold else "DejaVu Sans"


BODY_FONT, TITLE_FAMILY = _pick_font()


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
    roles = set(df["role"].astype(str))
    if roles != set(LABEL_POS):
        raise SystemExit(f"label anchors do not match roles: {sorted(roles ^ set(LABEL_POS))}")

    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": [BODY_FONT, "DejaVu Sans"],
            "mathtext.fontset": "dejavusans",
            "axes.unicode_minus": False,
            "font.size": 10,
            "figure.dpi": 150,
            "savefig.dpi": 300,
            "savefig.bbox": "tight",
            "savefig.facecolor": "white",
        }
    )

    fig, ax = plt.subplots(figsize=(7.8, 5.7), facecolor="white")
    ax.set_facecolor("white")
    order = df.groupby("cluster")["gamma_M"].median().sort_values(ascending=False).index
    for cid in order:
        sub = df[df["cluster"] == cid]
        role = str(sub["role"].iloc[0])
        color = PALETTE.get(role, INK)
        points = sub[["gamma_r", "gamma_M"]].to_numpy()
        poly = spline_envelope(points, X_SPAN, Y_SPAN)
        path = MplPath(poly)
        if not path.contains_points(points).all():
            raise SystemExit(f"cluster {role!r}: envelope misses one of its own points")
        foreign = df.loc[df["cluster"] != cid, ["gamma_r", "gamma_M"]].to_numpy()
        if path.contains_points(foreign).any():
            raise SystemExit(f"cluster {role!r}: envelope encloses a foreign composition")
        ax.fill(poly[:, 0], poly[:, 1], color=color, alpha=0.055, zorder=1, linewidth=0)
        ax.scatter(
            sub["gamma_r"],
            sub["gamma_M"],
            s=42,
            c=color,
            alpha=1.0,
            edgecolors="white",
            linewidths=0.7,
            zorder=3,
        )

    for role, (x, y) in LABEL_POS.items():
        sub = df[df["role"] == role]
        if sub.empty:
            raise SystemExit(f"no rows for label role {role!r}")
        color = PALETTE.get(role, INK)
        ax.scatter(
            [x - 0.00055],
            [y],
            s=26,
            c=color,
            edgecolors="white",
            linewidths=0.6,
            zorder=6,
            clip_on=False,
        )
        ax.text(
            x,
            y,
            str(sub["commonality"].iloc[0]),
            fontsize=9.5,
            color=INK,
            ha="left",
            va="center",
            zorder=6,
            path_effects=[patheffects.withStroke(linewidth=3.0, foreground="white")],
        )

    ax.set_xlim(0.0, X_SPAN)
    ax.set_ylim(0.0, Y_SPAN)
    ax.xaxis.set_major_locator(MultipleLocator(0.005))
    ax.yaxis.set_major_locator(MultipleLocator(0.02))
    ax.xaxis.set_major_formatter(FormatStrFormatter("%.3f"))
    ax.set_xlabel(r"Size disorder $\Gamma_r$", fontsize=11.5, color=INK, labelpad=8)
    ax.set_ylabel(r"Mass disorder $\Gamma_M$", fontsize=11.5, color=INK, labelpad=8)
    ax.tick_params(colors=MUTED, labelsize=9.5, length=3, width=0.8)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(SPINE)
        ax.spines[side].set_linewidth(0.9)
    ax.set_axisbelow(True)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8, linestyle=(0, (2, 3)))

    title_font = FontProperties(family=[TITLE_FAMILY, "DejaVu Sans"], weight="bold", size=15.5)
    ax.text(
        0.0,
        1.075,
        "Unified disorder clusters",
        transform=ax.transAxes,
        fontproperties=title_font,
        color=INK,
        va="bottom",
    )
    ax.text(
        0.0,
        1.018,
        r"129 Ce-containing passers ($\rho_C\leq1$)  ·  cluster names follow Fig. 2",
        transform=ax.transAxes,
        fontsize=9,
        color=MUTED,
        va="bottom",
    )

    top = df.nlargest(1, "gamma_M").iloc[0]
    ax.annotate(
        "ZrHfCeYYb",
        xy=(top["gamma_r"], top["gamma_M"]),
        xytext=(0.0060, 0.0846),
        fontsize=8.5,
        color=MUTED,
        arrowprops={"arrowstyle": "-", "color": "#B8B2A6", "lw": 0.8, "shrinkA": 0, "shrinkB": 2},
        zorder=7,
    )
    ax.text(
        0.0185,
        0.0013,
        r"$\Gamma_q=\sum_i x_i(1-q_i/\bar q)^2$",
        fontsize=8.2,
        color=MUTED,
        va="bottom",
        ha="right",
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
