"""Ward clusters on Debye sound speed and mass contrast for the Ce-containing 210.

Sound speeds are the production potential, MACE-MPA-0 medium.
v_a does not replace Γ_M and does not enter pass_gate.

    python scripts/cluster_va_gamma_figure.py
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import patheffects
from matplotlib.patches import Polygon
from sklearn.cluster import AgglomerativeClustering
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parent.parent
SOUND = ROOT / "outputs" / "he_ceramic_screen" / "kappa" / "sound_velocity_n5_mpa.csv"
KAPPA = ROOT / "outputs" / "he_ceramic_screen" / "kappa" / "ranked_kappa_n5.csv"
OUT = ROOT / "docs" / "paper" / "figures"
TABLE = ROOT / "outputs" / "he_ceramic_screen" / "kappa" / "va_gamma_clusters.csv"
STEM = OUT / "fig_va_vs_gamma_clusters"

NAVY = "#0F2C4C"
INK = "#1C1C1C"
GRID = "#D0D7DE"
COLORS = ["#1A6B6B", "#C45C26", "#0F2C4C", "#8C6A12", "#7E97AB", "#C4A35A", "#5C6B7A", "#7A1F3D"]


def core_points(points: np.ndarray) -> np.ndarray:
    pts = np.asarray(points, dtype=float)
    if len(pts) < 12:
        return pts
    keep = np.ones(len(pts), dtype=bool)
    for axis in range(pts.shape[1]):
        lo, hi = np.quantile(pts[:, axis], [0.08, 0.92])
        keep &= (pts[:, axis] >= lo) & (pts[:, axis] <= hi)
    core = pts[keep]
    return core if len(core) >= 8 else pts


def covering_ellipse(points: np.ndarray, pad: float = 1.2, n: int = 160) -> np.ndarray | None:
    pts = np.asarray(points, dtype=float)
    if len(pts) < 3:
        return None
    center = pts.mean(axis=0)
    cov = np.cov(pts.T)
    if not np.isfinite(cov).all():
        return None
    vals, vecs = np.linalg.eigh(cov + np.eye(2) * 1e-12)
    vals = np.clip(vals, 1e-12, None)
    whitened = (pts - center) @ vecs / np.sqrt(vals)
    radius = float(np.sqrt((whitened**2).sum(axis=1)).max()) * pad
    theta = np.linspace(0.0, 2.0 * np.pi, n, endpoint=False)
    circle = np.stack([np.cos(theta), np.sin(theta)], axis=1) * radius
    return center + (circle * np.sqrt(vals)) @ vecs.T


def choose_k(features: np.ndarray) -> tuple[int, dict[int, float]]:
    scores: dict[int, float] = {}
    for k in range(2, 9):
        labels = AgglomerativeClustering(n_clusters=k, linkage="ward").fit_predict(features)
        scores[k] = float(silhouette_score(features, labels))
    best = max(scores, key=scores.get)
    return best, scores


def main() -> None:
    sound = pd.read_csv(SOUND)
    kappa = pd.read_csv(KAPPA)[["metals", "exp_label", "re_tag", "radius_SD_A"]]
    df = sound.merge(kappa, on="metals", how="inner")
    df = df[df["stable"] == True].dropna(subset=["v_a_m_s", "gamma_M"]).copy()  # noqa: E712
    # MACE stress noise produced a few Debye speeds far above oxide fluorites.
    n_stable = len(df)
    df = df[(df["v_a_m_s"] >= 800.0) & (df["v_a_m_s"] <= 7000.0)].copy()
    if len(df) < 10:
        raise SystemExit(f"too few physical rows: {len(df)} of {n_stable} stable")

    features = StandardScaler().fit_transform(df[["v_a_m_s", "gamma_M"]])
    k, scores = choose_k(features)
    raw = AgglomerativeClustering(n_clusters=k, linkage="ward").fit_predict(features)
    df["ward"] = raw
    # Number clusters from the low-v_a, high-Γ_M corner outward.
    score = df.groupby("ward")["gamma_M"].median().sort_values(ascending=False)
    order = score.index.tolist()
    df["cluster"] = df["ward"].map({old: i + 1 for i, old in enumerate(order)})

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
    fig, ax = plt.subplots(figsize=(7.4, 5.6))
    for cid in range(1, k + 1):
        color = COLORS[(cid - 1) % len(COLORS)]
        sub = df[df["cluster"] == cid]
        pts = sub[["v_a_m_s", "gamma_M"]].to_numpy()
        # A handful of high-va points make a covariance ellipse cover the whole axes.
        poly = covering_ellipse(core_points(pts), pad=1.08) if len(sub) >= 40 else None
        if poly is not None:
            ax.add_patch(
                Polygon(
                    poly,
                    closed=True,
                    facecolor=color,
                    edgecolor=color,
                    alpha=0.14,
                    linewidth=0.9,
                    zorder=1,
                    joinstyle="round",
                )
            )
        ax.scatter(
            sub["v_a_m_s"],
            sub["gamma_M"],
            c=color,
            s=28,
            alpha=0.92,
            edgecolors="white",
            linewidths=0.3,
            zorder=2,
        )

    skeleton = df[df["metals"].apply(lambda s: {"Zr", "Hf", "Ce", "Y"} <= set(str(s).split("-")))]
    skeleton_core = skeleton[skeleton["v_a_m_s"] <= 4500.0]
    skel = covering_ellipse(skeleton_core[["v_a_m_s", "gamma_M"]].to_numpy(), pad=1.18)
    if skel is not None:
        ax.add_patch(
            Polygon(
                skel,
                closed=True,
                facecolor="none",
                edgecolor="#7A1F3D",
                linewidth=1.15,
                linestyle=(0, (2.4, 1.3)),
                zorder=3,
                joinstyle="round",
            )
        )

    singles = df[df["exp_label"] == "single_phase"]
    multi = df[df["exp_label"] == "multi_phase"]

    def mark(sub: pd.DataFrame, marker: str, size: float) -> None:
        if sub.empty:
            return
        ax.scatter(
            sub["v_a_m_s"],
            sub["gamma_M"],
            facecolors="none",
            edgecolors=NAVY,
            s=size,
            linewidths=1.15,
            marker=marker,
            zorder=4,
        )
        colors = [COLORS[(int(cid) - 1) % len(COLORS)] for cid in sub["cluster"]]
        ax.scatter(
            sub["v_a_m_s"],
            sub["gamma_M"],
            c=colors,
            s=28,
            edgecolors="white",
            linewidths=0.3,
            marker="o",
            zorder=5,
        )

    mark(singles, "o", 110)
    mark(multi, "s", 100)

    def re_element(metals: str) -> str:
        extra = [el for el in str(metals).split("-") if el not in {"Zr", "Hf", "Ce", "Y"}]
        return extra[0] if extra else ""

    offsets = {
        "Yb": (0, 11),
        "Er": (12, 7),
        "Dy": (16, -2),
        "Gd": (-18, 2),
        "Sm": (-14, -8),
        "La": (4, -13),
    }
    for _, row in pd.concat([singles, multi]).iterrows():
        element = re_element(row["metals"])
        ax.annotate(
            element,
            (row["v_a_m_s"], row["gamma_M"]),
            textcoords="offset points",
            xytext=offsets.get(element, (6, 4)),
            fontsize=9,
            color=NAVY,
            zorder=6,
            path_effects=[patheffects.withStroke(linewidth=2.2, foreground="white")],
        )

    low_id = int(df.groupby("cluster")["gamma_M"].median().idxmin())
    high_id = int(df.groupby("cluster")["v_a_m_s"].median().idxmax())
    low = df[df["cluster"] == low_id]
    high = df[df["cluster"] == high_id]
    bulk = df[~df["cluster"].isin([low_id, high_id])]
    stroke = [patheffects.withStroke(linewidth=2.4, foreground="white")]

    def group_note(text: str, x: float, y: float, color: str, dx: float = 0, dy: float = 0) -> None:
        ax.annotate(
            text,
            (x, y),
            textcoords="offset points",
            xytext=(dx, dy),
            ha="center",
            va="center",
            fontsize=9,
            color=color,
            zorder=6,
            path_effects=stroke,
        )

    group_note(
        "低 $\\Gamma_M$",
        float(low["v_a_m_s"].quantile(0.12)),
        float(low["gamma_M"].median()),
        COLORS[(low_id - 1) % len(COLORS)],
        dy=9,
    )
    if not bulk.empty:
        group_note(
            "普通声速",
            float(bulk["v_a_m_s"].quantile(0.04)),
            0.058,
            COLORS[(int(bulk["cluster"].mode().iloc[0]) - 1) % len(COLORS)],
        )
    if not high.empty:
        group_note(
            "高声速",
            float(high["v_a_m_s"].median()),
            float(np.clip(high["gamma_M"].median() + 0.012, 0.012, 0.055)),
            COLORS[(high_id - 1) % len(COLORS)],
        )
    ax.text(
        0.02,
        0.98,
        "每点为含 Ce 的一条组成",
        transform=ax.transAxes,
        ha="left",
        va="top",
        fontsize=9,
        color=INK,
        zorder=6,
        path_effects=stroke,
    )
    if not skeleton_core.empty:
        ax.annotate(
            "ZrHfCeY+RE",
            (float(skeleton_core["v_a_m_s"].median()), float(skeleton_core["gamma_M"].max())),
            textcoords="offset points",
            xytext=(0, 8),
            fontsize=9,
            color="#7A1F3D",
            ha="center",
            va="bottom",
            zorder=6,
            path_effects=[patheffects.withStroke(linewidth=2.4, foreground="white")],
        )

    ax.text(
        0.98,
        0.98,
        "○  single phase     □  secondary phase",
        transform=ax.transAxes,
        ha="right",
        va="top",
        fontsize=9,
        color=INK,
        zorder=6,
    )
    pad_x = 0.06 * (float(df["v_a_m_s"].max()) - float(df["v_a_m_s"].min()))
    pad_y = 0.08 * (float(df["gamma_M"].max()) - float(df["gamma_M"].min()))
    ax.set_xlim(float(df["v_a_m_s"].min()) - pad_x, float(df["v_a_m_s"].max()) + pad_x)
    ax.set_ylim(float(df["gamma_M"].min()) - pad_y, float(df["gamma_M"].max()) + pad_y)
    ax.set_xlabel(r"德拜平均声速 $v_a$ / m s$^{-1}$")
    ax.set_ylabel(r"$\Gamma_M$")
    ax.grid(True, linestyle=":", color=GRID)
    ax.set_axisbelow(True)
    fig.tight_layout()
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(STEM.with_suffix(".png"), facecolor="white")
    fig.savefig(STEM.with_suffix(".pdf"), facecolor="white")
    plt.close(fig)

    saved = df.sort_values(["cluster", "gamma_M"], ascending=[True, False])
    saved.to_csv(TABLE, index=False)
    print("silhouette", {kk: round(vv, 3) for kk, vv in scores.items()}, "k", k)
    print("n", len(df), "of", n_stable, "stable; low-gamma", len(low))
    print(STEM.with_suffix(".png"))


if __name__ == "__main__":
    main()
