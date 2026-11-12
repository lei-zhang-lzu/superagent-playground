"""Export the Fig.4 (δ_r %, δ_M %) scatter table to Excel.

    python scripts/export_delta_r_delta_m_excel.py
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "outputs" / "he_ceramic_screen" / "dicks_c_synth"
OUT = ROOT / "docs" / "paper" / "tables" / "图4_δr_δM_数据.xlsx"
ANCHOR = "Zr-Hf-Ce-Y-Gd"


def main() -> None:
    df = pd.read_csv(SRC / "delta_r_delta_m_clusters_pass_C.csv")
    out = pd.DataFrame(
        {
            "质量无序排名": df["rank_kappa"],
            "组成": df["metals"],
            "RE标签": df["re_tag"],
            "n_F": df["n_F"],
            "宿主": df["host"],
            "簇名称": df["commonality"],
            "簇角色": df["role"],
            "尺寸相对涨落_δr (%)": df["delta_r_pct"],
            "质量相对涨落_δM (%)": df["delta_M_pct"],
            "尺寸无序_Γ_r": df["gamma_r"],
            "质量无序_Γ_M": df["gamma_M"],
            "尺寸无序_SD (Å)": df["radius_SD_A"],
            "ρ_C": df["rho_C"],
            "实验标签": df["exp_label"],
            "文献锚点_YGd": df["metals"].eq(ANCHOR).map({True: "是", False: ""}),
        }
    ).sort_values("质量相对涨落_δM (%)", ascending=False, kind="mergesort").reset_index(drop=True)

    meta = pd.DataFrame(
        {
            "说明": [
                "对应 dicks_C_delta_r_vs_delta_m.png（图4）：横轴 δ_r (%)，纵轴 δ_M (%)；无聚类椭圆。",
                "簇划分与图2 (SD,Γ_M) 相同。",
                "Γ_r=(δ_r/100)^2，Γ_M=(δ_M/100)^2；SD 为半径样本标准差 (Å)。",
                f"源表：{SRC / 'delta_r_delta_m_clusters_pass_C.csv'}",
            ]
        }
    )

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUT, engine="openpyxl") as writer:
        out.to_excel(writer, sheet_name="δr_δM散点_129", index=False)
        meta.to_excel(writer, sheet_name="说明", index=False)
        ws = writer.sheets["δr_δM散点_129"]
        ws.freeze_panes = "A2"
        for i, col in enumerate(out.columns, start=1):
            series = out.iloc[:, i - 1].astype(str)
            width = min(max(len(str(col)), int(series.map(len).max()) + 2), 28)
            ws.column_dimensions[ws.cell(1, i).column_letter].width = width
    print(f"Wrote {OUT}  n={len(out)}")


if __name__ == "__main__":
    main()
