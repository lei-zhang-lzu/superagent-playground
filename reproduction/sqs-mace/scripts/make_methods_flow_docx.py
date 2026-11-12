"""流程简版。从手工修改稿抽步骤，不写文献解释，不覆盖原稿。

    python scripts/make_methods_flow_docx.py
"""

from __future__ import annotations

import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from make_he_ceramic_paper_docx import (  # noqa: E402
    DICKS_FIG,
    MUTED,
    add_figure,
    add_table,
    add_text,
    body,
    formula,
    heading,
    set_document_defaults,
    style_paragraph,
)

OUT = ROOT / "docs" / "萤石HEO分层筛选_方法_流程简版.docx"


def make() -> Path:
    doc = Document()
    set_document_defaults(doc)

    t = doc.add_paragraph()
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    t.paragraph_format.space_after = Pt(6)
    add_text(t, "材料与方法（流程简版）", size=18, bold=True)

    sub = doc.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    style_paragraph(sub, space_after=14, first_line=False)
    add_text(sub, "只记步骤  ·  图 1 ρ_C  ·  图 2 Γ_r–Γ_M  ·  图 3 Γ_M 前十", size=10, color=MUTED)

    body(
        doc,
        "缺陷萤石等摩尔五元高熵氧化物按三步筛选，对应图 1、图 2 与图 3。"
        "第一步算可合成性距离 ρ_C，保留 ρ_C≤1。"
        "第二步在 (Γ_r, Γ_M) 上成簇并命名。"
        "第三步按 Γ_M 降序取前十。成分门只要求含 Ce。",
    )

    heading(doc, "图 1  可合成性平面", level=2)
    add_figure(
        doc,
        DICKS_FIG / "dicks_C_sigma_vs_dH.png",
        "图 1  补偿 δ 萤石 SQS。横轴 ΔH_HEO，纵轴 σ_Ei。"
        "金色曲线 ρ_C=1（w_H=2 k_B T=219 meV，w_σ=85.7 meV，锚点 ZrHfCeYGd）。"
        "星号为锚点。曲线内按 n_F 分色；灰色点 ρ_C>1。",
    )
    body(
        doc,
        "目标格子为立方萤石 Fm-3m。阳离子配位数 8，氧配位数 4。"
        "半径用 Shannon CN=8：Zr4+ 0.84 Å，Hf4+ 0.83 Å，Ce4+ 0.97 Å。"
        "元素池为 Zr, Hf, Ce, Y, La, Sm, Gd, Dy, Ho, Er, Yb。等摩尔五元 C(11,5)=462。"
        "必须含 Ce；不含 Ce 的 252 条不过门。"
        "n_F 为配方中四价元素个数。过门组成 n_F=1、2、3 分别为 70、112、28 条。",
    )
    body(doc, "Zr、Hf、Ce 取 +4，Y 与稀土取 +3。电荷补偿空位")
    formula(doc, "δ = ½ (n − n_F) / n")
    body(
        doc,
        "五元 n_F=3、2、1 对应 δ=0.20、0.30、0.40，即 O/M=1.80、1.70、1.60。"
        "图 1 两轴都在这一化学计量上计算。δ 不写入成分门。",
        first_line=False,
    )
    body(doc, "从 Fm-3m 常规胞搭超胞，初始边长")
    formula(doc, "a = (4/√3) (r̄ + 1.38 Å)")
    body(
        doc,
        "r̄ 为阳离子半径等摩尔平均，1.38 Å 为 O2− 的 CN=4 半径。"
        "五元超胞 5×1×1，20 个阳离子、每种 4 份。满氧 40 个氧；补偿后为 36、34 或 32 个氧。"
        "等摩尔标签打乱 400 次。近邻对取最短阳离子–阳离子距离的 1.15 倍以内，对数记为 N。"
        "随机固溶期望 N_aa^0 = x_a² N，N_ab^0 = 2 x_a x_b N。"
        "保留 S = Σ_ab (N_ab − N_ab^0)² 最小的阳离子占位。种子按组成从 0 派生。"
        "空位去掉 round(N_cation δ) 个氧，彼此尽量远离。",
        first_line=False,
    )
    body(
        doc,
        "能量用 MACE-MPA-0 medium，128 通道，L=1，float64。"
        "ASE LBFGS 全胞弛豫，力阈值 0.05 eV/Å，步数上限 80。能量为 0 K 势能。",
    )
    body(doc, "横轴为相对二元氧化物基态的混合焓。先对齐到每阳离子 AO2")
    formula(doc, "ε = E / n_cat + (n_ox / n_cat − 2) · ½ E_O2")
    formula(doc, "ΔH_HEO = ε_SQS − (1/n) Σ_i ε_i")
    body(
        doc,
        "纵轴 σ_Ei：氧不计入。每种阳离子取超胞内能量的总体标准差，再对阳离子种类取平均。",
        first_line=False,
    )
    formula(doc, "ρ_C = (1/√2) [ (σ_Ei / w_σ)² + (ΔH_HEO / w_H)² ]^{1/2}")
    body(
        doc,
        "T_hold=1000 °C（1273 K），k_B T=109.7 meV。正焓接受率 P = exp(−ΔH_HEO / k_B T)，ΔH_HEO≤0 时 P=1。"
        "取 w_H=2 k_B T=219 meV。",
        first_line=False,
    )
    body(doc, "固定 w_H，用锚点 ZrHfCeYGd 使 ρ_C=1，解")
    formula(doc, "w_σ = σ_Ei^{YGd} / [2 − (ΔH_HEO^{YGd} / w_H)²]^{1/2}")
    body(
        doc,
        "得 w_σ=85.7 meV。过关取 ρ_C≤1。含 Ce 且能量描述符完整的组成进入图 1，曲线上及以内 129 条过关。",
        first_line=False,
    )

    heading(doc, "图 2  尺寸无序–质量无序", level=2)
    add_figure(
        doc,
        DICKS_FIG / "dicks_C_gamma_r_vs_gamma_M.png",
        "图 2  横轴 Γ_r，纵轴 Γ_M。两点均无量纲。",
    )
    body(doc, "只保留 ρ_C≤1 的 129 条。")
    formula(doc, "Γ_r = Σ_i x_i (1 − r_i / r̄)²")
    formula(doc, "Γ_M = Σ_i x_i (1 − M_i / M̄)²")
    body(
        doc,
        "等摩尔 x_i=1/5。半径为 Shannon CN=8。Γ_M 用于下一步排序，不是实测热导。",
        first_line=False,
    )
    body(
        doc,
        "在标准化 (Γ_r, Γ_M) 上做 Ward 聚类，再按宿主与元素出现率命名："
        "ZrHfCeY+RE（7 条，含 YGd、YSm、YLa，Γ_M 中位 0.076）；"
        "ZrCe+Y（12 条）；Zr+La（27 条）；ZrHfCe+La（5 条）；Ce+Y（5 条）；Ce+Sm（4 条）；"
        "HfCe+La（12 条）；Ce/HfCe（23 条）；混合带（34 条）。",
    )

    heading(doc, "图 3  质量无序前十", level=2)
    add_figure(
        doc,
        DICKS_FIG / "dicks_C_gamma_M_bars.png",
        "图 3  过关组成按 Γ_M 降序的前十。配色与图 2 的簇一致：蓝 ZrHfCeY+RE，绿 ZrCe+Y。",
    )
    body(
        doc,
        "129 条按 Γ_M 降序，只列前十，条形颜色沿用图 2 的簇。"
        "前四为 ZrHfCeY+RE（Yb/Er/Ho/Dy），Γ_M=0.082–0.076。"
        "第 6 为锚点 ZrHfCeYGd（ρ_C=1）。第 9 为 ZrHfCeYSm。",
    )
    add_table(
        doc,
        ["序", "组成", "Γ_M", "ρ_C"],
        [
            ["1", "ZrHfCeYYb", "0.082", "0.32"],
            ["2", "ZrHfCeYEr", "0.079", "0.80"],
            ["3", "ZrHfCeYHo", "0.078", "0.78"],
            ["4", "ZrHfCeYDy", "0.076", "0.80"],
            ["5", "ZrCeYErYb", "0.075", "0.60"],
            ["6", "ZrHfCeYGd", "0.074", "1.00"],
            ["7", "ZrCeYHoYb", "0.073", "0.51"],
            ["8", "ZrCeYDyYb", "0.072", "0.36"],
            ["9", "ZrHfCeYSm", "0.072", "0.89"],
            ["10", "ZrHfCeYLa", "0.070", "0.72"],
        ],
        "表 1  图 3 前十。",
    )

    note = doc.add_paragraph()
    style_paragraph(note, first_line=False, space_before=6)
    add_text(note, "流程简版，不含文献解释。原稿仍为「萤石HEO分层筛选_方法.docx」。", size=10, color=MUTED)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT)
    print(f"Wrote {OUT}")
    return OUT


if __name__ == "__main__":
    make()
