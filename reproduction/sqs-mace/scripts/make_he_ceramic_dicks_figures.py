"""Dicks 两方案图。有哪个 CSV 画哪个，缺文件就跳过。

    python scripts/make_he_ceramic_dicks_figures.py
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "paper" / "figures" / "dicks"
SIGMA = ROOT / "outputs" / "he_ceramic_screen" / "dicks_sigma" / "ranked_sigma_ei.csv"
SEARCH = ROOT / "outputs" / "he_ceramic_screen" / "dicks_search" / "ranked_dicks.csv"
SEARCH_LONG = ROOT / "outputs" / "he_ceramic_screen" / "dicks_search" / "ranked_dicks_long.csv"
SCREEN = ROOT / "outputs" / "he_ceramic_screen" / "dicks_fluorite_screen" / "ranked_pool.csv"
SCREEN_SUM = ROOT / "outputs" / "he_ceramic_screen" / "dicks_fluorite_screen" / "summary.json"
B2 = ROOT / "outputs" / "he_ceramic_screen" / "dicks_b_fluorite_ctype" / "ranked_b2.csv"
B2_LONG = ROOT / "outputs" / "he_ceramic_screen" / "dicks_b_fluorite_ctype" / "ranked_b2_long.csv"
C_SYNTH = ROOT / "outputs" / "he_ceramic_screen" / "dicks_c_synth" / "ranked_pool.csv"

NAVY = "#0F2C4C"
TEAL = "#1A6B6B"
ACCENT = "#C45C26"
GREEN = "#2E7D4F"
RED = "#A33B3B"
GOLD = "#B8860B"
MUTED = "#5A6470"
INK = "#1C1C1C"
GRID = "#D0D7DE"
N_F_COL = {1: "#5B8FA8", 2: "#C45C26", 3: "#2E7D4F"}
KIND_COL = {
    "fluorite": "#2E7D4F",
    "rutile": "#C45C26",
    "baddeleyite": "#5B8FA8",
    "alpha_pbo2": "#7A4E9E",
    "ctype": "#7A4E9E",
}
LABEL_M = {
    "single_phase": ("o", GREEN, "XRD single"),
    "multi_phase": ("s", RED, "XRD multi"),
    "untested": (".", MUTED, "untested"),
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


def _mark_exp(ax, df, xcol, ycol) -> None:
    for lab, (mk, col, name) in LABEL_M.items():
        hit = df[df["exp_label"] == lab]
        if hit.empty:
            continue
        if lab == "untested":
            continue
        ax.scatter(
            hit[xcol],
            hit[ycol],
            marker=mk,
            s=70,
            facecolors="none",
            edgecolors=col,
            linewidths=1.4,
            zorder=5,
            label=name,
        )


def fig_sigma() -> None:
    if not SIGMA.is_file():
        print(f"skip {SIGMA}")
        return
    df = pd.read_csv(SIGMA)
    df = df[df["radius_SD_A"].notna() & df["sigma_Ei_meV"].notna()].copy()
    if df.empty:
        return
    style()
    fig, axes = plt.subplots(1, 2, figsize=(10.6, 4.4), sharey=True)
    for ax, src, title in zip(
        axes,
        ("ao2_fluorite", "delta_fluorite"),
        ("满氧萤石 AO2", "补偿 δ 缺陷萤石"),
    ):
        sub = df[df["source"] == src]
        ax.axhline(sub["sigma_Ei_meV"].median() if not sub.empty else 0, color=GRID, lw=0.8)
        for n_f, col in N_F_COL.items():
            hit = sub[sub["n_F"] == n_f]
            ax.scatter(
                hit["radius_SD_A"],
                hit["sigma_Ei_meV"],
                s=18,
                c=col,
                alpha=0.75,
                edgecolors="none",
                label=f"n_F={n_f}",
            )
        _mark_exp(ax, sub, "radius_SD_A", "sigma_Ei_meV")
        ax.set_xlabel("radius_SD_A (Å)")
        ax.set_title(title, color=NAVY)
        ax.grid(True, color=GRID, linewidth=0.5)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
    axes[0].set_ylabel(r"$\sigma_{E_i}$ (meV)")
    axes[1].legend(frameon=False, fontsize=8, loc="upper left")
    fig.suptitle("方案 A  ·  已弛豫萤石 SQS 的局域原子能无序", color=NAVY, fontweight="bold")
    save(fig, "dicks_A_sigma_vs_sd.png")

    paired = (
        df[df["source"] == "ao2_fluorite"][["metals", "sigma_Ei_meV", "n_F", "exp_label"]]
        .merge(
            df[df["source"] == "delta_fluorite"][["metals", "sigma_Ei_meV"]],
            on="metals",
            suffixes=("_ao2", "_delta"),
        )
    )
    if paired.empty:
        return
    fig, ax = plt.subplots(figsize=(5.2, 5.0))
    lo = float(min(paired["sigma_Ei_meV_ao2"].min(), paired["sigma_Ei_meV_delta"].min()))
    hi = float(max(paired["sigma_Ei_meV_ao2"].max(), paired["sigma_Ei_meV_delta"].max()))
    ax.plot([lo, hi], [lo, hi], color=GRID, lw=1)
    for n_f, col in N_F_COL.items():
        hit = paired[paired["n_F"] == n_f]
        ax.scatter(
            hit["sigma_Ei_meV_ao2"],
            hit["sigma_Ei_meV_delta"],
            s=18,
            c=col,
            alpha=0.75,
            edgecolors="none",
            label=f"n_F={n_f}",
        )
    _mark_exp(ax, paired, "sigma_Ei_meV_ao2", "sigma_Ei_meV_delta")
    ax.set_xlabel(r"满氧 AO$_2$  $\sigma_{E_i}$ (meV)")
    ax.set_ylabel(r"补偿 δ  $\sigma_{E_i}$ (meV)")
    ax.set_title("同一配方：满氧 vs 缺陷萤石", color=NAVY)
    ax.legend(frameon=False, fontsize=8)
    ax.grid(True, color=GRID, linewidth=0.5)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    save(fig, "dicks_A_ao2_vs_delta.png")


def fig_search() -> None:
    if not SEARCH_LONG.is_file():
        print(f"skip {SEARCH_LONG}")
        return
    long = pd.read_csv(SEARCH_LONG)
    if "dH_meV_per_fu" not in long.columns:
        return
    style()
    fig, ax = plt.subplots(figsize=(6.2, 5.0))
    for kind, col in KIND_COL.items():
        hit = long[long["kind"] == kind]
        if hit.empty:
            continue
        ax.scatter(
            hit["dH_meV_per_fu"],
            hit["sigma_Ei_meV"],
            s=42,
            c=col,
            alpha=0.85,
            edgecolors="white",
            linewidths=0.4,
            label=kind,
            zorder=3,
        )
    anc = long[long["is_dicks_anchor"] == 1]
    if not anc.empty:
        ax.scatter(
            anc["dH_meV_per_fu"],
            anc["sigma_Ei_meV"],
            marker="*",
            s=160,
            c=GOLD,
            edgecolors=NAVY,
            linewidths=0.6,
            zorder=6,
            label="(Hf,Sn,Ti,Zr)O2",
        )
    xrd = long[long["exp_label"].isin(("single_phase", "multi_phase"))]
    if not xrd.empty:
        ax.scatter(
            xrd["dH_meV_per_fu"],
            xrd["sigma_Ei_meV"],
            marker="o",
            s=80,
            facecolors="none",
            edgecolors=NAVY,
            linewidths=1.2,
            zorder=5,
            label="XRD hold-out",
        )
    ax.set_xlabel(r"$\Delta H$ vs GS binary (meV/f.u.)")
    ax.set_ylabel(r"$\sigma_{E_i}$ (meV)")
    ax.set_title("方案 B  ·  Dicks 四格子（ρ 不靠 XRD 标定）", color=NAVY)
    ax.legend(frameon=False, fontsize=8)
    ax.grid(True, color=GRID, linewidth=0.5)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    save(fig, "dicks_B_sigma_vs_dH.png")

    if not SEARCH.is_file():
        return
    wide = pd.read_csv(SEARCH)
    if wide.empty or "best_kind" not in wide.columns:
        return
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    kinds = [k for k in KIND_COL if (wide["best_kind"] == k).any()]
    counts = [int((wide["best_kind"] == k).sum()) for k in kinds]
    ax.bar(kinds, counts, color=[KIND_COL[k] for k in kinds], width=0.62)
    ax.set_ylabel("配方数（min ρ 格子）")
    ax.set_title("方案 B 预测相：谁赢了萤石", color=NAVY)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    for x, n in zip(kinds, counts):
        ax.text(x, n + 0.08, str(n), ha="center", va="bottom", fontsize=9, color=INK)
    save(fig, "dicks_B_best_kind.png")

    if "fluorite_dH_minus_best_meV" in wide.columns:
        fig, ax = plt.subplots(figsize=(6.4, 4.4))
        work = wide.dropna(subset=["fluorite_dH_minus_best_meV"]).copy()
        colors = [N_F_COL.get(int(n), MUTED) for n in work["n_F"]]
        ax.scatter(np.arange(len(work)), work["fluorite_dH_minus_best_meV"], c=colors, s=36)
        ax.axhline(0.0, color=NAVY, lw=0.8)
        ax.set_xlabel("配方（ρ 升序）")
        ax.set_ylabel("E(萤石) − E(最优格子)  meV/f.u.")
        ax.set_title("萤石相对 Dicks 最优格子有多高", color=NAVY)
        ax.grid(True, color=GRID, linewidth=0.5, axis="y")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        save(fig, "dicks_B_fluorite_penalty.png")


def fig_fluorite_screen() -> None:
    if not SCREEN.is_file():
        print(f"skip {SCREEN}")
        return
    df = pd.read_csv(SCREEN)
    style()
    n_gate = int(len(df))
    n_e = int(df["has_energy"].sum()) if "has_energy" in df.columns else 0
    n_p = int(df["pass_screen"].sum()) if "pass_screen" in df.columns else 0
    fig, ax = plt.subplots(figsize=(6.2, 3.6))
    labs = ["pass_gate\n(池内含 Ce)", "有 ΔE 竞相", "ΔE ≤ kT"]
    vals = [n_gate, n_e, n_p]
    ax.bar(labs, vals, color=[TEAL, GOLD, GREEN], width=0.55)
    for x, v in zip(labs, vals):
        ax.text(x, v + max(vals) * 0.02, str(v), ha="center", va="bottom", color=INK)
    ax.set_ylabel("配方数")
    ax.set_title("缺陷萤石可合成性漏斗（11 元池）", color=NAVY)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    save(fig, "dicks_screen_funnel.png")

    need = [c for c in ("sigma_Ei_meV", "dE_threat_meV", "pass_screen", "n_F") if c in df.columns]
    sub = df.dropna(subset=[c for c in ("sigma_Ei_meV", "dE_threat_meV") if c in df.columns])
    if not sub.empty:
        fig, ax = plt.subplots(figsize=(6.2, 5.0))
        kT = float(df["kT_meV"].dropna().iloc[0]) if "kT_meV" in df.columns and df["kT_meV"].notna().any() else 110.0
        ax.axhline(0, color=GRID, lw=0.8)
        ax.axvline(kT, color=ACCENT, ls="--", lw=0.9, label=f"kT={kT:.0f} meV")
        fail = sub[~sub["pass_screen"].astype(bool)]
        ok = sub[sub["pass_screen"].astype(bool)]
        ax.scatter(fail["dE_threat_meV"], fail["sigma_Ei_meV"], s=18, c=MUTED, alpha=0.65, label="未过能量门")
        for n_f, col in N_F_COL.items():
            hit = ok[ok["n_F"] == n_f]
            ax.scatter(
                hit["dE_threat_meV"],
                hit["sigma_Ei_meV"],
                s=28,
                c=col,
                alpha=0.9,
                edgecolors="white",
                linewidths=0.3,
                label=f"过关 n_F={n_f}",
            )
        _mark_exp(ax, sub, "dE_threat_meV", "sigma_Ei_meV")
        ax.set_xlabel(r"$\Delta E_{\mathrm{threat}}=\max(\Delta E_{\mathrm{order}},\Delta E_{\mathrm{unmix}},0)$  (meV)")
        ax.set_ylabel(r"补偿 δ 萤石  $\sigma_{E_i}$ (meV)")
        ax.set_title("过关：焓威胁 ≤ kT，再看局域无序", color=NAVY)
        ax.legend(frameon=False, fontsize=8)
        ax.grid(True, color=GRID, linewidth=0.5)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        save(fig, "dicks_screen_sigma_vs_threat.png")

    both = df.dropna(subset=["rank_rho_F", "rho_F", "radius_SD_A"]).copy()
    if not both.empty:
        both = both.sort_values("radius_SD_A", kind="mergesort")
        both["rank_SD_rho_set"] = range(1, len(both) + 1)
        fig, ax = plt.subplots(figsize=(5.4, 5.0))
        for n_f, col in N_F_COL.items():
            hit = both[both["n_F"] == n_f]
            ax.scatter(hit["rank_SD_rho_set"], hit["rank_rho_F"], s=28, c=col, label=f"n_F={n_f}")
        _mark_exp(ax, both, "rank_SD_rho_set", "rank_rho_F")
        m = max(int(both["rank_SD_rho_set"].max()), int(both["rank_rho_F"].max()))
        ax.plot([1, m], [1, m], color=GRID, lw=1)
        ax.set_xlabel("过关无 Yb 子集 radius_SD_A 名次")
        ax.set_ylabel("同一子集 ρ_F 名次")
        ax.set_title("两种过关排序是否同序", color=NAVY)
        ax.legend(frameon=False, fontsize=8)
        ax.grid(True, color=GRID, linewidth=0.5)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        save(fig, "dicks_screen_rank_compare.png")


def fig_b2() -> None:
    if not B2.is_file():
        print(f"skip {B2}")
        return
    wide = pd.read_csv(B2)
    paired = wide[wide["paired"].astype(bool)].copy() if "paired" in wide.columns else wide
    if paired.empty:
        return
    style()
    fig, ax = plt.subplots(figsize=(6.2, 5.0))
    ax.axvline(0.0, color=GRID, lw=0.9)
    for n_f, col in N_F_COL.items():
        hit = paired[paired["n_F"] == n_f]
        if hit.empty:
            continue
        ax.scatter(
            hit["deltaE_F_minus_C_meV_per_cation"],
            hit["sigma_fluorite_meV"],
            s=28,
            c=col,
            label=f"n_F={n_f}",
            zorder=3,
        )
    _mark_exp(ax, paired, "deltaE_F_minus_C_meV_per_cation", "sigma_fluorite_meV")
    ax.set_xlabel(r"$E$(萤石)$-E$(C 型)  meV/cation")
    ax.set_ylabel(r"补偿 δ 萤石  $\sigma_{E_i}$ (meV)")
    ax.set_title("改方案 B：同一补偿 δ，萤石 vs 同组成 C 型", color=NAVY)
    ax.legend(frameon=False, fontsize=8)
    ax.grid(True, color=GRID, linewidth=0.5)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    save(fig, "dicks_B2_sigma_vs_dE.png")

    fig, ax = plt.subplots(figsize=(5.4, 5.0))
    for n_f, col in N_F_COL.items():
        hit = paired[paired["n_F"] == n_f]
        if hit.empty:
            continue
        ax.scatter(hit["rho_fluorite"], hit["rho_ctype"], s=28, c=col, label=f"n_F={n_f}")
    _mark_exp(ax, paired, "rho_fluorite", "rho_ctype")
    m = float(
        max(
            paired["rho_fluorite"].dropna().max() if paired["rho_fluorite"].notna().any() else 1.0,
            paired["rho_ctype"].dropna().max() if paired["rho_ctype"].notna().any() else 1.0,
        )
    )
    ax.plot([0, m], [0, m], color=GRID, lw=1)
    ax.set_xlabel(r"$\rho$ 萤石")
    ax.set_ylabel(r"$\rho$ C 型")
    ax.set_title("对角线以下：ρ 更像缺陷萤石", color=NAVY)
    ax.legend(frameon=False, fontsize=8)
    ax.grid(True, color=GRID, linewidth=0.5)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    save(fig, "dicks_B2_rho_compare.png")

    fig, ax = plt.subplots(figsize=(5.6, 3.8))
    labs = ["能量赢家\n萤石", "能量赢家\nC 型", "ρ 赢家\n萤石", "ρ 赢家\nC 型"]
    vals = [
        int((paired["winner_energy"] == "fluorite").sum()),
        int((paired["winner_energy"] == "ctype").sum()),
        int((paired["winner_rho"] == "fluorite").sum()),
        int((paired["winner_rho"] == "ctype").sum()),
    ]
    ax.bar(labs, vals, color=[GREEN, "#7A4E9E", TEAL, GOLD], width=0.62)
    for x, v in zip(labs, vals):
        ax.text(x, v + max(vals + [1]) * 0.02, str(v), ha="center", va="bottom", color=INK)
    ax.set_ylabel("已配对配方数")
    ax.set_title("改方案 B：谁赢（不当门）", color=NAVY)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    save(fig, "dicks_B2_winner.png")


def fig_c_synth() -> None:
    if not C_SYNTH.is_file():
        print(f"skip {C_SYNTH}")
        return
    df = pd.read_csv(C_SYNTH)
    style()
    fig, ax = plt.subplots(figsize=(6.0, 3.4))
    n_gate = int(len(df))
    n_rho = int(df["rank_rho_eligible"].sum()) if "rank_rho_eligible" in df.columns else 0
    n_pass = (
        int(df["pass_C"].sum())
        if "pass_C" in df.columns
        else int((df["rho_C"] < 1.0).sum())
        if "rho_C" in df.columns
        else 0
    )
    labs = ["pass_gate\n(池内含 Ce)", "有 σ 与 ΔH", "pass_C"]
    vals = [n_gate, n_rho, n_pass]
    ax.bar(labs, vals, color=[TEAL, GOLD, GREEN], width=0.55)
    for x, v in zip(labs, vals):
        ax.text(x, v + max(vals) * 0.02, str(v), ha="center", va="bottom", color=INK)
    ax.set_ylabel("配方数")
    ax.set_title("方案 C 筛选：椭圆内过关", color=NAVY)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    save(fig, "dicks_C_funnel.png")

    sub = df.dropna(subset=["sigma_Ei_meV", "dH_gs_meV_per_cation"])
    if not sub.empty:
        fig, ax = plt.subplots(figsize=(6.2, 5.0))
        ax.axvline(0.0, color=GRID, lw=0.8)
        w_s = (
            float(df["w_sigma_meV"].dropna().iloc[0])
            if "w_sigma_meV" in df.columns and df["w_sigma_meV"].notna().any()
            else float(sub["sigma_Ei_meV"].median())
        )
        w_h = (
            float(df["w_H_meV"].dropna().iloc[0])
            if "w_H_meV" in df.columns and df["w_H_meV"].notna().any()
            else (
                float(df["kT_meV"].dropna().iloc[0])
                if "kT_meV" in df.columns and df["kT_meV"].notna().any()
                else 110.0
            )
        )
        theta = np.linspace(0.0, np.pi, 240)
        ax.plot(
            w_h * np.sqrt(2.0) * np.cos(theta),
            w_s * np.sqrt(2.0) * np.sin(theta),
            color=GOLD,
            lw=1.1,
            label=rf"$\rho=1$  ($w_\sigma$={w_s:.1f} meV, $2kT$={w_h:.0f} meV)",
        )
        if "pass_C" in sub.columns:
            plot_pass = sub["pass_C"].astype(bool)
            if "force_pass_C" in sub.columns:
                plot_pass = plot_pass & ~sub["force_pass_C"].astype(bool)
            fail = sub[~plot_pass]
            ax.scatter(
                fail["dH_gs_meV_per_cation"],
                fail["sigma_Ei_meV"],
                s=16,
                c=MUTED,
                alpha=0.35,
                edgecolors="none",
                label=r"outside ellipse  $\rho>1$",
                zorder=2,
            )
            inside = sub[plot_pass]
        else:
            inside = sub
        for n_f, col in N_F_COL.items():
            hit = inside[inside["n_F"] == n_f]
            ax.scatter(
                hit["dH_gs_meV_per_cation"],
                hit["sigma_Ei_meV"],
                s=28,
                c=col,
                alpha=0.9,
                edgecolors="white",
                linewidths=0.3,
                label="_nolegend_",
                zorder=3,
            )
        # Literature synthesizability anchor (ZrHfCeYGd): star on Fig. 1
        anchor_id = "Zr-Hf-Ce-Y-Gd"
        if "metals" in sub.columns:
            anc = sub[sub["metals"] == anchor_id]
            if not anc.empty:
                ax.scatter(
                    anc["dH_gs_meV_per_cation"],
                    anc["sigma_Ei_meV"],
                    s=160,
                    marker="*",
                    c=GOLD,
                    edgecolors=NAVY,
                    linewidths=0.6,
                    zorder=5,
                    label=r"anchor ZrHfCeYGd ($\rho=1$)",
                )
        ax.set_xlabel(r"Compensating-$\delta$ fluorite  $\Delta H_{\mathrm{HEO}}$  (meV/cation)")
        ax.set_ylabel(r"Compensating-$\delta$ fluorite  $\sigma_{E_i}$ (meV)")
        ax.set_xlim(left=-100)
        ax.set_title("")
        ax.legend(frameon=False, fontsize=8)
        ax.grid(True, color=GRID, linewidth=0.5)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        save(fig, "dicks_C_sigma_vs_dH.png")

    both = df.dropna(subset=["rank_SD", "rank_rho_C", "rho_C"]).copy()
    both = both[both["rank_rho_eligible"].astype(bool)] if "rank_rho_eligible" in both.columns else both
    if not both.empty:
        both = both.sort_values("radius_SD_A", kind="mergesort")
        both["rank_SD_rho_set"] = range(1, len(both) + 1)
        fig, ax = plt.subplots(figsize=(5.4, 5.0))
        for n_f, col in N_F_COL.items():
            hit = both[both["n_F"] == n_f]
            ax.scatter(hit["rank_SD_rho_set"], hit["rank_rho_C"], s=28, c=col, label=f"n_F={n_f}")
        m = max(int(both["rank_SD_rho_set"].max()), int(both["rank_rho_C"].max()))
        ax.plot([1, m], [1, m], color=GRID, lw=1)
        ax.set_xlabel("有 σ+ΔH 子集 radius_SD_A 名次")
        ax.set_ylabel("同一子集 ρ_C 名次")
        n_in = int((both["rho_C"] < 1.0).sum()) if "rho_C" in both.columns else 0
        if n_in:
            ax.axhline(n_in, color=GOLD, lw=0.9, ls="--", label=rf"椭圆内截止（{n_in}）")
        ax.set_title(r"方案 C：尺寸 vs $\rho_C$ 是否同序", color=NAVY)
        ax.legend(frameon=False, fontsize=8)
        ax.grid(True, color=GRID, linewidth=0.5)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        save(fig, "dicks_C_rank_compare.png")


def main() -> None:
    fig_sigma()
    fig_search()
    fig_fluorite_screen()
    fig_b2()
    fig_c_synth()


if __name__ == "__main__":
    main()
