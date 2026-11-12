"""Editable PowerPoint for the SD vs Γ_M cluster figure.

Scatter + axes are a background PNG with fixed margins; each cluster
envelope is a rotatable OVAL you can resize by hand in PowerPoint.

    python scripts/make_sd_gamma_clusters_pptx.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import cluster_sd_gamma_figure as cfg  # noqa: E402

TABLE = cfg.TABLE
OUT = ROOT / "docs" / "paper" / "figures" / "dicks" / "dicks_C_sd_vs_gamma_editable.pptx"
BG = ROOT / "docs" / "paper" / "figures" / "dicks" / "dicks_C_sd_vs_gamma_scatter_only.png"

XLIM = (0.0, 0.165)
YLIM = (-0.004, 0.096)

# Slide layout (inches) and matching figure pixel geometry.
SLIDE_W, SLIDE_H = 11.5, 7.2
PIC_L, PIC_T = 0.40, 0.30
PIC_W, PIC_H = 10.70, 6.40
# Axes box as fractions of the PNG (must match subplots_adjust below).
AX_LEFT, AX_RIGHT = 0.10, 0.98
AX_BOTTOM, AX_TOP = 0.12, 0.96


def hex_rgb(hex_color: str) -> RGBColor:
    h = hex_color.lstrip("#")
    return RGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def plot_box() -> tuple[float, float, float, float]:
    """Return plot-area left, top, width, height in slide inches."""
    left = PIC_L + AX_LEFT * PIC_W
    top = PIC_T + (1.0 - AX_TOP) * PIC_H
    width = (AX_RIGHT - AX_LEFT) * PIC_W
    height = (AX_TOP - AX_BOTTOM) * PIC_H
    return left, top, width, height


def ellipse_poly(pts: np.ndarray, role: str) -> np.ndarray | None:
    loose = cfg.LOOSE_ELLIPSE.get(role)
    poly = None
    if role in {"no_zr", "ce_hfce", "zrhfce_la"} and len(pts) >= 3:
        poly = cfg.grow_tight(pts, pad=1.40)
    elif loose and len(pts) >= 3:
        poly = cfg.grow_until_inside(pts, pad=loose["pad"], min_minor=loose["min_minor"])
        if poly is not None and "major_scale" in loose:
            poly = cfg.scale_major_axis(poly, float(loose["major_scale"]))
        if role in {"ce", "ce_sm"} and poly is not None:
            poly = cfg.scale_from_center(poly, 1.45)
    else:
        poly = cfg.tight_ellipse(pts, pad=1.14) if len(pts) >= 3 else None
    if poly is None and len(pts) == 2:
        poly = cfg.two_point_ellipse(pts)
    if poly is None:
        poly = cfg.ellipse_outline(pts, pad=1.12)
    return poly


def data_to_inch(x: float, y: float, box: tuple[float, float, float, float]) -> tuple[float, float]:
    left, top, width, height = box
    sx = left + (float(x) - XLIM[0]) / (XLIM[1] - XLIM[0]) * width
    sy = top + (YLIM[1] - float(y)) / (YLIM[1] - YLIM[0]) * height
    return sx, sy


def poly_to_oval_inches(
    poly: np.ndarray, box: tuple[float, float, float, float]
) -> tuple[float, float, float, float, float]:
    """(cx, cy, semi_major, semi_minor, pptx_rotation_deg) in inches."""
    slide = np.array([data_to_inch(x, y, box) for x, y in poly], dtype=float)
    center = slide.mean(axis=0)
    X = slide - center
    cov = np.cov(X.T)
    if not np.isfinite(cov).all():
        half = 0.5 * (slide.max(axis=0) - slide.min(axis=0))
        return float(center[0]), float(center[1]), float(half[0]), float(half[1]), 0.0
    _vals, vecs = np.linalg.eigh(cov)
    semis = [
        0.5 * (float((X @ vecs[:, i]).max()) - float((X @ vecs[:, i]).min()))
        for i in range(2)
    ]
    i_maj = int(np.argmax(semis))
    major = vecs[:, i_maj]
    # y-down slide coords: atan2(dy, dx) = PowerPoint clockwise rotation.
    rot = float(np.degrees(np.atan2(major[1], major[0])))
    return (
        float(center[0]),
        float(center[1]),
        float(semis[i_maj]),
        float(semis[1 - i_maj]),
        rot,
    )


def write_scatter_only(df: pd.DataFrame) -> Path:
    plt.rcParams.update(
        {
            "font.sans-serif": ["Microsoft YaHei", "SimHei", "DejaVu Sans"],
            "axes.unicode_minus": False,
            "font.size": 11,
            "figure.dpi": 150,
            "savefig.dpi": 300,
        }
    )
    # Aspect matches PIC_W : PIC_H so fractions map 1:1 onto the slide picture.
    fig_w = PIC_W
    fig_h = PIC_H
    fig, ax = plt.subplots(figsize=(fig_w, fig_h))
    fig.subplots_adjust(left=AX_LEFT, right=AX_RIGHT, bottom=AX_BOTTOM, top=AX_TOP)
    order = (
        df.groupby("cluster")["gamma_M"].median().sort_values(ascending=False).index.tolist()
    )
    for cid in order:
        sub = df[df["cluster"] == cid]
        role = str(sub["role"].iloc[0])
        label = str(sub["commonality"].iloc[0])
        col = cfg.ROLE_COLOR.get(role, cfg.INK)
        ax.scatter(
            sub["radius_SD_A"],
            sub["gamma_M"],
            c=col,
            s=36,
            alpha=0.95,
            edgecolors="white",
            linewidths=0.35,
            zorder=3,
            label=label,
        )
    ax.set_xlim(*XLIM)
    ax.set_ylim(*YLIM)
    ax.set_xlabel("Size disorder (Å)")
    ax.set_ylabel("Mass disorder")
    ax.grid(True, linestyle=":", color=cfg.GRID)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="upper left", fontsize=10)
    BG.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(BG, facecolor="white", bbox_inches=None, pad_inches=0)
    plt.close(fig)
    return BG


def add_oval(
    slide,
    cx: float,
    cy: float,
    a: float,
    b: float,
    rot: float,
    color: RGBColor,
    name: str,
) -> None:
    sh = slide.shapes.add_shape(
        MSO_SHAPE.OVAL,
        Inches(cx - a),
        Inches(cy - b),
        Inches(2.0 * a),
        Inches(2.0 * b),
    )
    sh.name = f"ellipse_{name}"
    sh.rotation = rot
    sh.fill.solid()
    sh.fill.fore_color.rgb = color
    solid = sh.fill._xPr.solidFill
    srgb = solid.find(qn("a:srgbClr"))
    if srgb is not None:
        srgb.append(srgb.makeelement(qn("a:alpha"), {"val": "12000"}))  # 12%
    sh.line.color.rgb = color
    sh.line.width = Pt(1.25)


def add_label(slide, cx: float, cy: float, text: str, color: RGBColor) -> None:
    box_w, box_h = 1.40, 0.30
    tb = slide.shapes.add_textbox(
        Inches(cx - box_w / 2),
        Inches(cy - box_h / 2),
        Inches(box_w),
        Inches(box_h),
    )
    tb.name = f"label_{text}"
    tf = tb.text_frame
    tf.word_wrap = False
    tf.anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    run = p.add_run()
    run.text = text
    run.font.size = Pt(11)
    run.font.bold = True
    run.font.color.rgb = color
    run.font.name = "Arial"


def build() -> Path:
    df = pd.read_csv(TABLE)
    write_scatter_only(df)
    box = plot_box()

    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W)
    prs.slide_height = Inches(SLIDE_H)
    slide = prs.slides.add_slide(prs.slide_layouts[6])

    pic = slide.shapes.add_picture(str(BG), Inches(PIC_L), Inches(PIC_T), width=Inches(PIC_W))
    pic.name = "scatter_background"

    order = (
        df.groupby("cluster")["gamma_M"].median().sort_values(ascending=False).index.tolist()
    )
    for cid in order:
        sub = df[df["cluster"] == cid]
        role = str(sub["role"].iloc[0])
        label = str(sub["commonality"].iloc[0])
        col = hex_rgb(cfg.ROLE_COLOR.get(role, cfg.INK))
        pts = sub[["radius_SD_A", "gamma_M"]].to_numpy()
        poly = ellipse_poly(pts, role)
        if poly is None:
            continue
        cx, cy, a, b, rot = poly_to_oval_inches(poly, box)
        add_oval(slide, cx, cy, a, b, rot, col, label)
        add_label(slide, cx, cy, label, col)

    note = slide.shapes.add_textbox(Inches(0.4), Inches(6.78), Inches(10.7), Inches(0.32))
    run = note.text_frame.paragraphs[0].add_run()
    run.text = (
        "Selection Pane → ellipse_* ：拖拽角点改大小，旋转手柄改倾角；"
        "底图为无椭圆散点图。"
    )
    run.font.size = Pt(11)
    run.font.color.rgb = RGBColor(0x5A, 0x66, 0x75)
    run.font.name = "Microsoft YaHei"

    OUT.parent.mkdir(parents=True, exist_ok=True)
    try:
        prs.save(OUT)
        return OUT
    except PermissionError:
        alt = OUT.with_name(OUT.stem + "_v2.pptx")
        prs.save(alt)
        return alt


if __name__ == "__main__":
    path = build()
    print(f"Wrote {path}")
