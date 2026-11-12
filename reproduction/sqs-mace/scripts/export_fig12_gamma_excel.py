"""Export Fig.1 / Fig.2 plot data and the full Γ_M ranking to Excel.

    python scripts/export_fig12_gamma_excel.py

Outputs:
  docs/paper/tables/图1_图2_数据.xlsx
  docs/paper/tables/质量无序度排序表.xlsx
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "outputs" / "he_ceramic_screen" / "dicks_c_synth"
OUT_DIR = ROOT / "docs" / "paper" / "tables"
ANCHOR = "Zr-Hf-Ce-Y-Gd"


def _style_sheet(writer: pd.ExcelWriter, sheet: str, df: pd.DataFrame) -> None:
    ws = writer.sheets[sheet]
    ws.freeze_panes = "A2"
    for i, col in enumerate(df.columns, start=1):
        series = df.iloc[:, i - 1].astype(str)
        width = min(max(len(str(col)), int(series.map(len).max() if len(series) else 0)) + 2, 28)
        ws.column_dimensions[ws.cell(1, i).column_letter].width = width


def fig1_table() -> pd.DataFrame:
    """All points drawn on Fig.1 (ρ_C plane; 205 rows with σ and ΔH)."""
    df = pd.read_csv(SRC / "ranked_rho_C.csv")
    out = pd.DataFrame(
        {
            "ρ_C排名": df["rank_rho_C"],
            "组成": df["metals"],
            "化学式": df["formula"],
            "n_F": df["n_F"],
            "ΔH_HEO (meV/cation)": df["dH_gs_meV_per_cation"],
            "σ_Ei (meV)": df["sigma_Ei_meV"],
            "ρ_C": df["rho_C"],
            "过关_ρC≤1": df["pass_C"].map({True: "是", False: "否"}),
            "尺寸无序_SD (Å)": df["radius_SD_A"],
            "实验标签": df["exp_label"],
            "文献锚点_YGd": df["metals"].eq(ANCHOR).map({True: "是", False: ""}),
            "w_H (meV)": df["w_H_meV"],
            "w_σ (meV)": df["w_sigma_meV"],
        }
    )
    return out.sort_values("ρ_C排名", kind="mergesort").reset_index(drop=True)


def fig2_table() -> pd.DataFrame:
    """Pass_C points on Fig.2 (SD–Γ_M clusters; 129 rows)."""
    df = pd.read_csv(SRC / "sd_gamma_clusters_pass_C.csv")
    out = pd.DataFrame(
        {
            "组成": df["metals"],
            "RE标签": df["re_tag"],
            "n_F": df["n_F"],
            "宿主": df["host"],
            "簇名称": df["commonality"],
            "簇角色": df["role"],
            "簇备注": df["commonality_note"],
            "尺寸无序_SD (Å)": df["radius_SD_A"],
            "质量无序_Γ_M": df["gamma_M"],
            "ρ_C": df["rho_C"],
            "Γ_M排名": df["rank_kappa"],
            "实验标签": df["exp_label"],
            "含Y": df["has_Y"].map({True: "是", False: "否"}),
            "含La": df["has_La"].map({True: "是", False: "否"}),
        }
    )
    return out.sort_values(
        ["簇名称", "质量无序_Γ_M"], ascending=[True, False], kind="mergesort"
    ).reset_index(drop=True)


def gamma_rank_table() -> pd.DataFrame:
    """Full pass_C ranking by mass disorder Γ_M (129 rows)."""
    kappa = pd.read_csv(SRC / "ranked_kappa_pass_C.csv")
    clus = pd.read_csv(SRC / "sd_gamma_clusters_pass_C.csv")[
        ["metals", "commonality", "role", "host", "commonality_note"]
    ]
    df = kappa.merge(clus, on="metals", how="left")
    out = pd.DataFrame(
        {
            "质量无序排名": df["rank_kappa"],
            "组成": df["metals"],
            "化学式": df["formula"],
            "RE标签": df["re_tag"],
            "n_F": df["n_F"],
            "质量无序_Γ_M": df["gamma_M"],
            "质量相对涨落_δM (%)": df["delta_M_pct"],
            "尺寸无序_SD (Å)": df["radius_SD_A"],
            "尺寸相对涨落_δr (%)": df["delta_r_pct"],
            "ρ_C": df["rho_C"],
            "ρ_C排名": df["rank_rho_C"],
            "簇名称": df["commonality"],
            "簇角色": df["role"],
            "宿主": df["host"],
            "实验标签": df["exp_label"],
            "平均阳离子质量 (u)": df["mean_mass_u"],
            "文献锚点_YGd": df["metals"].eq(ANCHOR).map({True: "是", False: ""}),
        }
    )
    return out.sort_values("质量无序排名", kind="mergesort").reset_index(drop=True)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fig1 = fig1_table()
    fig2 = fig2_table()
    rank = gamma_rank_table()

    fig12_path = OUT_DIR / "图1_图2_数据.xlsx"
    with pd.ExcelWriter(fig12_path, engine="openpyxl") as writer:
        fig1.to_excel(writer, sheet_name="图1_可合成性平面", index=False)
        fig2.to_excel(writer, sheet_name="图2_尺寸质量无序", index=False)
        _style_sheet(writer, "图1_可合成性平面", fig1)
        _style_sheet(writer, "图2_尺寸质量无序", fig2)
        meta = pd.DataFrame(
            {
                "说明": [
                    "图1：过 Ce 门后有完整 ΔH 与 σ_Ei 的 205 条，对应 dicks_C_sigma_vs_dH.png。",
                    "金色曲线 ρ_C=1：w_H=2kT@1000°C，w_σ 由 ZrHfCeYGd 反解使该点 ρ_C=1。",
                    "图2：ρ_C≤1 的 129 条，对应 dicks_C_sd_vs_gamma.png；簇名来自 Ward+后处理。",
                    f"源表：{SRC / 'ranked_rho_C.csv'}；{SRC / 'sd_gamma_clusters_pass_C.csv'}",
                ]
            }
        )
        meta.to_excel(writer, sheet_name="说明", index=False)
        _style_sheet(writer, "说明", meta)

    rank_path = OUT_DIR / "质量无序度排序表.xlsx"
    with pd.ExcelWriter(rank_path, engine="openpyxl") as writer:
        rank.to_excel(writer, sheet_name="Γ_M全排序_129", index=False)
        _style_sheet(writer, "Γ_M全排序_129", rank)
        top10 = rank.head(10).copy()
        top10.to_excel(writer, sheet_name="Γ_M前十_图3", index=False)
        _style_sheet(writer, "Γ_M前十_图3", top10)
        meta = pd.DataFrame(
            {
                "说明": [
                    "按质量无序 Γ_M 降序；仅含方案 C 过关（ρ_C≤1）的 129 条。",
                    "排名与 ranked_kappa_pass_C.csv 的 rank_kappa 一致；图 3 只画前十。",
                    "Γ_M 是质量散射代理，不是实测热导。",
                    f"源表：{SRC / 'ranked_kappa_pass_C.csv'} + sd_gamma_clusters_pass_C.csv",
                ]
            }
        )
        meta.to_excel(writer, sheet_name="说明", index=False)
        _style_sheet(writer, "说明", meta)

    print(f"Wrote {fig12_path}  (图1 n={len(fig1)}, 图2 n={len(fig2)})")
    print(f"Wrote {rank_path}  (Γ_M n={len(rank)})")


if __name__ == "__main__":
    main()
