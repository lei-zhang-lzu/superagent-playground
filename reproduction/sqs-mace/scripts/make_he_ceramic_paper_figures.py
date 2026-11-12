"""论文/答辩用图。数据来自 energy_gate 与 kappa 表，改叙事请改本文件再跑。

    python scripts/make_he_ceramic_paper_figures.py
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "paper" / "figures"
ENERGY = ROOT / "outputs" / "he_ceramic_screen" / "energy_gate" / "ranked_energy.csv"
KAPPA = ROOT / "outputs" / "he_ceramic_screen" / "kappa" / "ranked_kappa_n5.csv"
ORDER = ROOT / "outputs" / "he_ceramic_screen" / "fluorite_delta_pyro_ctype" / "ranked_order_unmix.csv"

NAVY = "#0F2C4C"
TEAL = "#1A6B6B"
ACCENT = "#C45C26"
GREEN = "#2E7D4F"
RED = "#A33B3B"
GOLD = "#B8860B"
MUTED = "#5A6470"
INK = "#1C1C1C"
GRID = "#D0D7DE"

BOX = {
    "pyro": 45.9208550960426,
    "delta": 18.71059672134833,
    "compete": 126.47130284421948,
}


def style() -> None:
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


def save(fig: plt.Figure, name: str) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / name
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    print(f"Wrote {path}")
    return path


def _box(ax, x, y, w, h, title, body, col, title_size=11, body_size=8.5, title_pad=1.5, body_pad=4.6):
    ax.add_patch(
        mpatches.FancyBboxPatch(
            (x, y),
            w,
            h,
            boxstyle="round,pad=0.35,rounding_size=0.6",
            facecolor="white",
            edgecolor=col,
            linewidth=1.5,
        )
    )
    ax.text(x + w / 2, y + h - title_pad, title, ha="center", va="top", fontsize=title_size, fontweight="bold", color=col)
    ax.text(x + w / 2, y + h - body_pad, body, ha="center", va="top", fontsize=body_size, color=INK, linespacing=1.38)


def _arrow(ax, x0, x1, y, color=MUTED):
    ax.annotate(
        "",
        xy=(x1, y),
        xytext=(x0, y),
        arrowprops=dict(arrowstyle="-|>", color=color, lw=1.5, mutation_scale=11),
    )


def fig_pipeline() -> None:
    """短条：答辩「方法协议」页仍用这一张。"""
    fig, ax = plt.subplots(figsize=(7.4, 2.35))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 2.4)
    ax.axis("off")
    stages = [
        (0.15, "搜索空间", "C(11,5)=462\n等摩尔五元，均有 CN=8", TEAL),
        (2.55, "成分门", "必须含 Ce → 210\n结构族不再削减", NAVY),
        (4.95, "结构竞争", "电荷补偿 δ 上报告\nΔE_order 与 ΔE_unmix", ACCENT),
        (7.35, "热输运排序", "210 条按 Γ_M 降序\n声速不参与", GREEN),
    ]
    for x, title, body, col in stages:
        ax.add_patch(
            mpatches.FancyBboxPatch(
                (x, 0.35),
                2.15,
                1.7,
                boxstyle="round,pad=0.04,rounding_size=0.08",
                facecolor="white",
                edgecolor=col,
                linewidth=1.6,
            )
        )
        ax.text(x + 1.075, 1.72, title, ha="center", va="center", fontsize=12, fontweight="bold", color=col)
        ax.text(x + 1.075, 0.95, body, ha="center", va="center", fontsize=9, color=INK)
    for x in (2.3, 4.7, 7.1):
        ax.annotate(
            "",
            xy=(x + 0.22, 1.2),
            xytext=(x - 0.18, 1.2),
            arrowprops=dict(arrowstyle="-|>", color=MUTED, lw=1.4),
        )
    save(fig, "fig1_pipeline.png")


def _panel(ax, x, y, w, h, col, alpha=0.07):
    ax.add_patch(
        mpatches.FancyBboxPatch(
            (x, y),
            w,
            h,
            boxstyle="round,pad=0.45,rounding_size=1.1",
            facecolor=col,
            edgecolor=col,
            linewidth=1.35,
            alpha=1.0,
            mutation_aspect=1,
        )
    )
    ax.add_patch(
        mpatches.FancyBboxPatch(
            (x + 0.12, y + 0.12),
            w - 0.24,
            h - 0.24,
            boxstyle="round,pad=0.35,rounding_size=0.9",
            facecolor="white",
            edgecolor="none",
            linewidth=0,
        )
    )
    ax.add_patch(
        mpatches.FancyBboxPatch(
            (x, y),
            w,
            h,
            boxstyle="round,pad=0.45,rounding_size=1.1",
            facecolor="none",
            edgecolor=col,
            linewidth=1.45,
        )
    )


def _atom(ax, x, y, r, facecolor, edge=NAVY, lw=0.7, z=4):
    ax.add_patch(
        mpatches.Circle((x, y), r, facecolor=facecolor, edgecolor=edge, linewidth=lw, zorder=z)
    )


def _draw_fluorite(ax, cx, cy, s=1.0):
    """立方萤石示意：大阳离子 + 小氧。不是精确晶体学投影。"""
    cats = [(-1.15, 0.95), (1.15, 0.95), (-1.15, -0.95), (1.15, -0.95), (0.0, 0.0)]
    cols = [TEAL, NAVY, GOLD, ACCENT, GREEN]
    for (dx, dy), c in zip(cats, cols):
        _atom(ax, cx + dx * s, cy + dy * s, 0.95 * s, c, lw=0.8)
    ox = [(-0.55, 0.0), (0.55, 0.0), (0.0, 0.55), (0.0, -0.55), (0.72, 0.72), (-0.72, -0.72)]
    for dx, dy in ox:
        _atom(ax, cx + dx * s, cy + dy * s, 0.38 * s, "#F4F1EA", edge=MUTED, lw=0.6, z=5)
    ax.plot(
        [cx - 1.7 * s, cx + 1.7 * s, cx + 1.7 * s, cx - 1.7 * s, cx - 1.7 * s],
        [cy - 1.45 * s, cy - 1.45 * s, cy + 1.45 * s, cy + 1.45 * s, cy - 1.45 * s],
        color=GRID,
        lw=0.8,
        zorder=2,
    )


def _draw_pool(ax, cx, cy):
    rng = np.random.default_rng(3)
    pal = [TEAL, NAVY, GOLD, ACCENT, GREEN, MUTED, "#6B8F71"]
    for i in range(18):
        ang = 2 * np.pi * i / 18
        rad = 2.15 + 0.35 * rng.random()
        _atom(ax, cx + rad * np.cos(ang), cy + 0.35 + rad * 0.55 * np.sin(ang), 0.42, pal[i % len(pal)], lw=0.5)
    ax.text(cx, cy - 2.55, "11 元池", ha="center", va="top", fontsize=8, color=MUTED)


def _draw_sieve(ax, cx, cy):
    ax.add_patch(mpatches.Polygon(
        [(cx - 3.2, cy + 2.4), (cx + 3.2, cy + 2.4), (cx + 1.35, cy - 1.55), (cx - 1.35, cy - 1.55)],
        closed=True, facecolor="#E8EEF2", edgecolor=NAVY, lw=1.3, zorder=2,
    ))
    for x in np.linspace(cx - 1.05, cx + 1.05, 5):
        ax.plot([x, x], [cy - 1.45, cy + 0.35], color=NAVY, lw=1.1, zorder=3)
    _atom(ax, cx - 0.55, cy + 1.35, 0.38, TEAL)
    _atom(ax, cx + 0.45, cy + 1.55, 0.38, GOLD)
    _atom(ax, cx, cy - 2.35, 0.42, GREEN)
    ax.text(cx, cy - 3.15, "半径齐全 · 含 Ce", ha="center", va="top", fontsize=7.8, color=MUTED)


def _draw_sizes(ax, cx, cy):
    rs = (0.28, 0.40, 0.55, 0.72, 0.88)
    xs = np.linspace(cx - 2.4, cx + 2.4, 5)
    for x, r, c in zip(xs, rs, (TEAL, GREEN, GOLD, ACCENT, NAVY)):
        _atom(ax, x, cy - 0.15 + r, r, c, lw=0.6)
    ax.annotate("", xy=(cx + 2.7, cy - 1.55), xytext=(cx - 2.7, cy - 1.55),
                arrowprops=dict(arrowstyle="<->", color=MUTED, lw=1.0))
    ax.text(cx, cy - 2.2, "radius_SD_A 小的在前", ha="center", va="top", fontsize=7.8, color=MUTED)


def _draw_sqs(ax, cx, cy):
    rng = np.random.default_rng(7)
    pal = [TEAL, NAVY, GOLD, ACCENT, GREEN]
    for i in range(4):
        for j in range(4):
            _atom(ax, cx - 1.95 + j * 1.28, cy - 1.55 + i * 1.08, 0.38, pal[int(rng.integers(0, 5))], lw=0.45)
    ax.text(cx, cy - 2.55, "满氧 SQS 无序", ha="center", va="top", fontsize=7.6, color=MUTED)


def _draw_mass(ax, cx, cy):
    hs = (1.05, 1.55, 2.45, 3.15, 1.95)
    cols = [TEAL, GOLD, NAVY, GREEN, ACCENT]
    for i, (h, c) in enumerate(zip(hs, cols)):
        x = cx - 2.25 + i * 1.12
        ax.add_patch(mpatches.Rectangle((x, cy - 0.85), 0.85, h, facecolor=c, alpha=0.88, lw=0))
    rs = (0.18, 0.26, 0.34, 0.44, 0.52)
    for i, (r, c) in enumerate(zip(rs, cols)):
        _atom(ax, cx - 1.85 + i * 1.12, cy - 2.05, r, c, lw=0.4)
    ax.text(cx, cy - 2.85, "Gamma_M  ·  半径只排先后", ha="center", va="top", fontsize=7.4, color=MUTED)


def _draw_funnel(ax, x, y, w, h):
    bands = [
        (462, "枚举 C(11,5)", GOLD, 1.00),
        (210, "必须含 Ce", GREEN, 0.62),
    ]
    top, bot = y + h, y
    n = len(bands)
    for i, (num, lab, col, frac) in enumerate(bands):
        t0 = top - i * h / n
        t1 = top - (i + 1) * h / n
        half0 = (w / 2) * (0.22 + 0.78 * (n - i) / n)
        half1 = (w / 2) * (0.22 + 0.78 * (n - i - 1) / n)
        cx = x + w / 2
        poly = [(cx - half0, t0), (cx + half0, t0), (cx + half1, t1), (cx - half1, t1)]
        ax.add_patch(mpatches.Polygon(poly, closed=True, facecolor=col, alpha=0.16, edgecolor=col, lw=1.2))
        ax.text(cx, 0.55 * t0 + 0.45 * t1, f"{num}   {lab}", ha="center", va="center",
                fontsize=8.6, fontweight="bold", color=col)


def fig_principle_flow() -> None:
    """格子 / 漏斗 / 能量插图的完整管线示意图（不是方框箭头流程图）。"""
    fig = plt.figure(figsize=(13.6, 8.6))
    ax = fig.add_axes([0.012, 0.018, 0.976, 0.965])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")

    ax.text(1.4, 97.8, "萤石高熵氧化物：完整筛选示意图", fontsize=17, fontweight="bold", color=NAVY, va="top")
    ax.text(
        1.4, 93.6,
        "目标相是满氧立方萤石 AO2，不是金红石相  ·  等摩尔五元  ·  无 Score0  ·  铪酸盐 A2B2O7 另线",
        fontsize=9.4, color=MUTED, va="top",
    )

    # --- left: crystal ---
    _panel(ax, 1.2, 52.5, 31.2, 38.4, TEAL)
    ax.text(16.8, 88.4, "格子：满氧萤石 AO2", ha="center", fontsize=12, fontweight="bold", color=TEAL)
    _draw_fluorite(ax, 16.8, 74.6, s=3.15)
    ax.text(
        16.8, 62.4,
        "Fm-3m   阳离子 CN=8（大球）\n氧在四面体空隙 CN=4（小球）\n写成 (M)O2，硬门不读氧空位\n锁 Ce：n_F=1,2,3 都含 Ce",
        ha="center", va="top", fontsize=8.3, color=INK, linespacing=1.45,
    )

    # --- mid: energy wells ---
    _panel(ax, 34.0, 52.5, 32.4, 38.4, NAVY)
    ax.text(50.2, 88.4, "能量：都在同一萤石格子上", ha="center", fontsize=12, fontweight="bold", color=NAVY)
    xs = np.linspace(37.4, 63.0, 220)
    well = 70.8 + 7.2 * ((xs - 50.2) / 12.4) ** 2
    ax.fill_between(xs, well, 83.2, color=NAVY, alpha=0.08, zorder=2)
    ax.plot(xs, well, color=NAVY, lw=1.6, zorder=3)
    ax.scatter([46.6, 50.2, 54.4], [72.4, 70.9, 73.1], s=28, c=[TEAL, GOLD, GREEN], zorder=4, edgecolors=NAVY, lw=0.4)
    ax.text(50.2, 67.6, "μ_mix / E_mix 只记录，不设阈值", ha="center", fontsize=8.2, color=INK)
    ax.text(
        50.2, 63.6,
        "Pitike  dH_mix：二元同格子对焓（11 元可评价）\n"
        "mu_mix = 配方内成对平均，只记录，不设阈值\n"
        "E_mix = E(SQS) - sum n_i Phi_i^F   都不是 G",
        ha="center", va="top", fontsize=8.1, color=INK, linespacing=1.42,
    )

    # --- right: not in gate ---
    _panel(ax, 67.8, 52.5, 30.8, 38.4, ACCENT)
    ax.text(83.2, 88.4, "这些不是这张图的主链", ha="center", fontsize=12, fontweight="bold", color=ACCENT)
    banned = [
        (72.2, 80.8, "Score0 加权总分"),
        (72.2, 75.2, "氧空位 / 价态锁 delta / VEC"),
        (72.2, 69.6, "用 CN=6 半径编入 Mo/W"),
        (72.2, 64.0, "XRD 给配方打分"),
        (72.2, 58.4, "铪酸盐 A2B2O7 管线"),
    ]
    for x, y, t in banned:
        ax.add_patch(mpatches.FancyBboxPatch((x, y - 1.55), 22.0, 4.4, boxstyle="round,pad=0.25,rounding_size=0.5",
                                             facecolor="#FBF6F2", edgecolor=ACCENT, lw=1.0))
        ax.plot([x + 1.25, x + 2.15], [y + 0.05, y + 1.05], color=ACCENT, lw=1.6, solid_capstyle="round")
        ax.plot([x + 1.25, x + 2.15], [y + 1.05, y + 0.05], color=ACCENT, lw=1.6, solid_capstyle="round")
        ax.text(x + 3.5, y + 0.55, t, va="center", fontsize=8.3, color=INK)

    # --- funnel ---
    ax.text(1.4, 49.6, "条数怎样收成 210", fontsize=12, fontweight="bold", color=NAVY, va="top")
    _draw_funnel(ax, 1.2, 18.6, 28.8, 28.6)
    ax.text(15.6, 16.8, "Nb、Mo、W、Lu、Tm 不进枚举池", ha="center", fontsize=7.6, color=MUTED)

    # --- four illustrated stations, no chevron strip ---
    stations = [
        (33.6, "11 元怎样相遇", _draw_pool, "C(11,5)=462 等摩尔五元\n不是盆地锁死搜索空间"),
        (50.2, "谁能进萤石题", _draw_sieve, "11 元均有 CN=8 半径\n含 Ce  →  210"),
        (66.8, "格子上乱与分", _draw_sqs, "补偿 δ 上报告\nΔE_order、ΔE_unmix"),
        (83.4, "质量怎样反差", _draw_mass, "210 条按 Γ_M 降序\n声速不参与排序"),
    ]
    for cx, title, draw, note in stations:
        ax.add_patch(mpatches.Circle((cx, 38.4), 8.85, facecolor="#F7F8F4", edgecolor=GRID, lw=1.1, zorder=1))
        ax.text(cx, 48.4, title, ha="center", fontsize=10, fontweight="bold", color=NAVY)
        draw(ax, cx, 38.0)
        ax.text(cx, 26.4, note, ha="center", va="top", fontsize=7.7, color=INK, linespacing=1.35)

    # harvest field: rejected gray dust vs 495 keepers (illustration, not a flow arrow)
    rng = np.random.default_rng(11)
    pal = [TEAL, NAVY, GOLD, ACCENT, GREEN]
    for _ in range(280):
        ax.scatter(
            38.5 + 22 * rng.random(),
            10.8 + 7.8 * rng.random(),
            s=9 + 10 * rng.random(),
            c=MUTED,
            alpha=0.38,
            zorder=1,
            linewidths=0,
        )
    for _ in range(90):
        ax.scatter(
            64.0 + 28 * rng.random(),
            11.4 + 7.6 * rng.random(),
            s=11 + 14 * rng.random(),
            c=pal[int(rng.integers(0, 5))],
            alpha=0.72,
            zorder=2,
            linewidths=0,
        )
    ax.text(47.5, 19.4, "未过门（示意）", ha="center", fontsize=8.0, color=MUTED)
    ax.text(78.0, 19.4, "210 过门配方（示意）", ha="center", fontsize=8.0, color=NAVY)

    ax.text(
        1.4, 7.8,
        "半径排序只决定 GPU 队首（SD 小的在前），不替代硬门。五元 E_mix 与有序分相都不是吉布斯自由能。",
        fontsize=8.3, color=MUTED, va="top",
    )
    ax.text(
        1.4, 4.2,
        "对照不画进主图：basin.py 的 45 条 ZrHfCe+RE；价态锁 delta 旧通道；铪酸盐 a2b2o7_hafnate。XRD 单相只贴标签。",
        fontsize=8.3, color=MUTED, va="top",
    )
    save(fig, "fig_principle_flow.png")
    extra = ROOT / "docs" / "萤石管线_原理与流程.png"
    extra.parent.mkdir(parents=True, exist_ok=True)
    extra.write_bytes((OUT / "fig_principle_flow.png").read_bytes())
    print(f"Wrote {extra}")


def fig_funnel() -> None:
    labels = [
        "C(11,5) 枚举",
        "含 Ce",
    ]
    values = [462, 210]
    colors = [ACCENT, NAVY]
    fig, ax = plt.subplots(figsize=(7.2, 2.8))
    y = np.arange(len(labels))[::-1]
    bars = ax.barh(y, values, color=colors, height=0.62, edgecolor="white", linewidth=0.6)
    ax.set_yticks(y)
    ax.set_yticklabels(labels)
    ax.set_xlabel("配方条数")
    ax.set_xlim(0, 620)
    ax.xaxis.grid(True, linestyle=":", color=GRID)
    ax.set_axisbelow(True)
    for bar, v in zip(bars, values):
        ax.text(
            v + 12,
            bar.get_y() + bar.get_height() / 2,
            str(v),
            va="center",
            fontsize=10,
            color=NAVY,
            fontweight="bold",
        )
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.text(0.0, -0.28, "结构族在本池中未再削减", transform=ax.transAxes, fontsize=9, color=MUTED)
    fig.tight_layout()
    fig.subplots_adjust(bottom=0.16)
    save(fig, "fig2_funnel.png")


def fig_energy_scatter(energy: pd.DataFrame) -> None:
    df = energy.dropna(subset=["dE_order_pyro_meV", "dE_compete_meV"]).copy()
    fig, ax = plt.subplots(figsize=(6.6, 5.4))
    pyro_clip, compete_clip = 160.0, 290.0
    for n_f, marker, label in ((3, "o", r"$n_F=3$，δ=0.20"), (2, "s", r"$n_F=2$，δ=0.30")):
        sub = df[df["n_F"] == n_f]
        ok = sub["pass_energy"].astype(bool)
        ax.scatter(
            sub.loc[ok, "dE_order_pyro_meV"].clip(-200, pyro_clip),
            sub.loc[ok, "dE_compete_meV"].clip(0, compete_clip),
            c=GREEN,
            marker=marker,
            s=42,
            alpha=0.9,
            edgecolors="white",
            linewidths=0.5,
            zorder=3,
            label=f"{label} · 过关" if n_f == 3 else None,
        )
        ax.scatter(
            sub.loc[~ok, "dE_order_pyro_meV"].clip(-200, pyro_clip),
            sub.loc[~ok, "dE_compete_meV"].clip(0, compete_clip),
            c=RED,
            marker=marker,
            s=36,
            alpha=0.55,
            edgecolors="white",
            linewidths=0.5,
            zorder=2,
            label=f"{label} · 未过" if n_f == 3 else None,
        )
    ax.scatter([], [], c=GREEN, marker="s", s=42, label=r"$n_F=2$ · 过关")
    ax.scatter([], [], c=RED, marker="s", s=36, alpha=0.55, label=r"$n_F=2$ · 未过")
    singles = df[df["exp_label"] == "single_phase"]
    ax.scatter(
        singles["dE_order_pyro_meV"],
        singles["dE_compete_meV"],
        facecolors="none",
        edgecolors=NAVY,
        s=120,
        linewidths=1.4,
        marker="o",
        zorder=4,
        label="XRD 单向（定盒）",
    )
    for _, r in singles.iterrows():
        ax.annotate(
            str(r["re_tag"]),
            (r["dE_order_pyro_meV"], r["dE_compete_meV"]),
            textcoords="offset points",
            xytext=(5, 4),
            fontsize=8,
            color=NAVY,
        )
    ax.axvline(BOX["pyro"], color=GOLD, ls="--", lw=1.1, label=f"烧绿石样上限 {BOX['pyro']:.1f}")
    ax.axhline(BOX["compete"], color=TEAL, ls="--", lw=1.1, label=f"竞相上限 {BOX['compete']:.1f}")
    ax.set_xlabel(r"烧绿石样 $\Delta E$ / meV·cation$^{-1}$")
    ax.set_ylabel(r"萤石−C 型竞相 $\Delta E$ / meV·cation$^{-1}$")
    ax.set_xlim(-200, pyro_clip)
    ax.set_ylim(0, compete_clip)
    ax.grid(True, linestyle=":", color=GRID)
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    ax.set_title(r"同成分 $\Delta E$：烧绿石样相对萤石−C 型", loc="left", color=NAVY)
    save(fig, "fig3_energy_box.png")


def fig_fail_modes(energy: pd.DataFrame) -> None:
    cats = ["烧绿石样", "δ 样", "竞相", "过关"]
    keys = ["pyro", "delta", "compete", "pass"]
    nf3, nf2 = [], []
    for k in keys:
        nf3.append(int(((energy["n_F"] == 3) & (energy["energy_fail"] == k)).sum()))
        nf2.append(int(((energy["n_F"] == 2) & (energy["energy_fail"] == k)).sum()))
    x = np.arange(len(cats))
    w = 0.36
    fig, ax = plt.subplots(figsize=(6.4, 3.5))
    b1 = ax.bar(x - w / 2, nf3, w, color=TEAL, label=r"$n_F=3$（δ=0.20）")
    b2 = ax.bar(x + w / 2, nf2, w, color=ACCENT, label=r"$n_F=2$（δ=0.30）")
    ax.set_xticks(x)
    ax.set_xticklabels(cats)
    ax.set_ylabel("配方条数")
    ax.yaxis.grid(True, linestyle=":", color=GRID)
    ax.set_axisbelow(True)
    ax.legend(frameon=False)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, h + 0.3, str(int(h)), ha="center", fontsize=9, color=NAVY)
    ax.set_ylim(0, 20)
    ax.set_title(r"能量过滤结果按判据与 $n_F$", loc="left", color=NAVY)
    save(fig, "fig4_fail_modes.png")


def fig_gamma_m(kappa: pd.DataFrame) -> None:
    p = kappa.copy()
    if "pass_energy" in p.columns:
        p = p[p["pass_energy"].astype(bool)]
    nf_colors = {0: MUTED, 1: GOLD, 2: ACCENT, 3: TEAL}
    top = p.sort_values("gamma_M", ascending=False).head(15)
    top = top.sort_values("gamma_M", ascending=True).copy()
    top["tag"] = top["metals"].str.replace("-", "", regex=False)
    colors = [nf_colors[int(v)] for v in top["n_F"]]
    fig, ax = plt.subplots(figsize=(7.2, 5.8))
    ax.barh(top["tag"], top["gamma_M"], color=colors, height=0.7, edgecolor="white")
    ax.set_xlabel(r"$\Gamma_M$")
    ax.xaxis.grid(True, linestyle=":", color=GRID)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    handles = [
        mpatches.Patch(facecolor=c, edgecolor="white", label=rf"$n_F={k}$")
        for k, c in nf_colors.items()
    ]
    ax.legend(handles=handles, frameon=False, fontsize=8, loc="lower right")
    ax.set_title(r"硬门 210 条合并 $\Gamma_M$ 前十五", loc="left", color=NAVY)
    save(fig, "fig5_gamma_M.png")


def fig_sd_vs_gamma(kappa: pd.DataFrame) -> None:
    p = kappa.copy()
    if "pass_energy" in p.columns:
        p = p[p["pass_energy"].astype(bool)]
    fig, ax = plt.subplots(figsize=(6.4, 5.2))
    nf_style = (
        (0, MUTED, "o", r"$n_F=0$"),
        (1, GOLD, "s", r"$n_F=1$"),
        (2, ACCENT, "D", r"$n_F=2$"),
        (3, TEAL, "o", r"$n_F=3$"),
    )
    for n_f, c, m, label in nf_style:
        sub = p[p["n_F"] == n_f]
        ax.scatter(
            sub["radius_SD_A"],
            sub["gamma_M"],
            c=c,
            marker=m,
            s=22,
            alpha=0.75,
            edgecolors="white",
            linewidths=0.3,
            label=rf"{label} · {len(sub)}",
            zorder=2,
        )
    singles = p[p["exp_label"] == "single_phase"]
    ax.scatter(
        singles["radius_SD_A"],
        singles["gamma_M"],
        facecolors="none",
        edgecolors=NAVY,
        s=90,
        linewidths=1.3,
        marker="o",
        zorder=4,
        label="XRD 单向",
    )
    for _, r in singles.iterrows():
        ax.annotate(str(r["re_tag"]), (r["radius_SD_A"], r["gamma_M"]), textcoords="offset points", xytext=(5, 3), fontsize=8, color=NAVY)
    ax.set_xlabel(r"阳离子半径 SD / Å")
    ax.set_ylabel(r"$\Gamma_M$")
    ax.grid(True, linestyle=":", color=GRID)
    ax.legend(frameon=False, fontsize=8)
    ax.set_title(r"硬门 210 条：半径 SD 与 $\Gamma_M$（按 $n_F$ 分色）", loc="left", color=NAVY)
    save(fig, "fig6_sd_vs_gamma.png")


def fig_order_unmix(df: pd.DataFrame) -> None:
    work = df.dropna(subset=["dE_order_meV", "dE_unmix_meV"]).copy()
    if KAPPA.is_file() and "metals" in work.columns:
        keep = set(pd.read_csv(KAPPA)["metals"].astype(str))
        work = work[work["metals"].astype(str).isin(keep)].copy()
    if work.empty:
        return
    fig, ax = plt.subplots(figsize=(6.6, 5.2))
    nf_style = ((3, "o", TEAL), (2, "s", ACCENT), (1, "D", GOLD))
    for n_f, marker, color in nf_style:
        sub = work[work["n_F"] == n_f]
        if sub.empty:
            continue
        ax.scatter(
            sub["dE_order_meV"],
            sub["dE_unmix_meV"],
            c=color,
            marker=marker,
            s=36,
            alpha=0.75,
            edgecolors="white",
            linewidths=0.4,
            zorder=2,
            label=rf"$n_F={n_f}$ · {len(sub)}",
        )
    if "exp_label" in work.columns:
        singles = work[work["exp_label"] == "single_phase"]
        secondary = work[work["exp_label"] == "multi_phase"]
        ax.scatter(
            singles["dE_order_meV"],
            singles["dE_unmix_meV"],
            facecolors="none",
            edgecolors=NAVY,
            s=110,
            linewidths=1.3,
            marker="o",
            zorder=4,
            label="单相",
        )
        ax.scatter(
            secondary["dE_order_meV"],
            secondary["dE_unmix_meV"],
            facecolors="none",
            edgecolors=NAVY,
            s=110,
            linewidths=1.3,
            marker="s",
            zorder=4,
            label="次相",
        )
        host = {"Zr", "Hf", "Ce"}
        for _, r in pd.concat([singles, secondary]).iterrows():
            tag = "".join(part for part in str(r["metals"]).split("-") if part not in host)
            ax.annotate(
                tag,
                (r["dE_order_meV"], r["dE_unmix_meV"]),
                textcoords="offset points",
                xytext=(5, 3),
                fontsize=8,
                color=NAVY,
            )
    ref = 153.0
    ax.axvline(ref, color=MUTED, ls="--", lw=1.0)
    ax.axhline(ref, color=MUTED, ls="--", lw=1.0)
    ax.set_xlabel(r"$\Delta E_{\mathrm{order}}$ / meV cation$^{-1}$")
    ax.set_ylabel(r"$\Delta E_{\mathrm{unmix}}$ / meV cation$^{-1}$")
    ax.grid(True, linestyle=":", color=GRID)
    ax.legend(frameon=False, fontsize=8)
    save(fig, "fig8_order_unmix.png")


def fig_loo() -> None:
    held = ["YYb", "YDy", "YEr", "YSm"]
    own = [True, False, True, False]
    dyer = [True, True, True, True]
    fig, ax = plt.subplots(figsize=(6.2, 3.2))
    x = np.arange(len(held))
    w = 0.35
    ax.bar(x - w / 2, [1 if v else 0 for v in own], w, color=[GREEN if v else RED for v in own], label="被拿出的单向自己")
    ax.bar(x + w / 2, [1 if v else 0 for v in dyer], w, color=TEAL, alpha=0.85, label="未测 DyEr")
    ax.set_xticks(x)
    ax.set_xticklabels([f"留出 {h}" for h in held])
    ax.set_ylabel("留一盒内是否过关")
    ax.set_yticks([0, 1])
    ax.set_yticklabels(["不过", "过"])
    ax.set_ylim(-0.05, 1.35)
    ax.legend(frameon=False, ncol=2, loc="upper right")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.set_title("能量阈值的留一检验", loc="left", color=NAVY)
    save(fig, "fig7_loo.png")


def main() -> None:
    style()
    fig_pipeline()
    fig_principle_flow()
    if not KAPPA.is_file():
        print(f"Skip remaining figures (missing {KAPPA})")
        print(f"Figures in {OUT}")
        return
    kappa = pd.read_csv(KAPPA)
    fig_funnel()
    fig_gamma_m(kappa)
    fig_sd_vs_gamma(kappa)
    if ORDER.is_file():
        ou = pd.read_csv(ORDER)
        if "dE_order_meV" in ou.columns:
            fig_order_unmix(ou)
    print(f"Figures in {OUT}")


if __name__ == "__main__":
    main()
