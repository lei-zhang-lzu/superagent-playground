"""Scheme C passer size-disorder vs mass-disorder scatter.

Ward clustering first on standardized (SD, Γ_M), then each cluster is
named by element frequencies (present ≥0.70, absent ≤0.05). The Ward
Zr+Y cluster is split by host (ZrHfCeY+RE vs ZrCe+Y); the Ward Ce
cluster is split by Y (Ce+Y vs Ce+Sm); Zr+La is split at the largest
size-disorder gap (Zr+La vs ZrHfCe+La); ZrCeYLaYb is moved from ZrCe+Y
into Zr+La. Not n_F. English axes. No XRD marks.

Hand-tuned ellipses: edit dicks_C_sd_vs_gamma_editable.pptx, then

    python scripts/sync_sd_gamma_ellipses_from_pptx.py
    python scripts/cluster_sd_gamma_figure.py
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import patheffects
from matplotlib.lines import Line2D
from matplotlib.patches import Polygon
from matplotlib.path import Path as MplPath
from collections import Counter

from sklearn.cluster import AgglomerativeClustering
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parent.parent
KAPPA = ROOT / "outputs" / "he_ceramic_screen" / "dicks_c_synth" / "ranked_kappa_pass_C.csv"
OUT = ROOT / "docs" / "paper" / "figures"
TABLE = ROOT / "outputs" / "he_ceramic_screen" / "dicks_c_synth" / "sd_gamma_clusters_pass_C.csv"
ELLIPSE_OVERLAYS = (
    ROOT / "outputs" / "he_ceramic_screen" / "dicks_c_synth" / "sd_gamma_ellipse_overlays.json"
)
STEM = OUT / "fig6_sd_vs_gamma_clusters"
STEM_C = OUT / "dicks" / "dicks_C_sd_vs_gamma"
STEM_BAR = OUT / "fig6_gamma_M_bars"
STEM_BAR_C = OUT / "dicks" / "dicks_C_gamma_M_bars"

NAVY = "#0F2C4C"
INK = "#1C1C1C"
GRID = "#D0D7DE"
HOST = {"Zr", "Hf", "Ce"}
POOL = ("Zr", "Hf", "Ce", "Y", "La", "Sm", "Gd", "Dy", "Ho", "Er", "Yb")
PRESENT_CUT = 0.70
ABSENT_CUT = 0.05

# Okabe–Ito plus wine/indigo so neighbouring clusters do not share a hue.
ROLE_COLOR = {
    "zrhfce_y": "#0072B2",
    "zrce_y": "#009E73",
    "zr_y": "#0072B2",
    "zr_la": "#D55E00",
    "zrhfce_la": "#882255",
    "zr_yb": "#56B4E9",
    "yb": "#56B4E9",
    "hfce_la": "#6A3D9A",
    "ce_hfce": "#4D4D4D",
    "no_zr": "#4D4D4D",
    "ce_y": "#E69F00",
    "ce_sm": "#CC79A7",
    "ce": "#CC79A7",
    "mid": "#999933",
}


def host_of(metals: str) -> str:
    return "".join(el for el in str(metals).split("-") if el in HOST)


def element_frac(sub: pd.DataFrame) -> dict[str, float]:
    n = max(len(sub), 1)
    counts = {el: 0 for el in POOL}
    for metals in sub["metals"]:
        for el in str(metals).split("-"):
            if el in counts:
                counts[el] += 1
    return {el: counts[el] / n for el in POOL}


def commonality(sub: pd.DataFrame) -> tuple[str, str, str]:
    """Name a geometric cluster by element frequencies. Ce is in every row."""
    frac = element_frac(sub)
    present = [el for el in ("Zr", "Hf", "Y", "La", "Yb", "Sm") if frac[el] >= PRESENT_CUT]
    absent = [el for el in ("Zr", "Hf", "Y", "La") if frac[el] <= ABSENT_CUT]
    note = "present " + ",".join(present) if present else "no ≥0.70 marker"
    if absent:
        note += "; absent " + ",".join(absent)
    host_frac = sub["host"].value_counts(normalize=True)
    top_host = str(host_frac.index[0])
    top_h = float(host_frac.iloc[0])
    if top_h >= 0.95 and top_host == "ZrHfCe" and frac["Y"] >= PRESENT_CUT:
        return "zrhfce_y", "ZrHfCeY+RE", note
    if top_h >= 0.95 and top_host == "ZrCe" and frac["Y"] >= PRESENT_CUT:
        return "zrce_y", "ZrCe+Y", note
    if frac["Zr"] >= PRESENT_CUT and frac["Y"] >= PRESENT_CUT:
        return "zr_y", "Zr+Y", note
    if frac["Hf"] >= 0.90 and frac["La"] >= 0.90 and frac["Zr"] <= ABSENT_CUT:
        return "hfce_la", "HfCe+La", note
    if top_h >= 0.95 and top_host == "ZrHfCe" and frac["La"] >= PRESENT_CUT:
        return "zrhfce_la", "ZrHfCe+La", note
    if frac["Zr"] >= PRESENT_CUT and frac["La"] >= PRESENT_CUT:
        return "zr_la", "Zr+La", note
    if frac["Zr"] <= ABSENT_CUT and frac["Hf"] <= ABSENT_CUT:
        if frac["Y"] >= PRESENT_CUT:
            return "ce_y", "Ce+Y", note
        if frac["Sm"] >= PRESENT_CUT:
            return "ce_sm", "Ce+Sm", note
        return "ce", "Ce", note
    if frac["Zr"] <= ABSENT_CUT:
        return "ce_hfce", "Ce/HfCe", note
    if frac["Yb"] >= PRESENT_CUT:
        if frac["Zr"] >= 0.60:
            return "zr_yb", "Zr+Yb", note
        return "yb", "Yb", note
    return "mid", "mixed", note


AXIS_SCALE = np.array([0.165, 0.099])
# Roles that currently clip markers: grow the covering ellipse, not the min-area one.
LOOSE_ELLIPSE = {
    "zrhfce_y": {"pad": 1.18, "min_minor": 0.18, "major_scale": 0.72},
    "zrce_y": {"pad": 1.48, "min_minor": 0.28, "major_scale": 0.72},
    "hfce_la": {"pad": 1.85, "min_minor": 0.42},
    "ce_hfce": {"pad": 1.32, "min_minor": 0.16},
    "no_zr": {"pad": 1.32, "min_minor": 0.16},
    "ce_sm": {"pad": 2.10, "min_minor": 0.48},
    "ce": {"pad": 2.10, "min_minor": 0.48},
    "zrhfce_la": {"pad": 1.60, "min_minor": 0.32},
}


def load_ellipse_overlays(path: Path = ELLIPSE_OVERLAYS) -> dict[str, np.ndarray]:
    """Hand-tuned ellipse polygons from the editable PPTX (role → Nx2 data coords)."""
    if not path.is_file():
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    out: dict[str, np.ndarray] = {}
    for role, entry in payload.get("overlays", {}).items():
        poly = np.asarray(entry["poly"], dtype=float)
        if poly.ndim == 2 and poly.shape[1] == 2 and len(poly) >= 3:
            out[str(role)] = poly
    return out


def cluster_ellipse_poly(pts: np.ndarray, role: str) -> np.ndarray | None:
    """Auto ellipse used when no PPTX overlay exists for this role."""
    loose = LOOSE_ELLIPSE.get(role)
    poly = None
    if role in {"no_zr", "ce_hfce", "zrhfce_la"} and len(pts) >= 3:
        poly = grow_tight(pts, pad=1.40)
    elif loose and len(pts) >= 3:
        poly = grow_until_inside(pts, pad=loose["pad"], min_minor=loose["min_minor"])
        if poly is not None and "major_scale" in loose:
            poly = scale_major_axis(poly, float(loose["major_scale"]))
        if role in {"ce", "ce_sm"} and poly is not None:
            poly = scale_from_center(poly, 1.45)
    else:
        poly = tight_ellipse(pts, pad=1.14) if len(pts) >= 3 else None
    if poly is None and len(pts) == 2:
        poly = two_point_ellipse(pts)
    if poly is None:
        poly = ellipse_outline(pts, pad=1.12)
    return poly


def ellipse_outline(
    points: np.ndarray,
    pad: float = 1.12,
    n: int = 160,
    min_minor: float = 0.0,
) -> np.ndarray | None:
    """Covariance ellipse scaled to cover every point, in on-screen proportions."""
    pts = np.asarray(points, dtype=float)
    if len(pts) < 3:
        return None
    scale = AXIS_SCALE
    norm = pts / scale
    center = norm.mean(axis=0)
    cov = np.cov(norm.T)
    if not np.isfinite(cov).all():
        return None
    values, vectors = np.linalg.eigh(cov)
    values = np.clip(values, 1e-8, None)
    white = ((norm - center) @ vectors) / np.sqrt(values)
    radius = float(np.sqrt((white ** 2).sum(axis=1)).max()) * pad
    semi = np.sqrt(values) * radius
    if min_minor > 0:
        semi = np.maximum(semi, float(semi.max()) * min_minor)
    theta = np.linspace(0, 2 * np.pi, n, endpoint=False)
    circle = np.column_stack((np.cos(theta), np.sin(theta)))
    return (center + (circle * semi) @ vectors.T) * scale


def grow_until_inside(
    points: np.ndarray,
    pad: float,
    min_minor: float = 0.0,
    extra: float = 1.08,
) -> np.ndarray | None:
    """Enlarge pad until every point center is strictly inside, then add extra."""
    pts = np.asarray(points, dtype=float)
    poly = None
    for _ in range(16):
        poly = ellipse_outline(pts, pad=pad, min_minor=min_minor)
        if poly is None:
            return None
        if MplPath(poly).contains_points(pts).all():
            break
        pad *= 1.08
    return ellipse_outline(pts, pad=pad * extra, min_minor=min_minor)


def grow_tight(points: np.ndarray, pad: float = 1.28, extra: float = 1.10) -> np.ndarray | None:
    """Min-area ellipse grown until every point is inside, then extra margin."""
    pts = np.asarray(points, dtype=float)
    poly = None
    for _ in range(16):
        poly = tight_ellipse(pts, pad=pad)
        if poly is None:
            return None
        if MplPath(poly).contains_points(pts).all():
            break
        pad *= 1.08
    return tight_ellipse(pts, pad=pad * extra)


def scale_from_center(poly: np.ndarray, scale: float) -> np.ndarray:
    center = poly.mean(axis=0)
    return center + (poly - center) * scale


def scale_major_axis(poly: np.ndarray, scale: float) -> np.ndarray:
    """Shorten/lengthen only the on-screen major axis; leave the minor unchanged."""
    norm = np.asarray(poly, dtype=float) / AXIS_SCALE
    center = norm.mean(axis=0)
    cov = np.cov(norm.T)
    if not np.isfinite(cov).all():
        return poly
    values, vectors = np.linalg.eigh(cov)
    major = vectors[:, int(np.argmax(values))]
    d = norm - center
    along = np.outer(d @ major, major)
    return (center + (d - along) + along * float(scale)) * AXIS_SCALE


def two_point_ellipse(points: np.ndarray, pad: float = 1.25, half_width: float = 0.0035, n: int = 160) -> np.ndarray | None:
    """Thin ellipse covering two points."""
    pts = np.asarray(points, dtype=float)
    if pts.shape != (2, 2):
        return None
    center = pts.mean(axis=0)
    delta = pts[1] - pts[0]
    length = float(np.hypot(delta[0], delta[1]))
    if length < 1e-12:
        return None
    axis = delta / length
    normal = np.array([-axis[1], axis[0]])
    rx = 0.5 * length * pad
    theta = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return center + np.outer(np.cos(theta), axis * rx) + np.outer(np.sin(theta), normal * half_width)


def tight_ellipse(points: np.ndarray, pad: float = 1.06, n: int = 160) -> np.ndarray | None:
    """Minimum-area ellipse around the points, then a small margin."""
    pts = np.asarray(points, dtype=float)
    count, dim = pts.shape
    if count < 3:
        return None
    lifted = np.vstack([pts.T, np.ones(count)])
    weights = np.full(count, 1.0 / count)
    error = 1.0
    for _ in range(400):
        moment = lifted @ np.diag(weights) @ lifted.T
        scores = np.sum(lifted * np.linalg.solve(moment, lifted), axis=0)
        pivot = int(np.argmax(scores))
        step = (float(scores[pivot]) - dim - 1) / ((dim + 1) * (float(scores[pivot]) - 1))
        step = float(np.clip(step, 0.0, 1.0))
        updated = (1 - step) * weights
        updated[pivot] += step
        error = float(np.linalg.norm(updated - weights))
        weights = updated
        if error <= 1e-5:
            break
    center = pts.T @ weights
    scatter = pts.T @ np.diag(weights) @ pts - np.outer(center, center)
    shape = np.linalg.inv(scatter) / (dim * pad ** 2)
    values, vectors = np.linalg.eigh(shape)
    radii = 1.0 / np.sqrt(np.clip(values, 1e-12, None))
    theta = np.linspace(0, 2 * np.pi, n, endpoint=False)
    circle = np.column_stack((np.cos(theta), np.sin(theta)))
    return center + (circle * radii) @ vectors.T


def tall_bottom_ellipse(points: np.ndarray, extra_width: float = 1.0) -> np.ndarray | None:
    """Taller, narrower ellipse for the flat low-Γ_M clusters."""
    base = ellipse_outline(points, pad=1.04)
    if base is None:
        return None
    center = base.mean(axis=0)
    height_scale = 3.4

    def scaled(width_scale: float) -> np.ndarray:
        out = base.copy()
        out[:, 0] = center[0] + (base[:, 0] - center[0]) * width_scale
        out[:, 1] = center[1] + (base[:, 1] - center[1]) * height_scale
        return out

    chosen = scaled(1.0)
    for width_scale in np.linspace(0.62, 1.0, 16):
        trial = scaled(float(width_scale))
        if MplPath(trial).contains_points(points).all():
            chosen = trial
            break
    if extra_width != 1.0:
        chosen = chosen.copy()
        chosen[:, 0] = center[0] + (chosen[:, 0] - center[0]) * extra_width
    return chosen


def interior_label(points: np.ndarray, half_w: float, half_h: float, pad: float = 1.12) -> tuple[float, float]:
    """Place a label whose box stays inside the ellipse and off the nearest points."""
    pts = np.asarray(points, dtype=float)
    scale = np.array([0.165, 0.099])
    norm = pts / scale
    center = norm.mean(axis=0)
    values, vectors = np.linalg.eigh(np.cov(norm.T))
    values = np.clip(values, 1e-8, None)
    white = ((norm - center) @ vectors) / np.sqrt(values)
    radius = float(np.sqrt((white ** 2).sum(axis=1)).max()) * pad

    def to_white(xy: np.ndarray) -> np.ndarray:
        return ((xy / scale - center) @ vectors) / np.sqrt(values)

    def box_inside(xy: np.ndarray) -> bool:
        corners = np.array(
            [
                [xy[0] - half_w, xy[1] - half_h],
                [xy[0] - half_w, xy[1] + half_h],
                [xy[0] + half_w, xy[1] - half_h],
                [xy[0] + half_w, xy[1] + half_h],
            ]
        )
        painted = to_white(corners)
        return bool(np.all(np.hypot(painted[:, 0], painted[:, 1]) <= radius * 0.96))

    data_center = center * scale
    best_xy = data_center
    best_gap = -1.0
    for frac in (0.0, 0.25, 0.45, 0.65):
        for angle in np.linspace(0, 2 * np.pi, 36, endpoint=False):
            offset = np.array([np.cos(angle), np.sin(angle)]) * radius * frac
            spot = center + (offset * np.sqrt(values)) @ vectors.T
            xy = spot * scale
            if not box_inside(xy):
                continue
            gap = float(np.sqrt((((pts - xy) / scale) ** 2).sum(axis=1)).min())
            if gap > best_gap:
                best_gap = gap
                best_xy = xy
    return float(best_xy[0]), float(best_xy[1])


def choose_k(features: np.ndarray, k_min: int = 2, k_max: int = 10, min_size: int = 5) -> tuple[int, dict[int, float]]:
    """Silhouette-max k whose smallest cluster has at least min_size members."""
    scores: dict[int, float] = {}
    sizes: dict[int, int] = {}
    n = int(features.shape[0])
    k_hi = min(k_max, max(k_min, n - 1))
    for k in range(k_min, k_hi + 1):
        labels = AgglomerativeClustering(n_clusters=k, linkage="ward").fit_predict(features)
        scores[k] = float(silhouette_score(features, labels))
        sizes[k] = int(min(Counter(labels).values()))
    eligible = [k for k, size in sizes.items() if size >= min_size]
    pool = eligible if eligible else list(scores)
    return max(pool, key=lambda k: scores[k]), scores


def split_zr_y_by_host(
    df: pd.DataFrame, labels: pd.Series, meta: dict[int, tuple[str, str, str]]
) -> tuple[pd.Series, dict[int, tuple[str, str, str]]]:
    """Split the Ward Zr+Y cluster into ZrHfCeY+RE and the remainder (ZrCe+Y)."""
    out = labels.astype(int).copy()
    next_id = int(out.max()) + 1
    for cid, (role, _label, _note) in list(meta.items()):
        if role != "zr_y":
            continue
        in_c = out == int(cid)
        zrhfce = in_c & (df["host"] == "ZrHfCe")
        rest = in_c & (df["host"] != "ZrHfCe")
        if zrhfce.any() and rest.any():
            out.loc[zrhfce] = next_id
            next_id += 1
    tmp = df.copy()
    tmp["cluster"] = out
    new_meta = {int(cid): commonality(sub) for cid, sub in tmp.groupby("cluster")}
    return out, new_meta


def split_ce_by_y(
    df: pd.DataFrame, labels: pd.Series, meta: dict[int, tuple[str, str, str]]
) -> tuple[pd.Series, dict[int, tuple[str, str, str]]]:
    """Split the Ward Ce cluster into Ce+Y and Ce without Y."""
    out = labels.astype(int).copy()
    next_id = int(out.max()) + 1
    for cid, (role, _label, _note) in list(meta.items()):
        if role != "ce":
            continue
        in_c = out == int(cid)
        with_y = in_c & df["has_Y"]
        no_y = in_c & ~df["has_Y"]
        if with_y.any() and no_y.any():
            out.loc[with_y] = next_id
            next_id += 1
    tmp = df.copy()
    tmp["cluster"] = out
    new_meta = {int(cid): commonality(sub) for cid, sub in tmp.groupby("cluster")}
    return out, new_meta


def split_zr_la_by_sd(
    df: pd.DataFrame, labels: pd.Series, meta: dict[int, tuple[str, str, str]]
) -> tuple[pd.Series, dict[int, tuple[str, str, str]]]:
    """Split Zr+La at the largest size-disorder gap (left cloud vs far-right)."""
    out = labels.astype(int).copy()
    next_id = int(out.max()) + 1
    for cid, (role, _label, _note) in list(meta.items()):
        if role != "zr_la":
            continue
        in_c = out == int(cid)
        sd = df.loc[in_c, "radius_SD_A"].sort_values()
        if len(sd) < 4:
            continue
        vals = sd.to_numpy()
        gap_at = int(np.argmax(np.diff(vals)))
        cut = 0.5 * (vals[gap_at] + vals[gap_at + 1])
        right = in_c & (df["radius_SD_A"] > cut)
        left = in_c & (df["radius_SD_A"] <= cut)
        if right.any() and left.any():
            out.loc[right] = next_id
            next_id += 1
    tmp = df.copy()
    tmp["cluster"] = out
    new_meta = {int(cid): commonality(sub) for cid, sub in tmp.groupby("cluster")}
    return out, new_meta


# Manual merge: ZrCe+Y rightmost outlier (largest SD) into Zr+La.
MOVE_TO_ZR_LA = frozenset({"Zr-Ce-Y-La-Yb"})


def move_points_to_zr_la(
    df: pd.DataFrame, labels: pd.Series, meta: dict[int, tuple[str, str, str]]
) -> tuple[pd.Series, dict[int, tuple[str, str, str]]]:
    """Reassign listed compositions from ZrCe+Y into the Zr+La cluster id."""
    out = labels.astype(int).copy()
    zr_la_ids = [cid for cid, (role, _, _) in meta.items() if role == "zr_la"]
    if not zr_la_ids:
        return out, meta
    # Prefer the larger (main) Zr+La cloud if two exist after SD split.
    target = max(zr_la_ids, key=lambda c: int((out == int(c)).sum()))
    hit = df["metals"].isin(MOVE_TO_ZR_LA)
    if not hit.any():
        return out, meta
    out.loc[hit] = int(target)
    tmp = df.copy()
    tmp["cluster"] = out
    new_meta = {int(cid): commonality(sub) for cid, sub in tmp.groupby("cluster")}
    return out, new_meta


def main(
    xlabel: str = "Size disorder (Å)",
    ylabel: str = "Mass disorder",
    export_stem: Path | None = None,
    write_table: bool = True,
) -> None:
    df = pd.read_csv(KAPPA)
    n_before = len(df)
    df["host"] = df["metals"].map(host_of)
    df["has_La"] = df["metals"].str.contains("La")
    df["has_Y"] = df["has_Y"].astype(bool)
    features = StandardScaler().fit_transform(df[["radius_SD_A", "gamma_M"]].to_numpy())
    k, scores = choose_k(features, min_size=5)
    df["cluster"] = AgglomerativeClustering(n_clusters=k, linkage="ward").fit_predict(features)

    meta: dict[int, tuple[str, str, str]] = {}
    for cid, sub in df.groupby("cluster"):
        meta[int(cid)] = commonality(sub)
    df["cluster"], meta = split_zr_y_by_host(df, df["cluster"], meta)
    df["cluster"], meta = split_ce_by_y(df, df["cluster"], meta)
    df["cluster"], meta = split_zr_la_by_sd(df, df["cluster"], meta)
    df["cluster"], meta = move_points_to_zr_la(df, df["cluster"], meta)
    df["role"] = df["cluster"].map(lambda c: meta[int(c)][0])
    df["commonality"] = df["cluster"].map(lambda c: meta[int(c)][1])
    df["commonality_note"] = df["cluster"].map(lambda c: meta[int(c)][2])

    plt.rcParams.update(
        {
            "font.sans-serif": ["Microsoft YaHei", "SimHei", "DejaVu Sans"],
            "axes.unicode_minus": False,
            "font.size": 10,
            "axes.labelsize": 11,
            "axes.titlesize": 12,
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
    overlays = load_ellipse_overlays()
    if overlays:
        print(f"Using PPTX ellipse overlays for: {', '.join(sorted(overlays))}")
    order = (
        df.groupby("cluster")["gamma_M"].median().sort_values(ascending=False).index.tolist()
    )
    for cid in order:
        sub = df[df["cluster"] == cid]
        role, label, _note = meta[int(cid)]
        col = ROLE_COLOR.get(role, INK)
        pts = sub[["radius_SD_A", "gamma_M"]].to_numpy()
        poly = overlays.get(role)
        if poly is None:
            poly = cluster_ellipse_poly(pts, role)
        if poly is not None:
            ax.add_patch(
                Polygon(
                    poly,
                    closed=True,
                    facecolor=col,
                    alpha=0.10,
                    edgecolor=col,
                    linewidth=1.15,
                    zorder=1,
                    joinstyle="round",
                )
            )
        ax.scatter(
            sub["radius_SD_A"],
            sub["gamma_M"],
            c=col,
            s=30,
            alpha=0.95,
            edgecolors="white",
            linewidths=0.35,
            zorder=3,
            label=label,
        )

    ax.set_xlim(0.0, 0.165)
    ax.set_ylim(-0.004, 0.096)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.grid(True, linestyle=":", color=GRID)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="upper left", fontsize=9)
    fig.tight_layout()

    stems = [export_stem or STEM, STEM_C]
    for stem in stems:
        stem.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(stem.with_suffix(".png"), facecolor="white")
        fig.savefig(stem.with_suffix(".pdf"), facecolor="white")
        print(f"Wrote {stem.with_suffix('.png')}")
    plt.close(fig)
    plot_gamma_bar(df, meta, order)
    if not write_table:
        return

    keep = [
        c
        for c in (
            "rank_kappa",
            "metals",
            "re_tag",
            "n_F",
            "host",
            "cluster",
            "role",
            "commonality",
            "commonality_note",
            "has_Y",
            "has_La",
            "radius_SD_A",
            "gamma_M",
            "rho_C",
            "exp_label",
        )
        if c in df.columns
    ]
    out = df[keep].sort_values("gamma_M", ascending=False, kind="mergesort")
    TABLE.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(TABLE, index=False)
    if len(out) != n_before:
        raise SystemExit(f"row count changed: {n_before} -> {len(out)}")
    print(f"n={n_before}  k={k}  silhouette={scores[k]:.3f}")
    for cid in order:
        sub = df[df["cluster"] == cid]
        _role, label, note = meta[int(cid)]
        print(
            f"  {label:8s} n={len(sub):2d}  "
            f"Γ_M={sub['gamma_M'].median():.3f}  SD={sub['radius_SD_A'].median():.3f}  {note}"
        )
    print(f"Wrote {TABLE}")


def compact_formula(metals: str) -> str:
    return "".join(str(metals).split("-"))


def plot_gamma_bar(
    df: pd.DataFrame,
    meta: dict[int, tuple[str, str, str]],
    order: list,
    top_n: int = 10,
) -> None:
    """Horizontal bars of the top-n pass_C compositions by Γ_M, colored by cluster."""
    top = df.nlargest(top_n, "gamma_M", keep="first")
    plot = top.sort_values("gamma_M", ascending=True, kind="mergesort").copy()
    plot["tag"] = plot["metals"].map(compact_formula)
    colors = [ROLE_COLOR.get(str(role), INK) for role in plot["role"]]
    fig, ax = plt.subplots(figsize=(7.2, 4.8))
    y = np.arange(len(plot))
    ax.barh(
        y,
        plot["gamma_M"].to_numpy(),
        color=colors,
        height=0.72,
        edgecolor="white",
        linewidth=0.4,
    )
    ax.set_yticks(y)
    ax.set_yticklabels(plot["tag"].tolist(), fontsize=10)
    ax.set_xlabel("Mass disorder")
    ax.xaxis.grid(True, linestyle=":", color=GRID)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    seen = list(dict.fromkeys(plot.sort_values("gamma_M", ascending=False)["role"].tolist()))
    role_to_label = {meta[int(cid)][0]: meta[int(cid)][1] for cid in order}
    handles = [
        Line2D(
            [0],
            [0],
            marker="o",
            color="none",
            markerfacecolor=ROLE_COLOR.get(role, INK),
            markeredgecolor="white",
            markeredgewidth=0.4,
            markersize=7,
            label=role_to_label.get(role, role),
        )
        for role in seen
    ]
    ax.legend(
        handles=handles,
        frameon=False,
        loc="lower center",
        bbox_to_anchor=(0.5, 1.02),
        ncol=2,
        fontsize=9,
    )
    fig.tight_layout()
    for stem in (STEM_BAR, STEM_BAR_C):
        stem.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(stem.with_suffix(".png"), facecolor="white")
        fig.savefig(stem.with_suffix(".pdf"), facecolor="white")
        print(f"Wrote {stem.with_suffix('.png')}")
    plt.close(fig)


if __name__ == "__main__":
    main()
