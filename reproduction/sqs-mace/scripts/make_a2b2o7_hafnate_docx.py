"""铪酸盐管线：流程与结果分析 Word（``docs/铪酸盐A2Hf2O7_流程与结果分析.docx``）。

    python scripts/make_a2b2o7_hafnate_figures.py
    python scripts/make_a2b2o7_hafnate_docx.py
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "铪酸盐A2Hf2O7_流程与结果分析.docx"
FIG = ROOT / "docs" / "paper" / "figures" / "hafnate"
NEAR = ROOT / "outputs" / "a2b2o7_hafnate" / "near_r146.csv"

NAVY = RGBColor(0x0F, 0x2C, 0x4C)
INK = RGBColor(0x1C, 0x1C, 0x1C)
MUTED = RGBColor(0x5A, 0x64, 0x70)
CN = "Microsoft YaHei"
EN = "Times New Roman"


def set_run(run, size=11, bold=False, color=INK, italic=False):
    run.bold = bold
    run.italic = italic
    run.font.size = Pt(size)
    run.font.color.rgb = color
    run.font.name = EN
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = rPr.makeelement(qn("w:rFonts"), {})
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:ascii"), EN)
    rFonts.set(qn("w:hAnsi"), EN)
    rFonts.set(qn("w:eastAsia"), CN)
    rFonts.set(qn("w:cs"), EN)


def add_text(p, text, size=11, bold=False, color=INK, italic=False):
    run = p.add_run(text)
    set_run(run, size=size, bold=bold, color=color, italic=italic)
    return run


def style_paragraph(p, space_after=8, space_before=0, first_line=True, align=None):
    pf = p.paragraph_format
    pf.space_after = Pt(space_after)
    pf.space_before = Pt(space_before)
    pf.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    if first_line:
        pf.first_line_indent = Cm(0.74)
    if align is not None:
        p.alignment = align


def body(doc, text, first_line=True):
    p = doc.add_paragraph()
    style_paragraph(p, first_line=first_line)
    add_text(p, text)
    return p


def heading(doc, text, level=1):
    p = doc.add_heading(text, level=level)
    for run in p.runs:
        set_run(run, size=16 if level == 1 else 14, bold=True, color=NAVY)
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(8)
    return p


def formula(doc, text):
    p = doc.add_paragraph()
    style_paragraph(p, space_after=10, space_before=6, first_line=False, align=WD_ALIGN_PARAGRAPH.CENTER)
    add_text(p, text, size=12, italic=True)


def caption(doc, text):
    p = doc.add_paragraph()
    style_paragraph(p, space_after=12, first_line=False, align=WD_ALIGN_PARAGRAPH.CENTER)
    add_text(p, text, size=10, color=MUTED)


def add_figure(doc, path: Path, cap: str, width_cm=15.2):
    if not path.is_file():
        body(doc, f"[缺图：{path.name}]", first_line=False)
        caption(doc, cap)
        return
    p = doc.add_paragraph()
    style_paragraph(p, space_after=4, first_line=False, align=WD_ALIGN_PARAGRAPH.CENTER)
    run = p.add_run()
    run.add_picture(str(path), width=Cm(width_cm))
    caption(doc, cap)


def shade_header(cell):
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    shd = tcPr.makeelement(qn("w:shd"), {})
    shd.set(qn("w:fill"), "0F2C4C")
    shd.set(qn("w:val"), "clear")
    tcPr.append(shd)


def add_table(doc, headers, rows, cap: str):
    caption(doc, cap)
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(headers):
        cell = table.rows[0].cells[i]
        cell.text = ""
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        add_text(p, h, size=9, bold=True, color=RGBColor(0xFF, 0xFF, 0xFF))
        shade_header(cell)
    for r, row in enumerate(rows):
        for i, val in enumerate(row):
            cell = table.rows[r + 1].cells[i]
            cell.text = ""
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            add_text(p, str(val), size=9)
    doc.add_paragraph()


def set_document_defaults(doc: Document) -> None:
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.left_margin = Cm(2.54)
    sec.right_margin = Cm(2.54)
    sec.top_margin = Cm(2.54)
    sec.bottom_margin = Cm(2.54)
    style = doc.styles["Normal"]
    style.font.name = EN
    style.font.size = Pt(11)
    style.element.rPr.rFonts.set(qn("w:eastAsia"), CN)
    for name in ("Heading 1", "Heading 2"):
        hs = doc.styles[name]
        hs.font.color.rgb = NAVY
        hs.font.name = CN
        hs.element.rPr.rFonts.set(qn("w:eastAsia"), CN)


def make() -> Path:
    doc = Document()
    set_document_defaults(doc)

    t = doc.add_paragraph()
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    t.paragraph_format.space_after = Pt(6)
    add_text(t, "高熵稀土铪酸盐 A2Hf2O7 计算管线：流程与结果", size=18, bold=True, color=NAVY)

    sub = doc.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    style_paragraph(sub, space_after=14, first_line=False)
    add_text(
        sub,
        "描述符 252  ·  同计量 F vs P 梯子 20（+1 文献萤石）  ·  辞开焓 9×2  ·  独立于萤石 HEO",
        size=10,
        color=MUTED,
    )

    body(
        doc,
        "本文记录铪酸盐管线的现行计算流程、已完成的能量表，以及据此能成立的分析。"
        "对象是等摩尔五元 A2Hf2O7（O/M=1.75）。"
        "B 位锁定为 Hf；A 位取自 {Y, La, Sm, Gd, Dy, Ho, Er, Tm, Yb, Lu}。"
        "本管线不进入萤石 HEO 的 Ce 锁、pass_gate、成对 μ_mix 与 1773 K 过关，"
        "也不把补偿氧空位上的烧绿石样 / C 型分相当作铪酸盐双相。"
        "本组目前无法补充烧结 XRD，结论停在 0 K 焓，不写成相分类器。",
    )

    heading(doc, "1  口径与科学问句")
    body(
        doc,
        "实验图像来自高熵稀土铪酸盐的焦绿石（Fd-3m）与缺陷萤石共存。"
        "Fan 等用半径比与尺寸无序作 P+F 经验窗：r = r̄_A(CN8)/r_Hf(CN6) 落在约 [1.4, 1.5]，"
        "且 A 位尺寸无序 δ_r > 5%。组会片子给出两根核对纤维："
        "(YHoErYbLu)2Hf2O7 为单萤石，(LaSmGdYLu)2Hf2O7 为焦绿石+萤石。"
        "Subramanian 对 A2B2O7 焦绿石的半径比经验范围大约为 1.46–1.78，低于约 1.46 倾向缺陷萤石 [1]。",
    )
    body(
        doc,
        "物理上，双相不是「同一套 A 位在两种格子之间近简并」，而是大半径稀土更倾向焦绿石、"
        "小半径稀土更倾向萤石，从而在相同 O/M 下劈成两套 A2Hf2O7。"
        "因此计算分两层。第一层仍算同一总成分的无序萤石对 Fd-3m 焦绿石，"
        "用来回答谁在同计量下更低，并核对片子；"
        "第二层把 A 位按半径劈开，算大端焦绿石与小端萤石的混合物相对单相的焓差。",
    )
    formula(doc, "ΔE = E(fluorite SQS) − E(Fd-3m pyrochlore)")
    body(
        doc,
        "正值表示焦绿石更低。|ΔE| 小不是 XRD 双相判据。",
        first_line=False,
    )
    formula(
        doc,
        "ΔE_PF = min(E_F, E_P) − [x E_P(large) + (1 − x) E_F(small)]",
    )
    body(
        doc,
        "正值表示单相更高，焓上有拆成 P+F 的驱动力。x = n_大/5，两相都保持 A2Hf2O7。"
        "不用 1773 K 作过关尺子，也不把 C 型 RE2O3 + HfO2 当作本问句的双相。",
        first_line=False,
    )
    add_figure(
        doc,
        FIG / "fig_hafnate_flow.png",
        "图 1  铪酸盐管线现行流程。描述符全表不定切；能量先走 δ_r 梯子，再走短队列辞开焓。",
        width_cm=16.0,
    )

    heading(doc, "2  组成空间与描述符")
    body(
        doc,
        "A 位 10 元等摩尔五元，组合数 C(10,5)=252。离子半径取 Shannon 修订表 [2]："
        "A 位 CN=8，Hf 取 CN=6（焦绿石 B 位八面体）。"
        "池中无 Pr、Nd、Eu、Tb 的 CN=8 半径，因此接不到 Fan 图中 r≈1.54 的纯焦绿石端元（例如含 Nd/Eu 的 LaNdSmEuGd），"
        "本轮不编造半径、不补实验。"
        "尺寸无序与质量反差只在 A 位等摩尔分数上计算",
    )
    formula(doc, "δ_r = 100 × [ Σ x_i (1 − r_i / r̄_A)^2 ]^{1/2},    Γ_M = Σ x_i (1 − M_i / M̄)^2")
    body(
        doc,
        "Fan 盒（r∈[1.4,1.5] 且 δ_r>5%）与 Subramanian 窗（r≥1.46）只作标签，不删除组成、不定能量切。",
        first_line=False,
    )
    body(
        doc,
        "252 条的 r 仅覆盖 1.401–1.504，几乎全部落在 Fan 的半径窗内，半径比本身切不动本库。"
        "δ_r 为 1.14%–6.81%。Fan 盒 123 条，Subramanian P 窗 103 条。"
        "Fan 盒 123/123 含 La，P(La|盒)=1；盒外含 La 约 2%。"
        "因此在本 10 元池中，「落入 Fan 盒」与「A 位含 La」几乎同义，不能当作双相分类器去筛 252 条。"
        "图 2 按是否含 La 分成两幅，每幅 126 条均用引线标出组分名；青绿圈为已算同计量能量，橙星为片子 hold-out，金色点线为 Subramanian r=1.46。",
    )
    add_figure(
        doc,
        FIG / "fig_hafnate_descriptor_nola.png",
        "图 2(a)  不含 La 的 126 条。金色点线为 r=1.46；该云的右沿贴着点线。",
        width_cm=16.0,
    )
    add_figure(
        doc,
        FIG / "fig_hafnate_descriptor_la.png",
        "图 2(b)  含 La 的 126 条。虚线框为 Fan 盒（δ_r>5%）；点线仍为 r=1.46。",
        width_cm=16.0,
    )
    body(
        doc,
        "表 1 列出落在点线两侧、|r − 1.46| ≤ 0.010 的组成，按到 r=1.46 的距离升序。"
        "最近的两条 LaDyHoErLu 与 YLaHoErYb 的 r 在四舍五入下就是 1.46000。"
        "同一距离窗口里既有不含 La、低无序的 YSmGdDyEr（δ_r=2.56%），也有含 La、高无序的 Fan 盒组成，"
        "说明 r=1.46 本身并不分开两朵云。",
    )
    if NEAR.is_file():
        near = pd.read_csv(NEAR)
        rows = []
        for rec in near.to_dict(orient="records"):
            rows.append(
                [
                    str(int(rec["rank_dist"])),
                    str(rec["name"]),
                    f"{rec['r_A_over_r_Hf']:.5f}",
                    f"{rec['r_minus_146']:+.5f}",
                    f"{rec['abs_d_r']:.5f}",
                    f"{rec['delta_r_pct']:.2f}",
                    "是" if int(rec["has_La"]) else "",
                    "是" if int(rec["in_fan_box"]) else "",
                    "*" if int(rec["holdout"]) else "",
                ]
            )
        add_table(
            doc,
            ["序", "组成", "r", "r−1.46", "|Δr|", "δ_r/%", "La", "Fan", "片"],
            rows,
            "表 1  点线 r=1.46 附近组成（|r−1.46|≤0.010），按 |Δr| 升序。片=* 为片子 hold-out。",
        )
    else:
        body(doc, "[缺表：请先运行 scripts/make_a2b2o7_hafnate_figures.py 生成 near_r146.csv]", first_line=False)

    heading(doc, "3  同计量能量：Fd-3m 焦绿石对无序萤石")
    heading(doc, "3.1  结构与势", level=2)
    body(
        doc,
        "焦绿石按 Fd-3m origin 1 构筑：A 在 16c (1/8,1/8,1/8)，B 在 16d (5/8,5/8,5/8)，"
        "O 在 48f (x,0,0) 取 x=0.330，O′ 在 8b。"
        "在该 origin 上若误用 x≈0.42，氧与阳离子重叠，能量会落到非物理区间；流程中最短原子间距 dmin<1.6 Å 即报错。"
        "原胞作 det=5 的超胞，得到 20 个 A、20 个 Hf、70 个 O（110 原子）。"
        "A 位五元等摩尔 SQS（400 次阳离子打乱，最小化近邻错配）。",
    )
    body(
        doc,
        "无序萤石取常规萤石胞 5×2×1，40 个阳离子。A:B=1:1，A 位五元等摩尔，Hf 占阳离子一半。"
        "相对 AO2 的氧空位分数 δ=0.25，使 O/M=1.75 与焦绿石一致；空位按最远点放置。"
        "两套结构均用 MACE-MPA-0 medium 全胞弛豫（不锁立方，Frechet 应变），能量按阳离子归一后相减得到 ΔE。"
        "缓存键为 名称|格子|δ=0.2500|relax，两根片子的名称固定为 YHoErYbLu 与 LaSmGdYLu，避免池序重排打不中缓存。",
    )
    heading(doc, "3.2  梯子取样", level=2)
    body(
        doc,
        "252 条不全算。沿 δ_r 均匀抽取 18 条，强制纳入两根片子，共 20 条。"
        "随后为对照文献单萤石 DyHoErTmLu 补算一对 F/P，不改原梯子定义。"
        "不铺 Fan 盒 123 条：同计量 ΔE 已显示不随 δ_r 走向简并，铺全盒不能把 |ΔE| 变成双相分类器。",
    )
    heading(doc, "3.3  结果", level=2)
    body(
        doc,
        "20 条梯子中 18 条萤石更低，中位 ΔE=−135 meV/阳离子，范围为 −254 至 +22 meV。"
        "焦绿石略低的仅两条：SmDyHoErYb（+11 meV，无 La、不在 Fan 盒）与 LaSmTmYbLu（+22 meV，δ_r 最大）。"
        "|ΔE|≤50 meV 的还有 LaSmGdHoEr 与 YLaHoYbLu。近简并同时出现在盒内与盒外。"
        "ΔE 对 δ_r 的 Spearman 相关为 0.21（p=0.38），对 r 为 0.06（p=0.80）。"
        "Fan 盒内中位 ΔE=−95 meV，盒外 −152 meV，都是萤石更低；盒内外 |ΔE| 的 Mann–Whitney p=0.52。"
        "|ΔE| 对 has_La、Fan 盒、Γ_M 均无显著相关（p>0.3）。"
        "has_Yb 与 |ΔE| 的 Spearman 为 −0.35（p=0.13），方向与已知 MACE 对 Yb 焓偏差一致，不作分类依据。",
    )
    add_figure(
        doc,
        FIG / "fig_hafnate_ladder.png",
        "图 3  同计量 ΔE 随 δ_r。正值表示焦绿石更低。橙点在 Fan 盒内，青点在盒外；菱形为文献萤石 DyHoErTmLu 补算。",
        width_cm=14.8,
    )
    add_table(
        doc,
        ["组成", "r", "δ_r / %", "Fan", "ΔE / meV", "更低相"],
        [
            ["YHoErYbLu *", "1.408", "1.65", "", "−54", "萤石"],
            ["LaSmGdYLu *", "1.490", "5.82", "是", "−195", "萤石"],
            ["YDyHoErTm", "1.425", "1.14", "", "−168", "萤石"],
            ["SmDyHoErYb", "1.439", "3.10", "", "+11", "焦绿石"],
            ["LaSmGdHoEr", "1.496", "5.25", "是", "−22", "萤石"],
            ["YLaHoYbLu", "1.452", "6.44", "是", "−48", "萤石"],
            ["LaSmTmYbLu", "1.463", "6.81", "是", "+22", "焦绿石"],
            ["DyHoErTmLu †", "1.413", "1.71", "", "−211", "萤石"],
        ],
        "表 2  代表组成的同计量 ΔE（meV/阳离子）。* 片子 hold-out；† 梯子外补算。正值 = 焦绿石更低。",
    )
    body(
        doc,
        "片子两根纤维的同计量结果与「近零即双相」相反。"
        "宣称单萤石的 YHoErYbLu：萤石低 54 meV，与片子不冲突。"
        "宣称 P+F 的 LaSmGdYLu：萤石低 195 meV，简并更弱。"
        "文献单萤石 DyHoErTmLu 萤石低 211 meV，与低无序、无 La 的描述符位置一致。"
        "同计量层能够支持「本库多数五元萤石占优」，不能识别实验双相。",
    )

    heading(doc, "4  辞开焓：大端焦绿石 + 小端萤石")
    heading(doc, "4.1  流程", level=2)
    body(
        doc,
        "在无法补样的前提下，双相只做计算。"
        "对选定总成分，A 位按 Shannon CN=8 从大到小排序，做两种整数劈法：2 大+3 小（x=0.4）与 3 大+2 小（x=0.6）。"
        "大端只建焦绿石，小端只建无序萤石。"
        "3 元 A 位用 det=3 的焦绿石超胞（12 A + 12 Hf + 42 O）及 24 阳离子萤石胞；"
        "2 元 A 位仍用 20 A / 40 阳离子配方。能量按阳离子比较，允许胞尺寸不同。"
        "短队列 9 条：双峰含 La 四条、含 La 但小端不够尖一条、无 La 低无序对照三条、无 La 近简并一条。"
        "五元格子能命中梯子缓存则复用；新算 DyHoErTmLu 一对与去重后的碎片胞。全程 47 胞、18 种劈法。",
    )
    heading(doc, "4.2  结果", level=2)
    body(
        doc,
        "18 种劈法中仅 2 种 ΔE_PF>0。"
        "每条总成分取两种劈法中较正的一条：最大为 SmDyHoErYb 的 3+2（+34 meV），"
        "其次 YLaHoYbLu 的 3+2（+24 meV）。"
        "其余 7 条最佳值均为负。低无序对照最负：YDyHoErTm −346 meV，DyHoErTmLu −252 meV，YHoErYbLu −153 meV。"
        "片子 P+F 纤维 LaSmGdYLu 的最佳辞开为 −25 meV，仍偏向单相萤石。",
    )
    add_figure(
        doc,
        FIG / "fig_hafnate_dual.png",
        "图 4  九条总成分两种劈法的 ΔE_PF。正值表示混合物相对单相更低。青柱为 2+3，橙柱为 3+2。",
        width_cm=14.8,
    )
    add_figure(
        doc,
        FIG / "fig_hafnate_dual_best.png",
        "图 5  每条总成分的最佳 ΔE_PF。绿色为弱正，青色为负（单相更稳）。",
        width_cm=14.8,
    )
    add_table(
        doc,
        ["总成分", "最佳劈法", "大端 P", "小端 F", "ΔE_PF / meV", "角色"],
        [
            ["SmDyHoErYb", "3+2", "Sm-Dy-Ho", "Er-Yb", "+34", "无 La 近简并"],
            ["YLaHoYbLu", "3+2", "Y-La-Ho", "Yb-Lu", "+24", "含 La 双峰"],
            ["LaSmGdHoEr", "2+3", "La-Sm", "Gd-Ho-Er", "−20", "含 La，小端偏大"],
            ["LaSmTmYbLu", "3+2", "La-Sm-Tm", "Yb-Lu", "−23", "δ_r 最大"],
            ["LaSmGdYLu", "2+3", "La-Sm", "Y-Gd-Lu", "−25", "片子 P+F"],
            ["YLaSmErYb", "2+3", "La-Sm", "Y-Er-Yb", "−70", "含 La 双峰"],
            ["YHoErYbLu", "3+2", "Y-Ho-Er", "Yb-Lu", "−153", "片子萤石"],
            ["DyHoErTmLu", "2+3", "Dy-Ho", "Er-Tm-Lu", "−252", "文献萤石"],
            ["YDyHoErTm", "2+3", "Y-Dy", "Ho-Er-Tm", "−346", "最低无序"],
        ],
        "表 3  辞开焓最佳劈法（meV/阳离子）。正值 = 焓上倾向 P+F 混合物。",
    )

    heading(doc, "5  结果分析")
    body(
        doc,
        "第一，描述符层说明本 10 元池不是 Fan 图的完整切片。"
        "r 跨度只有约 0.10，Fan 半径窗几乎覆盖全库；真正把点送进「高无序盒」的是 La。"
        "因此 has_La 或 Fan 盒不能作为双相筛选项。",
    )
    body(
        doc,
        "第二，同计量层给出本库的焓优势相是无序萤石。"
        "18/20 萤石更低，中位差约 0.13 eV/阳离子，远大于近邻 SQS 噪声。"
        "片子与文献的单萤石端与计算一致；片子的 P+F 端在同计量下反而更偏向萤石。"
        "这说明「同一公式换格子」回答不了双向问题，继续铺 Fan 盒 123 条同计量 ΔE 没有信息增益。",
    )
    body(
        doc,
        "第三，辞开层给出目前唯一直接对准双相图像的焓。"
        "低无序、无 La 的对照在 150–450 meV 量级上不支持拆相，这是本轮最干净的结论，"
        "并与片子萤石纤维、文献 DyHoErTmLu 同向。"
        "含 La 的双峰组成多数仍为弱负（−20 至 −70 meV）：即便把 A 位按半径劈开，"
        "0 K 下单相萤石仍然略低。"
        "仅有的两条弱正（+24、+34 meV）与 SQS 取样以及 24 对 40 阳离子的有限尺寸误差同量级，"
        "不能写成实验双相名单。",
    )
    body(
        doc,
        "第四，含 Yb 的小端萤石（Yb-Lu、Er-Yb）每阳离子能量明显高于不含 Yb 的同类 2 元萤石，"
        "幅度约 1 eV，与本仓库在萤石 HEO 中对 Yb 的 MACE 偏差方向一致。"
        "该偏差使含 Yb 小端的混合物偏高，从而压低 ΔE_PF，"
        "即弱正可能被低估，但不足以把 −150 meV 以下的负对照翻转为正。",
    )
    body(
        doc,
        "与 Fan 图的张力因此可以表述为：片子用半径比–无序图标定的是烧结相，"
        "本管线算的是 0 K 下同 O/M 的焓。"
        "没有 TΔS、没有烧结动力学、没有新的 XRD，不能宣称推翻片子赋值；"
        "只能说在现行势与短队列上，焓不支持把 Fan 盒或同格子近简并写成双相门。",
    )

    heading(doc, "6  可写入结论的范围")
    body(
        doc,
        "可以记录：本 10 元 A 位的等摩尔五元 A2Hf2O7，同计量以无序萤石占优；"
        "Fan 半径窗切不动本库，Fan 盒等价于含 La；"
        "同计量 ΔE 不随 δ_r 或 r 单调；"
        "按半径劈开后，低无序组成强烈倾向单相；"
        "片子 P+F 纤维在 0 K 辞开焓上仍偏向单萤石。",
    )
    body(
        doc,
        "不能记录：算出了实验双相名单；用 1773 K 或 |ΔE|≤50 meV 过关；"
        "把 C 型 + HfO2 叫双向；必须把 Fan 盒 123 条同计量能量铺完；"
        "在缺 Nd/Eu 半径时讨论 r≈1.54 的纯焦绿石端元。"
        "无新实验前提下，若继续计算，优先加 Shannon 表扩 Nd/Eu 端元或换第二势交叉检验，而不是重复同计量梯子。",
    )

    heading(doc, "7  数据与脚本")
    body(
        doc,
        "描述符与梯子：scripts/a2b2o7_hafnate_screen.py、a2b2o7_hafnate.py、a2b2o7_hafnate_run.py。"
        "辞开：scripts/a2b2o7_hafnate_dual.py。"
        "表与缓存：outputs/a2b2o7_hafnate/ 下 ranked_descriptors.csv、near_r146.csv、queue_ladder.csv、"
        "ranked_pyro_vs_fluorite.csv、ranked_dual_phase.csv、energies.json。"
        "图由 scripts/make_a2b2o7_hafnate_figures.py 生成，写入 docs/paper/figures/hafnate/。"
        "本文由 scripts/make_a2b2o7_hafnate_docx.py 生成，勿手改 docx。",
        first_line=False,
    )

    heading(doc, "8  参考文献")
    refs = [
        "[1] Subramanian M A, Aravamudan G, Subba Rao G V. Oxide pyrochlores — A review. Prog Solid State Chem, 1983, 15: 55–143.",
        "[2] Shannon R D. Revised effective ionic radii and systematic studies of interatomic distances in halides and chalcogenides. Acta Crystallogr A, 1976, 32: 751–767.",
        "[3] 组会片子所用高熵稀土铪酸盐 r–δ_r / P+F 经验窗（Fan 等，JMST；锆酸盐标定 r∈[1.4,1.5] 且 δ_r>5%）。两根核对纤维为 (YHoErYbLu)2Hf2O7 与 (LaSmGdYLu)2Hf2O7。",
    ]
    for r in refs:
        body(doc, r, first_line=False)

    note = doc.add_paragraph()
    style_paragraph(note, first_line=False, space_before=6)
    add_text(
        note,
        "口径：铪酸盐管线独立于萤石 HEO。无 Ce 锁，无 pass_gate，无 1773 K 过关。"
        "双相定义为同一 O/M 下大 RE 焦绿石与小 RE 萤石的辞开，不是同格子近简并，不是 C 型分相。"
        "本组无新 XRD。含 Yb 的焓不作定量排序依据。",
        size=10,
        color=MUTED,
    )

    OUT.parent.mkdir(parents=True, exist_ok=True)
    try:
        doc.save(OUT)
        path = OUT
    except PermissionError:
        path = OUT.with_name(OUT.stem + "_new" + OUT.suffix)
        doc.save(path)
        print(f"{OUT.name} is open; wrote {path}")
    else:
        print(f"Wrote {path}")
    return path


if __name__ == "__main__":
    make()
