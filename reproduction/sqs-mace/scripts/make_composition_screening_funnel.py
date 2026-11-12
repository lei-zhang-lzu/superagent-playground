"""Composition Screening funnel — same visual style as the paper figure,
with methods-chapter content (11-cation pool → Ce gate → ρ_C → Γ_M Top 10).

    python scripts/make_composition_screening_funnel.py
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Polygon

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "paper" / "figures"
STEM = OUT / "fig_screening_funnel"
ALT = OUT / "fig_composition_screening"

NAVY = "#1B3A5F"
INK = "#1A2332"
MUTED = "#5A6675"
BLUE = "#2F6DB5"
BLUE_EDGE = "#1E4F8A"
GREEN = "#2F8A4E"
GREEN_SOFT = "#E8F5EC"
YELLOW = "#C9A227"
YELLOW_SOFT = "#FBF3D8"
RED = "#C4473A"
RED_SOFT = "#FBE9E7"
PILL = "#E8F1FB"
OUTLET = "#2F8A4E"
GRID = "#C5CDD6"


def funnel_band(ax, y_top, y_bot, w_top, w_bot, face, cx=55.0):
    ax.add_patch(
        Polygon(
            [
                (cx - w_top / 2, y_top),
                (cx + w_top / 2, y_top),
                (cx + w_bot / 2, y_bot),
                (cx - w_bot / 2, y_bot),
            ],
            closed=True,
            facecolor=face,
            edgecolor="white",
            linewidth=2.4,
            alpha=0.96,
            zorder=2,
            joinstyle="round",
        )
    )


def soft_box(ax, x, y, w, h, face, edge="#D7DEE7", lw=0.85, z=4):
    ax.add_patch(
        FancyBboxPatch(
            (x, y),
            w,
            h,
            boxstyle="round,pad=0.12,rounding_size=0.4",
            facecolor=face,
            edgecolor=edge,
            linewidth=lw,
            zorder=z,
        )
    )


def pill(ax, cx, cy, text, w=18.0, h=3.5):
    soft_box(ax, cx - w / 2, cy - h / 2, w, h, PILL, edge=BLUE_EDGE, lw=1.0)
    ax.text(cx, cy, text, ha="center", va="center", fontsize=10, fontweight="bold", color=NAVY, zorder=5)


def chip(ax, x, y, w, h, lines, face, title_size=8.6, body_size=7.4):
    soft_box(ax, x, y, w, h, face)
    n = len(lines)
    top = y + h - 0.85
    step = (h - 1.1) / max(n, 1)
    for i, line in enumerate(lines):
        ax.text(
            x + w / 2,
            top - i * step,
            line,
            ha="center",
            va="center",
            fontsize=title_size if i == 0 else body_size,
            fontweight="bold" if i == 0 else "normal",
            color=INK if i == 0 else MUTED,
            zorder=5,
        )


def side_label(ax, x, y, w, h, lines, face):
    soft_box(ax, x, y, w, h, face, edge="none", lw=0)
    for i, line in enumerate(lines):
        ax.text(
            x + w / 2,
            y + h / 2 + (len(lines) / 2 - 0.5 - i) * 1.55,
            line,
            ha="center",
            va="center",
            fontsize=9.2,
            fontweight="bold",
            color="white",
            zorder=5,
            rotation=90,
        )


def main() -> None:
    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Arial", "DejaVu Sans", "Microsoft YaHei"],
            "axes.unicode_minus": False,
            "mathtext.fontset": "dejavusans",
            "figure.dpi": 160,
            "savefig.dpi": 320,
            "pdf.fonttype": 42,
        }
    )

    fig = plt.figure(figsize=(10.4, 13.6), facecolor="white")
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")

    ax.text(50, 97.0, "Composition Screening", ha="center", va="center", fontsize=22, fontweight="bold", color=NAVY)
    ax.text(
        50,
        94.2,
        r"Fluorite $AO_2$  |  $Fm\bar{3}m$  |  Equimolar Five-Component Oxides",
        ha="center",
        va="center",
        fontsize=11,
        color=MUTED,
    )

    cx = 55.0
    funnel_band(ax, 89.0, 61.5, 62, 44, BLUE, cx=cx)
    funnel_band(ax, 61.5, 35.5, 44, 28, YELLOW, cx=cx)
    funnel_band(ax, 35.5, 13.5, 28, 15, RED, cx=cx)

    # Side labels (match original left badges)
    side_label(ax, 8.5, 68.5, 5.0, 16.0, ["Composition", "Screening"], GREEN)
    side_label(ax, 8.5, 41.5, 5.0, 15.0, ["Synthesizability"], YELLOW)
    side_label(ax, 8.5, 17.5, 5.0, 14.0, ["Thermal-", "Transport", "Assessment"], RED)

    # ---- Tier 1: composition ----
    soft_box(ax, 32.5, 80.5, 45.0, 7.2, "white", edge="#8FA3B8", lw=1.15)
    # dashed look via second thin box
    ax.text(55.0, 86.3, "Candidate composition space", ha="center", va="center", fontsize=8.0, color=MUTED, zorder=5)
    rows = [
        ["Zr", "Hf", "Ce", "Y", "La"],
        ["Sm", "Gd", "Dy", "Ho", "Er"],
        ["Yb"],
    ]
    for ri, row in enumerate(rows):
        x0 = 55.0 - (len(row) - 1) * 4.2
        for ci, el in enumerate(row):
            ax.text(
                x0 + ci * 8.4,
                84.7 - ri * 1.45,
                el,
                ha="center",
                va="center",
                fontsize=10.0,
                fontweight="bold",
                color=NAVY,
                zorder=5,
            )

    soft_box(ax, 42.0, 77.0, 26.0, 2.9, "white", edge=GRID)
    ax.text(55.0, 78.45, r"$C(11,5)=462$", ha="center", va="center", fontsize=11, fontweight="bold", color=NAVY, zorder=5)

    chip(
        ax,
        29.5,
        69.2,
        24.0,
        5.8,
        ["Shannon CN = 8", "Pool definition (no radius cut)", "Excluded: Nb, Mo, W, Lu, Tm"],
        GREEN_SOFT,
    )
    chip(
        ax,
        56.5,
        69.2,
        24.0,
        5.8,
        ["Hard gate: must contain Ce", r"$n_F=\#\{\mathrm{Zr,Hf,Ce}\}$ label only", "Passers: 210"],
        GREEN_SOFT,
    )
    pill(ax, 55.0, 64.8, "210 Candidates")

    # ---- Tier 2: synthesizability ----
    chip(
        ax,
        31.0,
        51.0,
        48.0,
        7.8,
        [
            r"Charge-compensating $\delta=\frac{1}{2}(n-n_F)/n$  on defect-fluorite SQS",
            r"$\Delta H_{\mathrm{HEO}}=\varepsilon_{\mathrm{SQS}}-\frac{1}{n}\sum_i\varepsilon_i$",
            r"$\rho_C=\frac{1}{\sqrt{2}}\sqrt{(\sigma_{E_i}/w_\sigma)^2+(\Delta H_{\mathrm{HEO}}/w_H)^2}$",
        ],
        YELLOW_SOFT,
        title_size=8.2,
        body_size=7.6,
    )
    chip(
        ax,
        31.0,
        43.4,
        22.5,
        5.6,
        [
            r"$w_\sigma=\mathrm{median}=58.1\,\mathrm{meV}$",
            r"$w_H=2k_BT=219\,\mathrm{meV}$",
            r"(1000 $^\circ$C hold)",
        ],
        YELLOW_SOFT,
        title_size=7.8,
        body_size=7.2,
    )
    chip(
        ax,
        56.5,
        43.4,
        22.5,
        5.6,
        [r"Ellipse cut: $\rho_C<1$", "205 of 210 enter plane", "Passers: 97"],
        YELLOW_SOFT,
        title_size=7.8,
        body_size=7.2,
    )
    pill(ax, 55.0, 39.0, "97 Candidates")

    # ---- Tier 3: thermal transport ----
    chip(
        ax,
        37.0,
        25.5,
        36.0,
        7.4,
        [
            r"Rank $\rho_C$ passers by $\Gamma_M$ (descending)",
            r"$\Gamma_M=\sum_i x_i(1-M_i/\overline{M})^2$",
            r"Size disorder SD mapped; does not rewrite rank",
        ],
        RED_SOFT,
        title_size=8.0,
        body_size=7.2,
    )
    chip(
        ax,
        37.0,
        18.8,
        36.0,
        4.8,
        [
            r"Outlet: Top 10 by $\Gamma_M$",
            r"Ranking set 98 = 97 + ZrHfCeYSm (Fig. 2)",
        ],
        RED_SOFT,
        title_size=8.0,
        body_size=7.2,
    )

    soft_box(ax, 41.5, 8.2, 27.0, 4.4, OUTLET, edge=OUTLET, lw=0)
    ax.text(55.0, 10.4, "Top-10 Candidates", ha="center", va="center", fontsize=11.5, fontweight="bold", color="white", zorder=5)

    ax.text(
        50,
        4.2,
        r"XRD does not rewrite ranks.  $\rho_C$ does not set a radius floor; "
        r"$\Gamma_M$ does not rewrite synthesizability.",
        ha="center",
        va="center",
        fontsize=7.6,
        color=MUTED,
    )

    OUT.mkdir(parents=True, exist_ok=True)
    for path in (STEM, ALT):
        fig.savefig(path.with_suffix(".png"), facecolor="white")
        fig.savefig(path.with_suffix(".pdf"), facecolor="white")
    plt.close(fig)
    print(STEM.with_suffix(".png"))
    print(ALT.with_suffix(".png"))


if __name__ == "__main__":
    main()
