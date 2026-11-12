"""Scheme C passers on (δ_r %, δ_M %) — Fig.4 style scatter.

Same cluster labels as Fig.2; no ellipses. English axes.

    python scripts/cluster_delta_r_delta_m_figure.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import cluster_sd_gamma_figure as cfg  # noqa: E402

KAPPA = cfg.KAPPA
TABLE = cfg.TABLE
OUT = cfg.OUT
STEM = OUT / "fig4_delta_r_vs_delta_m"
STEM_C = OUT / "dicks" / "dicks_C_delta_r_vs_delta_m"
CSV_OUT = (
    ROOT
    / "outputs"
    / "he_ceramic_screen"
    / "dicks_c_synth"
    / "delta_r_delta_m_clusters_pass_C.csv"
)


def main() -> None:
    clus = pd.read_csv(TABLE)
    kappa = pd.read_csv(KAPPA)[
        ["metals", "gamma_r", "gamma_M", "delta_r_pct", "delta_M_pct", "radius_SD_A"]
    ]
    df = clus.drop(columns=[c for c in ("gamma_M", "radius_SD_A") if c in clus.columns], errors="ignore")
    df = df.merge(kappa, on="metals", how="left")
    if df[["delta_r_pct", "delta_M_pct"]].isna().any().any():
        raise SystemExit("missing delta_r_pct / delta_M_pct after merge")

    plt.rcParams.update(
        {
            "font.sans-serif": ["Microsoft YaHei", "SimHei", "DejaVu Sans"],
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
    order = (
        df.groupby("cluster")["gamma_M"].median().sort_values(ascending=False).index.tolist()
    )
    for cid in order:
        sub = df[df["cluster"] == cid]
        role = str(sub["role"].iloc[0])
        label = str(sub["commonality"].iloc[0])
        col = cfg.ROLE_COLOR.get(role, cfg.INK)
        ax.scatter(
            sub["delta_r_pct"],
            sub["delta_M_pct"],
            c=col,
            s=30,
            alpha=0.95,
            edgecolors="white",
            linewidths=0.35,
            zorder=3,
            label=label,
        )

    ax.set_xlim(0.0, 15.0)
    ax.set_ylim(0.0, 35.0)
    ax.set_xlabel(r"Size mismatch $\delta_r$ (%)")
    ax.set_ylabel(r"Mass mismatch $\delta_M$ (%)")
    ax.grid(True, linestyle=":", color=cfg.GRID)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="upper left", fontsize=9)
    fig.tight_layout()

    for stem in (STEM, STEM_C):
        stem.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(stem.with_suffix(".png"), facecolor="white")
        fig.savefig(stem.with_suffix(".pdf"), facecolor="white")
        print(f"Wrote {stem.with_suffix('.png')}")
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
        "delta_r_pct",
        "delta_M_pct",
        "gamma_r",
        "gamma_M",
        "radius_SD_A",
        "rho_C",
        "exp_label",
    ]
    out = df[[c for c in keep if c in df.columns]].sort_values(
        "delta_M_pct", ascending=False, kind="mergesort"
    )
    CSV_OUT.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(CSV_OUT, index=False)
    print(f"Wrote {CSV_OUT}  n={len(out)}")


if __name__ == "__main__":
    main()
