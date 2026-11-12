"""铪酸盐管线分析图。``docs/paper/figures/hafnate/``。

    python scripts/make_a2b2o7_hafnate_figures.py
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "paper" / "figures" / "hafnate"
DESC = ROOT / "outputs" / "a2b2o7_hafnate" / "ranked_descriptors.csv"
LADDER = ROOT / "outputs" / "a2b2o7_hafnate" / "ranked_pyro_vs_fluorite.csv"
DUAL = ROOT / "outputs" / "a2b2o7_hafnate" / "ranked_dual_phase.csv"
NEAR_CSV = ROOT / "outputs" / "a2b2o7_hafnate" / "near_r146.csv"
NEAR_CUT = 0.010

NAVY = "#0F2C4C"
TEAL = "#1A6B6B"
ACCENT = "#C45C26"
GREEN = "#2E7D4F"
GOLD = "#B8860B"
MUTED = "#5A6470"
INK = "#1C1C1C"
GRID = "#D0D7DE"
FAN_FILL = "#C45C26"
FAN_R_LO, FAN_R_HI, FAN_DR = 1.40, 1.50, 5.0
SUB_R = 1.46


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


def fig_flow() -> None:
    fig, ax = plt.subplots(figsize=(10.6, 2.55))
    ax.set_xlim(0, 12.4)
    ax.set_ylim(0, 2.55)
    ax.axis("off")
    stages = [
        (0.15, "① 组成空间", "A 位 10 元等摩尔五元\nC(10,5)=252，B=Hf\nO/M=1.75", TEAL),
        (3.2, "② 描述符", "r = r_A(CN8)/r_Hf(CN6)\nδ_r、Γ_M 只在 A 位\nFan 盒只标签不定切", NAVY),
        (6.25, "③ 同计量 ΔE", "Fd-3m 焦绿石 vs 萤石 SQS\nΔE=E_F−E_P\nδ_r 梯子 20 条 + 片子", ACCENT),
        (9.3, "④ 辞开焓", "大端焦绿石 + 小端萤石\nΔE_PF 相对单相 min(E_F,E_P)\n9 条 × 两种劈法", GREEN),
    ]
    for x, title, body, col in stages:
        ax.add_patch(
            mpatches.FancyBboxPatch(
                (x, 0.28),
                2.85,
                2.05,
                boxstyle="round,pad=0.04,rounding_size=0.08",
                facecolor="white",
                edgecolor=col,
                linewidth=1.6,
            )
        )
        ax.text(x + 1.425, 2.05, title, ha="center", va="center", fontsize=12, fontweight="bold", color=col)
        ax.text(x + 1.425, 1.05, body, ha="center", va="center", fontsize=9, color=INK, linespacing=1.35)
    for x in (3.0, 6.05, 9.1):
        ax.annotate(
            "",
            xy=(x + 0.12, 1.3),
            xytext=(x - 0.08, 1.3),
            arrowprops=dict(arrowstyle="-|>", color=MUTED, lw=1.5, mutation_scale=11),
        )
    save(fig, "fig_hafnate_flow.png")


def write_near_r146(d: pd.DataFrame) -> pd.DataFrame:
    out = d.copy()
    out["r_minus_146"] = out["r_A_over_r_Hf"] - SUB_R
    out["abs_d_r"] = out["r_minus_146"].abs()
    near = (
        out.loc[out["abs_d_r"] <= NEAR_CUT]
        .sort_values(["abs_d_r", "name"], kind="mergesort")
        .reset_index(drop=True)
    )
    near.insert(0, "rank_dist", range(1, len(near) + 1))
    cols = [
        "rank_dist",
        "name",
        "A",
        "r_A_over_r_Hf",
        "r_minus_146",
        "abs_d_r",
        "delta_r_pct",
        "has_La",
        "in_fan_box",
        "holdout",
    ]
    NEAR_CSV.parent.mkdir(parents=True, exist_ok=True)
    near[cols].to_csv(NEAR_CSV, index=False)
    print(f"Wrote {NEAR_CSV} ({len(near)} rows, |r-1.46|<={NEAR_CUT})")
    return near[cols]


def _label_all(ax, df: pd.DataFrame, ladder_names: set[str], fontsize: float = 5.4) -> None:
    from matplotlib.transforms import blended_transform_factory

    trans = blended_transform_factory(ax.transAxes, ax.transData)
    ylim = ax.get_ylim()
    pad = 0.012 * (ylim[1] - ylim[0])
    xmid = float(np.median(df["r_A_over_r_Hf"]))
    sides = (
        (df["r_A_over_r_Hf"] <= xmid, -0.07, "right"),
        (df["r_A_over_r_Hf"] > xmid, 1.07, "left"),
    )
    for mask, xfrac, ha in sides:
        sub = df.loc[mask].sort_values(["delta_r_pct", "name"])
        n = len(sub)
        if n == 0:
            continue
        ylabs = np.linspace(ylim[0] + pad, ylim[1] - pad, n)
        for (_, row), yl in zip(sub.iterrows(), ylabs):
            name = str(row["name"])
            if int(row.get("holdout", 0)) == 1:
                color, weight = ACCENT, "bold"
            elif name in ladder_names:
                color, weight = TEAL, "bold"
            else:
                color, weight = INK, "normal"
            ax.annotate(
                name,
                xy=(row["r_A_over_r_Hf"], row["delta_r_pct"]),
                xycoords="data",
                xytext=(xfrac, yl),
                textcoords=trans,
                ha=ha,
                va="center",
                fontsize=fontsize,
                color=color,
                fontweight=weight,
                annotation_clip=False,
                arrowprops=dict(
                    arrowstyle="-",
                    color="#C5CCD2",
                    lw=0.35,
                    shrinkA=0,
                    shrinkB=2,
                ),
            )


def _descriptor_panel(
    d: pd.DataFrame,
    ladder_names: set[str],
    title: str,
    fname: str,
    show_fan: bool,
    xlim: tuple[float, float],
    ylim: tuple[float, float],
) -> None:
    fig = plt.figure(figsize=(11.2, 16.2))
    ax = fig.add_axes([0.245, 0.045, 0.51, 0.93])
    if show_fan:
        x0 = max(FAN_R_LO, xlim[0])
        x1 = min(FAN_R_HI, xlim[1])
        y0 = max(FAN_DR, ylim[0])
        ax.add_patch(
            mpatches.Rectangle(
                (x0, y0),
                max(0.0, x1 - x0),
                ylim[1] - y0,
                linewidth=1.1,
                edgecolor=ACCENT,
                facecolor=(196 / 255, 92 / 255, 38 / 255, 0.08),
                linestyle="--",
                zorder=1,
            )
        )
    ax.axvline(SUB_R, color=GOLD, ls=":", lw=1.3, zorder=2, label="Subramanian r=1.46")
    rest = d[d["holdout"] == 0]
    ax.scatter(
        rest["r_A_over_r_Hf"],
        rest["delta_r_pct"],
        s=22,
        c="#9AA7B0",
        edgecolors="none",
        zorder=3,
        label="描述符点",
    )
    in_lad = d[d["name"].isin(ladder_names)]
    ax.scatter(
        in_lad["r_A_over_r_Hf"],
        in_lad["delta_r_pct"],
        s=48,
        facecolors="none",
        edgecolors=TEAL,
        linewidths=1.15,
        zorder=4,
        label="已算能量",
    )
    hold = d[d["holdout"] == 1]
    if not hold.empty:
        ax.scatter(
            hold["r_A_over_r_Hf"],
            hold["delta_r_pct"],
            s=90,
            marker="*",
            c=ACCENT,
            edgecolors=NAVY,
            linewidths=0.35,
            zorder=5,
            label="片子 hold-out",
        )
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.set_xlabel("r = r_A(CN8) / r_Hf(CN6)")
    ax.set_ylabel("A 位尺寸无序 δ_r (%)")
    ax.set_title(title, loc="left", color=NAVY, fontsize=12, pad=6)
    ax.tick_params(axis="y", direction="in", pad=3)
    ax.grid(True, color=GRID, lw=0.55)
    ax.legend(frameon=False, loc="upper left" if not show_fan else "lower left", fontsize=8)
    _label_all(ax, d, ladder_names)
    path = OUT / fname
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, facecolor="white", dpi=300)
    plt.close(fig)
    print(f"Wrote {path}")


def fig_descriptor() -> None:
    d = pd.read_csv(DESC)
    lad = pd.read_csv(LADDER)
    ladder_names = set(lad["fiber"].astype(str))
    write_near_r146(d)
    nola = d[d["has_La"] == 0].copy()
    hasla = d[d["has_La"] == 1].copy()
    _descriptor_panel(
        nola,
        ladder_names,
        "(a) 不含 La（126 条，全部标注）",
        "fig_hafnate_descriptor_nola.png",
        show_fan=False,
        xlim=(1.398, 1.466),
        ylim=(1.05, 4.15),
    )
    _descriptor_panel(
        hasla,
        ladder_names,
        "(b) 含 La（126 条，全部标注）",
        "fig_hafnate_descriptor_la.png",
        show_fan=True,
        xlim=(1.438, 1.508),
        ylim=(4.55, 7.05),
    )
    fig, ax = plt.subplots(figsize=(7.2, 5.2))
    ax.add_patch(
        mpatches.Rectangle(
            (FAN_R_LO, FAN_DR),
            FAN_R_HI - FAN_R_LO,
            7.15 - FAN_DR,
            linewidth=1.2,
            edgecolor=ACCENT,
            facecolor=(196 / 255, 92 / 255, 38 / 255, 0.10),
            linestyle="--",
            zorder=1,
        )
    )
    ax.axvline(SUB_R, color=GOLD, ls=":", lw=1.2, label="Subramanian r=1.46")
    rest = d[d["holdout"] == 0]
    ax.scatter(
        rest["r_A_over_r_Hf"],
        rest["delta_r_pct"],
        s=18,
        c="#C5D0D6",
        edgecolors="none",
        zorder=2,
        label="252 描述符",
    )
    ladder_names = set(lad["fiber"].astype(str))
    in_lad = d[d["name"].isin(ladder_names)]
    ax.scatter(
        in_lad["r_A_over_r_Hf"],
        in_lad["delta_r_pct"],
        s=42,
        facecolors="none",
        edgecolors=TEAL,
        linewidths=1.2,
        zorder=3,
        label="能量梯子 / 补算",
    )
    hold = d[d["holdout"] == 1]
    ax.scatter(
        hold["r_A_over_r_Hf"],
        hold["delta_r_pct"],
        s=90,
        marker="*",
        c=ACCENT,
        edgecolors=NAVY,
        linewidths=0.4,
        zorder=4,
        label="片子 hold-out",
    )
    offsets = {"YHoErYbLu": (10, -12), "LaSmGdYLu": (8, 6)}
    for _, row in hold.iterrows():
        dx, dy = offsets.get(str(row["name"]), (6, 5))
        ax.annotate(
            row["name"],
            (row["r_A_over_r_Hf"], row["delta_r_pct"]),
            textcoords="offset points",
            xytext=(dx, dy),
            fontsize=8,
            color=NAVY,
        )
    ax.text(1.45, 5.18, "Fan 盒（δ_r>5%）", ha="center", va="bottom", fontsize=8, color=ACCENT)
    ax.set_xlabel("r = r_A(CN8) / r_Hf(CN6)")
    ax.set_ylabel("A 位尺寸无序 δ_r (%)")
    ax.set_xlim(1.395, 1.512)
    ax.set_ylim(0.8, 7.15)
    ax.grid(True, color=GRID, lw=0.6)
    ax.legend(frameon=False, loc="upper left", fontsize=8)
    save(fig, "fig_hafnate_descriptor.png")


def fig_ladder() -> None:
    df = pd.read_csv(LADDER)
    fig, ax = plt.subplots(figsize=(7.2, 5.0))
    fan = df["in_fan_box"].astype(int) == 1
    ax.axhline(0, color=MUTED, lw=0.9)
    ax.scatter(
        df.loc[~fan, "delta_r_pct"],
        df.loc[~fan, "dE_F_minus_P_meV"],
        s=54,
        c=TEAL,
        zorder=3,
        label="盒外",
    )
    ax.scatter(
        df.loc[fan, "delta_r_pct"],
        df.loc[fan, "dE_F_minus_P_meV"],
        s=54,
        c=ACCENT,
        zorder=3,
        label="Fan 盒",
    )
    hold = df[df["holdout"].fillna(0).astype(int) == 1]
    for _, row in hold.iterrows():
        ax.annotate(
            row["fiber"],
            (row["delta_r_pct"], row["dE_F_minus_P_meV"]),
            textcoords="offset points",
            xytext=(5, -10 if row["dE_F_minus_P_meV"] < 0 else 6),
            fontsize=8,
            color=NAVY,
        )
    extra = df[df["fiber"] == "DyHoErTmLu"]
    for _, row in extra.iterrows():
        ax.scatter(row["delta_r_pct"], row["dE_F_minus_P_meV"], s=70, marker="D", c=GOLD, zorder=4, label="文献萤石补算")
        ax.annotate(
            "DyHoErTmLu",
            (row["delta_r_pct"], row["dE_F_minus_P_meV"]),
            textcoords="offset points",
            xytext=(6, 6),
            fontsize=8,
            color=NAVY,
        )
    ax.set_xlabel("A 位尺寸无序 δ_r (%)")
    ax.set_ylabel("ΔE = E_F − E_P (meV / 阳离子)")
    ax.grid(True, color=GRID, lw=0.6)
    ax.legend(frameon=False, loc="lower left", fontsize=8)
    save(fig, "fig_hafnate_ladder.png")


def fig_dual() -> None:
    df = pd.read_csv(DUAL)
    order = (
        df.groupby("parent", as_index=False)["dE_PF_meV"]
        .max()
        .sort_values("dE_PF_meV", ascending=True)
    )
    names = list(order["parent"])
    y = np.arange(len(names))
    a = df[df["split"] == "2+3"].set_index("parent").loc[names, "dE_PF_meV"].to_numpy()
    b = df[df["split"] == "3+2"].set_index("parent").loc[names, "dE_PF_meV"].to_numpy()
    fig, ax = plt.subplots(figsize=(7.4, 5.3))
    h = 0.36
    ax.axvline(0, color=MUTED, lw=0.9)
    ax.barh(y - h / 2, a, height=h, color=TEAL, label="2 大 + 3 小")
    ax.barh(y + h / 2, b, height=h, color=ACCENT, label="3 大 + 2 小")
    ax.set_yticks(y)
    ax.set_yticklabels(names)
    ax.set_xlabel("ΔE_PF (meV / 阳离子)")
    ax.grid(True, axis="x", color=GRID, lw=0.6)
    ax.legend(frameon=False, loc="upper left", fontsize=9)
    save(fig, "fig_hafnate_dual.png")


def fig_best_dual() -> None:
    df = pd.read_csv(DUAL)
    best = (
        df.sort_values("dE_PF_meV", ascending=False)
        .drop_duplicates("parent")
        .sort_values("dE_PF_meV", ascending=True)
    )
    fig, ax = plt.subplots(figsize=(7.2, 4.8))
    colors = [GREEN if v > 0 else TEAL for v in best["dE_PF_meV"]]
    ax.axvline(0, color=MUTED, lw=0.9)
    ax.barh(best["parent"], best["dE_PF_meV"], color=colors)
    ax.set_xlabel("最佳 ΔE_PF (meV / 阳离子)")
    ax.grid(True, axis="x", color=GRID, lw=0.6)
    save(fig, "fig_hafnate_dual_best.png")


def main() -> None:
    style()
    fig_flow()
    fig_descriptor()
    fig_ladder()
    fig_dual()
    fig_best_dual()


if __name__ == "__main__":
    main()
