"""Current fluorite HEO screening funnel (methods chapter).

Pool: 11 cations (no Nb/Mo/W/Lu/Tm). Narrows twice:
C(11,5)=462 → must contain Ce → 210 → ρ_C < 1 → 97.
Γ_M then ranks the pass set (YSm may be added → 98 for Fig. 2).

Side cards give English method briefs with formulas for the composition
gate, synthesizability cut, and thermal-transport ranking.

    python scripts/make_screening_funnel_infographic.py
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Polygon

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "paper" / "figures"
STEM = OUT / "fig_screening_funnel"

NAVY = "#0F2C4C"
INK = "#1C1C1C"
MUTED = "#5C6770"
GRID = "#D0D7DE"


def band(ax, y_top, y_bot, w_top, w_bot, face, edge, cx=50.0):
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
            edgecolor=edge,
            linewidth=1.35,
            alpha=0.92,
            zorder=2,
            joinstyle="round",
        )
    )


def method_card(ax, x, y, w, h, title, lines, face):
    ax.add_patch(
        FancyBboxPatch(
            (x, y - h / 2),
            w,
            h,
            boxstyle="round,pad=0.28,rounding_size=0.55",
            facecolor=face,
            edgecolor="none",
            zorder=4,
        )
    )
    ax.text(
        x + 1.1,
        y + h / 2 - 1.55,
        title,
        ha="left",
        va="center",
        fontsize=10.5,
        fontweight="bold",
        color=NAVY,
        zorder=5,
    )
    yy = y + h / 2 - 3.35
    for line in lines:
        ax.text(
            x + 1.1,
            yy,
            line,
            ha="left",
            va="center",
            fontsize=8.3,
            color=MUTED,
            zorder=5,
            linespacing=1.25,
        )
        yy -= 1.55


def main() -> None:
    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Microsoft YaHei", "SimHei", "Arial", "DejaVu Sans"],
            "axes.unicode_minus": False,
            "mathtext.fontset": "dejavusans",
            "figure.dpi": 160,
            "savefig.dpi": 300,
            "pdf.fonttype": 42,
        }
    )
    fig = plt.figure(figsize=(13.6, 11.2), facecolor="white")
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")

    ax.text(
        50,
        97.0,
        "缺陷萤石等摩尔五元筛选漏斗",
        ha="center",
        va="center",
        fontsize=20,
        fontweight="bold",
        color=NAVY,
    )
    ax.text(
        50,
        93.4,
        r"11-cation pool  ·  Fm$\bar{3}$m  ·  charge-compensating $\delta$  ·  "
        r"step 1: $\rho_C$  ·  step 2: $\Gamma_M$",
        ha="center",
        va="center",
        fontsize=10.5,
        color=MUTED,
    )

    elements = ["Zr", "Hf", "Ce", "Y", "La", "Sm", "Gd", "Dy", "Ho", "Er", "Yb"]
    strip_y = 88.2
    ax.add_patch(
        FancyBboxPatch(
            (18.5, strip_y - 2.35),
            63.0,
            4.7,
            boxstyle="round,pad=0.18,rounding_size=0.45",
            facecolor="#F4F7FA",
            edgecolor=GRID,
            linewidth=0.9,
            zorder=3,
        )
    )
    for i, name in enumerate(elements):
        ax.text(
            21.8 + i * 5.4,
            strip_y,
            name,
            ha="center",
            va="center",
            fontsize=10.5,
            fontweight="bold",
            color=NAVY,
            zorder=4,
        )
    ax.text(
        50,
        83.6,
        "Excluded from the pool: Nb, Mo, W, Lu, Tm",
        ha="center",
        va="center",
        fontsize=8.8,
        color=MUTED,
    )

    cx = 72.0
    stages = [
        (80.0, 73.2, 38.0, 33.0, "#3E8EC4", "#1F5F8B", "462", r"$C(11,5)$"),
        (73.2, 61.0, 33.0, 24.0, "#7AAF3E", "#4E7A22", "210", "must contain Ce"),
        (61.0, 45.0, 24.0, 16.5, "#E0A31A", "#B07A12", "97", r"$\rho_C<1$"),
        (45.0, 31.5, 16.5, 13.0, "#D24B3E", "#9A2E26", "97", r"rank by $\Gamma_M$"),
    ]
    for y0, y1, w0, w1, face, edge, num, lab in stages:
        band(ax, y0, y1, w0, w1, face, edge, cx=cx)
        mid = (y0 + y1) / 2
        ax.text(cx, mid + 1.05, num, ha="center", va="center", fontsize=17, fontweight="bold", color="white", zorder=5)
        ax.text(cx, mid - 1.55, lab, ha="center", va="center", fontsize=8.8, color="white", zorder=5)

    # left method cards (English + formulas)
    method_card(
        ax,
        2.2,
        76.5,
        42.0,
        8.8,
        "① Search space",
        [
            r"Equimolar pentaries; Shannon CN = 8 for all 11 cations.",
            r"Enumeration $C(11,5)=462$. Structure family does not cut.",
        ],
        "#EAF3FB",
    )
    method_card(
        ax,
        2.2,
        65.8,
        42.0,
        10.2,
        "② Composition gate",
        [
            r"Hard gate: every formula must contain Ce (fluorite host).",
            r"$n_F=\#\{\mathrm{Zr,Hf,Ce}\}$ is a host label, not a gate.",
            r"Passers: 210 ($n_F=1/2/3 = 70/112/28$).",
        ],
        "#F1F7E8",
    )
    method_card(
        ax,
        2.2,
        51.2,
        42.0,
        15.8,
        "③ Synthesizability",
        [
            r"Charge-compensating defect fluorite SQS at $\delta=\frac{1}{2}(n-n_F)/n$.",
            r"$\Delta H_{\mathrm{HEO}}=\varepsilon_{\mathrm{SQS}}-\frac{1}{n}\sum_i\varepsilon_i$",
            r"$\rho_C=\frac{1}{\sqrt{2}}\sqrt{(\sigma_{E_i}/w_\sigma)^2+(\Delta H_{\mathrm{HEO}}/w_H)^2}$",
            r"$w_\sigma=\mathrm{median}(\sigma_{E_i})=58.1\,\mathrm{meV}$,  $w_H=2k_BT=219\,\mathrm{meV}$",
            r"Keep $\rho_C<1$ → 97 (205 of 210 enter the plane).",
        ],
        "#FFF6E4",
    )
    method_card(
        ax,
        2.2,
        35.4,
        42.0,
        13.2,
        "④ Thermal-transport ranking",
        [
            r"Rank only the $\rho_C$ passers by mass disorder (descending):",
            r"$\Gamma_M=\sum_i x_i(1-M_i/\overline{M})^2$",
            r"Size disorder $\mathrm{SD}=[\frac{1}{n-1}\sum_i(r_i-\bar{r})^2]^{1/2}$",
            r"is mapped, not used to rewrite the rank. Top 10 below.",
        ],
        "#FDECEA",
    )

    # outlet: top 10 table strip
    ax.add_patch(
        FancyBboxPatch(
            (8.0, 4.2),
            84.0,
            21.5,
            boxstyle="round,pad=0.28,rounding_size=0.55",
            facecolor="#F7F8F4",
            edgecolor=GRID,
            linewidth=0.9,
            zorder=3,
        )
    )
    ax.text(
        50,
        23.2,
        r"Outlet · top 10 by $\Gamma_M$ on the ranking set (98 = 97 + ZrHfCeYSm)",
        ha="center",
        va="center",
        fontsize=11,
        fontweight="bold",
        color=NAVY,
        zorder=4,
    )

    top10 = [
        ("1", "ZrHfCeYYb", "0.082", "single"),
        ("2", "ZrHfCeYEr", "0.079", "single"),
        ("3", "ZrHfCeYHo", "0.078", "untested"),
        ("4", "ZrHfCeYDy", "0.076", "single"),
        ("5", "ZrCeYErYb", "0.075", "untested"),
        ("6", "ZrCeYHoYb", "0.073", "untested"),
        ("7", "ZrCeYDyYb", "0.072", "untested"),
        ("8", "ZrHfCeYSm", "0.072", "single*"),
        ("9", "ZrHfCeYLa", "0.070", "secondary"),
        ("10", "ZrCeYGdYb", "0.070", "untested"),
    ]
    headers = ["rank", "composition", r"$\Gamma_M$", "XRD"]
    xs = [14.5, 36.0, 58.5, 76.5]
    for x, h in zip(xs, headers):
        ax.text(x, 20.4, h, ha="center", va="center", fontsize=8.5, fontweight="bold", color=NAVY, zorder=4)
    for i, (rk, name, g, xrd) in enumerate(top10):
        yy = 18.6 - i * 1.35
        vals = [rk, name, g, xrd]
        for x, v in zip(xs, vals):
            ax.text(x, yy, v, ha="center", va="center", fontsize=8.0, color=INK, zorder=4)
    ax.text(
        50,
        5.5,
        r"* ZrHfCeYSm has $\rho_C=1.05$ (outside the ellipse) and is merged only for Fig. 2. "
        r"XRD does not rewrite ranks.",
        ha="center",
        va="center",
        fontsize=7.8,
        color=MUTED,
        zorder=4,
    )

    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(STEM.with_suffix(".png"), facecolor="white")
    fig.savefig(STEM.with_suffix(".pdf"), facecolor="white")

    fig2, ax2 = plt.subplots(figsize=(7.4, 3.4), facecolor="white")
    labels = ["C(11,5)", "must contain Ce", r"$\rho_C<1$", r"rank by $\Gamma_M$"]
    values = [462, 210, 97, 97]
    colors = ["#3E8EC4", "#7AAF3E", "#E0A31A", "#D24B3E"]
    y = list(range(len(labels)))[::-1]
    bars = ax2.barh(y, values, color=colors, height=0.62, edgecolor="white", linewidth=0.6)
    ax2.set_yticks(y)
    ax2.set_yticklabels(labels)
    ax2.set_xlabel("Number of compositions")
    ax2.set_xlim(0, 520)
    ax2.xaxis.grid(True, linestyle=":", color=GRID)
    ax2.set_axisbelow(True)
    for bar, v in zip(bars, values):
        ax2.text(
            v + 8,
            bar.get_y() + bar.get_height() / 2,
            str(v),
            va="center",
            fontsize=10,
            color=NAVY,
            fontweight="bold",
        )
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.set_title("Defect-fluorite screening funnel (11-cation pool)", loc="left", color=NAVY)
    ax2.text(
        0.0,
        -0.22,
        r"Composition gate then $\rho_C$; $\Gamma_M$ ranks the same 97 (Fig. 2 may add YSm → 98).",
        transform=ax2.transAxes,
        fontsize=8.5,
        color=MUTED,
    )
    fig2.tight_layout()
    fig2.subplots_adjust(bottom=0.22)
    bar_stem = OUT / "fig2_funnel"
    fig2.savefig(bar_stem.with_suffix(".png"), facecolor="white", dpi=300)
    fig2.savefig(bar_stem.with_suffix(".pdf"), facecolor="white")
    plt.close(fig2)
    plt.close(fig)
    print(STEM.with_suffix(".png"))
    print(bar_stem.with_suffix(".png"))


if __name__ == "__main__":
    main()
