"""铪酸盐 A2Hf2O7 管线：结果与分析组会 PPT。改本文件不要手改 pptx。"""

from __future__ import annotations

import sys
from pathlib import Path

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from make_he_ceramic_pptx import (  # noqa: E402
    ACCENT,
    CARD,
    GOLD,
    GREEN,
    INK,
    MUTED,
    NAVY,
    PALE,
    TEAL,
    WHITE,
    add_para,
    add_text,
    bullets,
    card,
    card_title_body,
    title_box,
)

OUT = ROOT / "docs" / "铪酸盐A2Hf2O7_组会_结果与分析.pptx"
FOOT = "组会  ·  铪酸盐 A2Hf2O7  ·  独立于萤石 HEO  ·  SQS + MACE-MPA-0"
PALE_TEAL = RGBColor(0xC5, 0xD5, 0xD5)


def blank_slide(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, prs.slide_height)
    bg.fill.solid()
    bg.fill.fore_color.rgb = PALE
    bg.line.fill.background()
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, Inches(0.08))
    bar.fill.solid()
    bar.fill.fore_color.rgb = TEAL
    bar.line.fill.background()
    foot = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, 0, prs.slide_height - Inches(0.38), prs.slide_width, Inches(0.38)
    )
    foot.fill.solid()
    foot.fill.fore_color.rgb = NAVY
    foot.line.fill.background()
    tb = slide.shapes.add_textbox(
        Inches(0.4), prs.slide_height - Inches(0.34), Inches(12.4), Inches(0.28)
    )
    add_text(tb.text_frame, FOOT, size=11, color=WHITE)
    return slide


def table_rows(slide, left, top, width, row_h, headers, rows, col_w, size=12, header_size=12):
    del width
    x = left
    for h, w in zip(headers, col_w):
        card(slide, x, top, w, row_h, NAVY)
        tb = slide.shapes.add_textbox(
            x + Inches(0.06), top + Inches(0.04), w - Inches(0.08), row_h - Inches(0.06)
        )
        add_text(tb.text_frame, h, size=header_size, bold=True, color=WHITE, space_after=0)
        x += w
    for r, row in enumerate(rows):
        y = top + row_h * (r + 1)
        x = left
        fill = WHITE if r % 2 == 0 else CARD
        for cell, w in zip(row, col_w):
            card(slide, x, y, w, row_h, fill)
            tb = slide.shapes.add_textbox(
                x + Inches(0.06), y + Inches(0.03), w - Inches(0.08), row_h - Inches(0.05)
            )
            add_text(tb.text_frame, cell, size=size, color=INK, space_after=0)
            x += w


def kpi(slide, left, top, width, height, value, label, value_color=NAVY):
    card(slide, left, top, width, height, WHITE)
    vb = slide.shapes.add_textbox(left + Inches(0.12), top + Inches(0.14), width - Inches(0.2), Inches(0.48))
    add_text(vb.text_frame, value, size=22, bold=True, color=value_color, space_after=0)
    lb = slide.shapes.add_textbox(left + Inches(0.12), top + Inches(0.64), width - Inches(0.2), Inches(0.42))
    add_text(lb.text_frame, label, size=12, color=MUTED, space_after=0)


def add_bars(slide, left, top, width, height, categories, values, name, color, horizontal=False):
    data = CategoryChartData()
    data.categories = list(categories)
    data.add_series(name, list(values))
    ctype = XL_CHART_TYPE.BAR_CLUSTERED if horizontal else XL_CHART_TYPE.COLUMN_CLUSTERED
    chart = slide.shapes.add_chart(ctype, left, top, width, height, data).chart
    chart.has_legend = False
    chart.has_title = False
    ser = chart.series[0]
    ser.format.fill.solid()
    ser.format.fill.fore_color.rgb = color
    ser.format.line.fill.background()
    ser.has_data_labels = True
    ser.data_labels.font.size = Pt(9)
    ser.data_labels.font.bold = True
    ser.data_labels.font.color.rgb = INK
    ser.data_labels.number_format = "0"
    plot = chart.plots[0]
    plot.gap_width = 70
    va = chart.value_axis
    va.has_major_gridlines = True
    va.major_gridlines.format.line.color.rgb = RGBColor(0xD0, 0xD7, 0xDE)
    va.tick_labels.font.size = Pt(10)
    va.tick_labels.font.color.rgb = MUTED
    ca = chart.category_axis
    ca.tick_labels.font.size = Pt(10)
    ca.tick_labels.font.color.rgb = INK
    return chart


def make():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    # 0 title
    s = prs.slides.add_slide(prs.slide_layouts[6])
    bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, prs.slide_height)
    bg.fill.solid()
    bg.fill.fore_color.rgb = NAVY
    bg.line.fill.background()
    acc = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(0.18), prs.slide_height)
    acc.fill.solid()
    acc.fill.fore_color.rgb = TEAL
    acc.line.fill.background()
    tb = s.shapes.add_textbox(Inches(0.7), Inches(1.15), Inches(11.8), Inches(0.35))
    add_text(tb.text_frame, "组会汇报  ·  铪酸盐管线", size=16, color=PALE_TEAL, space_after=0)
    tb = s.shapes.add_textbox(Inches(0.7), Inches(1.6), Inches(11.8), Inches(1.5))
    add_text(
        tb.text_frame,
        "高熵稀土铪酸盐 A2Hf2O7：\n同计量焦绿石 / 萤石，以及 P+F 辞开焓",
        size=30,
        bold=True,
        color=WHITE,
        space_after=0,
    )
    tb = s.shapes.add_textbox(Inches(0.7), Inches(3.35), Inches(11.8), Inches(0.4))
    add_text(
        tb.text_frame,
        "B = Hf   ·   A 位等摩尔五元   ·   O/M = 1.75   ·   SQS + MACE-MPA-0",
        size=18,
        color=PALE_TEAL,
        space_after=0,
    )
    tb = s.shapes.add_textbox(Inches(0.7), Inches(4.05), Inches(11.8), Inches(2.2))
    tf = tb.text_frame
    tf.word_wrap = True
    add_text(tf, "独立于萤石 HEO（无 Ce 锁、无 pass_gate、不用 1773 K 过关）。", size=18, color=WHITE, space_after=8)
    add_para(tf, "描述符 252 条全表；δ_r 梯子 20 条 F vs P；辞开焓 9 条总成分 / 18 种劈法。", size=18, color=PALE_TEAL)
    add_para(tf, "无新 XRD。结论停在 0 K 焓，不写成相分类器。", size=18, color=PALE_TEAL)

    # 1 toc
    s = blank_slide(prs)
    title_box(s, "今天讲什么", "口径 → 描述符库 → 同计量 ΔE → 辞开焓 → 能写什么")
    items = [
        ("01", "口径", "和萤石 HEO 不是一条漏斗"),
        ("02", "问句", "双相是大 RE 焦绿石 + 小 RE 萤石"),
        ("03", "描述符 252", "r 跨度太窄，Fan 盒 = 含 La"),
        ("04", "同计量梯子", "18/20 萤石更低，ΔE 不跟 δ_r"),
        ("05", "片子核对", "YHoErYbLu 萤石；LaSmGdYLu 也是萤石"),
        ("06", "辞开焓", "低无序对照强烈不拆；两条弱正"),
        ("07", "边界", "不是 XRD；Yb 与胞尺寸有噪声"),
        ("08", "收束", "计算上单相萤石占优"),
    ]
    for i, (num, h, sub) in enumerate(items):
        col, row = i % 4, i // 4
        l = Inches(0.4 + col * 3.2)
        t = Inches(1.35 + row * 2.55)
        card(s, l, t, Inches(3.05), Inches(2.3), WHITE)
        nbox = s.shapes.add_textbox(l + Inches(0.16), t + Inches(0.22), Inches(2.7), Inches(0.4))
        add_text(nbox.text_frame, num, size=18, bold=True, color=TEAL, space_after=0)
        tbox = s.shapes.add_textbox(l + Inches(0.16), t + Inches(0.7), Inches(2.7), Inches(0.42))
        add_text(tbox.text_frame, h, size=20, bold=True, color=NAVY, space_after=0)
        sbox = s.shapes.add_textbox(l + Inches(0.16), t + Inches(1.22), Inches(2.7), Inches(0.8))
        add_text(sbox.text_frame, sub, size=13, color=MUTED, space_after=0)

    # 2 口径
    s = blank_slide(prs)
    title_box(s, "先把两条管线拆开", "铪酸盐不问 Ce、不问补偿 δ、不用烧结 kT 当门")
    kpi(s, Inches(0.4), Inches(1.22), Inches(4.05), Inches(1.15), "A2Hf2O7", "目标计量，O/M = 1.75", TEAL)
    kpi(s, Inches(4.65), Inches(1.22), Inches(4.05), Inches(1.15), "Fd-3m vs SQS", "同成分两种格子", NAVY)
    kpi(s, Inches(8.9), Inches(1.22), Inches(4.0), Inches(1.15), "0 K 焓", "不写回 XRD 标签", ACCENT)
    table_rows(
        s,
        Inches(0.4),
        Inches(2.6),
        Inches(12.5),
        Inches(0.55),
        ["", "萤石 HEO", "铪酸盐 A2Hf2O7"],
        [
            ["格子", "无序萤石 AO2 为目标", "焦绿石与萤石同计量竞争"],
            ["B 位", "Zr / Hf / Ce 可同时在 A 位", "B 锁 Hf"],
            ["过关", "Ce 锁 + μ_mix ≤ kT(1773 K)", "无 pass_gate，无 1773 K"],
            ["竞相", "补偿 δ 烧绿石样 / C 型", "不是双相；双相另算辞开"],
            ["实验", "已有 XRD hold-out", "本组目前无法补样"],
        ],
        [Inches(2.0), Inches(5.25), Inches(5.25)],
        size=14,
        header_size=14,
    )

    # 3 问句
    s = blank_slide(prs)
    title_box(s, "双相问的是什么", "不是同一公式上 |E_F − E_P| 靠近零")
    card_title_body(
        s,
        Inches(0.4),
        Inches(1.25),
        Inches(6.2),
        Inches(5.4),
        "实验图像（Fan 等 JMST）",
        [
            "高熵稀土铪酸盐可出现焦绿石 + 萤石共存",
            "文献经验：r = r̄_A(CN8)/r_Hf(CN6) ∈ [1.4, 1.5] 且 δ_r > 5%",
            "片子两根纤维：",
            "  (YHoErYbLu)2Hf2O7 → 单萤石",
            "  (LaSmGdYLu)2Hf2O7 → 宣称 P+F",
            "物理图像：大半径 RE 更想焦绿石，小半径 RE 更想萤石",
            "所以真正的竞争是成分劈开，不是同一套 A 位换格子",
        ],
        fill=WHITE,
    )
    card_title_body(
        s,
        Inches(6.85),
        Inches(1.25),
        Inches(6.05),
        Inches(2.55),
        "同计量 ΔE（梯子）",
        [
            "ΔE = E(无序萤石) − E(Fd-3m 焦绿石)",
            "正值 = 焦绿石更低",
            "近简并 ≠ 实验双相",
        ],
        fill=WHITE,
        title_color=TEAL,
    )
    card_title_body(
        s,
        Inches(6.85),
        Inches(4.0),
        Inches(6.05),
        Inches(2.65),
        "辞开焓 ΔE_PF（双相）",
        [
            "ΔE_PF = min(E_F, E_P) − [x E_P(大端) + (1−x) E_F(小端)]",
            "正值 = 单相更高，有拆成 P+F 的焓驱动力",
            "两边都保持 A2Hf2O7，O/M = 1.75",
        ],
        fill=WHITE,
        title_color=ACCENT,
    )

    # 4 搜索空间
    s = blank_slide(prs)
    title_box(s, "搜索空间：10 元 A 位，C(10,5) = 252", "Shannon CN=8；B = Hf CN=6；描述符全表，不定切")
    kpi(s, Inches(0.4), Inches(1.22), Inches(3.05), Inches(1.15), "252", "等摩尔五元", TEAL)
    kpi(s, Inches(3.55), Inches(1.22), Inches(3.05), Inches(1.15), "1.401–1.504", "r = r̄_A / r_Hf", NAVY)
    kpi(s, Inches(6.7), Inches(1.22), Inches(3.05), Inches(1.15), "1.14–6.81%", "A 位 δ_r", GOLD)
    kpi(s, Inches(9.85), Inches(1.22), Inches(3.05), Inches(1.15), "123 / 103", "Fan 盒 / Subramanian P", MUTED)
    card_title_body(
        s,
        Inches(0.4),
        Inches(2.55),
        Inches(6.2),
        Inches(4.1),
        "池与半径",
        [
            "A 池：Y, La, Sm, Gd, Dy, Ho, Er, Tm, Yb, Lu",
            "无 Nd / Eu / Pr（JSON 无 CN8），接不到 Fan 的 r≈1.54 纯焦绿石端元",
            "r 全库几乎都落在 Fan 的 1.4–1.5 窗里，半径比切不动",
            "Subramanian 经验窗 r≥1.46：103 / 252",
            "δ_r、Γ_M 只在 A 位等摩尔上算，B 不进无序",
        ],
        fill=WHITE,
    )
    card_title_body(
        s,
        Inches(6.85),
        Inches(2.55),
        Inches(6.05),
        Inches(4.1),
        "Fan 盒在本库的真实含义",
        [
            "Fan 盒：r∈[1.4,1.5] 且 δ_r>5% → 123 条",
            "123 / 123 都含 La（P(La|盒)=1）",
            "盒外含 La 只有约 2%",
            "所以「在 Fan 盒」≈「A 位有 La」",
            "不能把 has_La 当成双相分类器去筛 252",
        ],
        fill=WHITE,
        title_color=ACCENT,
    )

    # 5 方法 F vs P
    s = blank_slide(prs)
    title_box(s, "同计量能量怎么算", "SQS 400 次打乱 + MACE-MPA-0 全胞弛豫，不锁立方")
    card_title_body(
        s,
        Inches(0.4),
        Inches(1.22),
        Inches(6.2),
        Inches(5.45),
        "焦绿石 Fd-3m",
        [
            "origin 1：A 16c (1/8,1/8,1/8)，B 16d (5/8,5/8,5/8)",
            "O 48f x=0.330，O′ 8b；x≈0.42 会与本 origin 重叠",
            "原胞 × det=5 → 20 A + 20 Hf + 70 O（110 原子）",
            "A 位五元 SQS，B 全是 Hf",
            "dmin < 1.6 Å 直接报错，不进能量表",
        ],
        fill=WHITE,
    )
    card_title_body(
        s,
        Inches(6.85),
        Inches(1.22),
        Inches(6.05),
        Inches(5.45),
        "无序萤石",
        [
            "常规萤石 5×2×1 → 40 阳离子",
            "A:B = 1:1，A 位五元等摩尔，Hf 占一半阳离子",
            "δ = 0.25 空位（O/M=1.75），最远空位放置",
            "ΔE = E_F − E_P，单位 meV / 阳离子",
            "梯子沿 δ_r 取 20 条，两根片子强制 hold-out",
            "不铺 Fan 盒 123 条；不用 1773 K",
        ],
        fill=WHITE,
        title_color=TEAL,
    )

    # 6 片子
    s = blank_slide(prs)
    title_box(s, "片子两根纤维：同计量 ΔE 与 Fan 赋值相反", "若把近零当成双相，LaSmGdYLu 更不该是双相")
    kpi(s, Inches(0.4), Inches(1.22), Inches(6.2), Inches(1.2), "−54 meV", "(YHoErYbLu)2Hf2O7  萤石更低", TEAL)
    kpi(s, Inches(6.85), Inches(1.22), Inches(6.05), Inches(1.2), "−195 meV", "(LaSmGdYLu)2Hf2O7  萤石更低更多", ACCENT)
    table_rows(
        s,
        Inches(0.4),
        Inches(2.65),
        Inches(12.5),
        Inches(0.52),
        ["纤维", "r", "δ_r", "Fan 盒", "片子赋值", "ΔE(F−P)", "同计量谁低"],
        [
            ["YHoErYbLu", "1.408", "1.65%", "否", "单萤石", "−54", "萤石"],
            ["LaSmGdYLu", "1.490", "5.82%", "是", "P+F", "−195", "萤石（更稳）"],
        ],
        [
            Inches(2.2),
            Inches(1.4),
            Inches(1.4),
            Inches(1.4),
            Inches(1.6),
            Inches(1.8),
            Inches(2.2),
        ],
        size=14,
        header_size=13,
    )
    bullets(
        s,
        Inches(0.55),
        Inches(4.4),
        Inches(12.2),
        Inches(2.2),
        [
            "YHoErYbLu：r 小、无序低，萤石略低，与单萤石片子不冲突。",
            "LaSmGdYLu：在 Fan 盒里，但同计量萤石低 195 meV，近简并假说直接反了。",
            "同格子换结构回答不了「会不会劈成两套成分」。",
        ],
        size=16,
    )

    # 7 梯子 KPI
    s = blank_slide(prs)
    title_box(s, "δ_r 梯子：20 / 20 算完", "18 条萤石更低；中位 ΔE = −135 meV / 阳离子")
    kpi(s, Inches(0.4), Inches(1.22), Inches(3.05), Inches(1.15), "18 / 20", "萤石更低", TEAL)
    kpi(s, Inches(3.55), Inches(1.22), Inches(3.05), Inches(1.15), "2 / 20", "焦绿石略低", GOLD)
    kpi(s, Inches(6.7), Inches(1.22), Inches(3.05), Inches(1.15), "0.21", "ΔE vs δ_r Spearman", MUTED)
    kpi(s, Inches(9.85), Inches(1.22), Inches(3.05), Inches(1.15), "0.52", "Fan 盒 |ΔE| MW p", MUTED)
    card_title_body(
        s,
        Inches(0.4),
        Inches(2.55),
        Inches(6.2),
        Inches(4.1),
        "焦绿石略低的两条",
        [
            "SmDyHoErYb  +11 meV（不在 Fan 盒，无 La）",
            "LaSmTmYbLu  +22 meV（Fan 盒，δ_r 最大 6.81%）",
            "|ΔE|≤50 meV 还有 LaSmGdHoEr、YLaHoYbLu",
            "近简并四条里 Fan / 非 Fan 都有，构不成分类",
        ],
        fill=WHITE,
        title_color=GOLD,
    )
    card_title_body(
        s,
        Inches(6.85),
        Inches(2.55),
        Inches(6.05),
        Inches(4.1),
        "和描述符对不上",
        [
            "ΔE vs r  Spearman = 0.06",
            "ΔE vs δ_r Spearman = 0.21（p=0.38）",
            "Fan 盒内中位 ΔE −95，盒外 −152，都是萤石赢",
            "|ΔE| 对 Fan / has_La / Γ_M 均 p>0.3",
            "has_Yb vs |ΔE| ρ=−0.35，p=0.13，可能是 MACE 偏差",
            "因此不补 Fan 盒 123 条 GPU",
        ],
        fill=WHITE,
        title_color=ACCENT,
    )

    # 8 梯子表
    s = blank_slide(prs)
    title_box(s, "梯子全表 ΔE(F−P)（meV / 阳离子）", "按 δ_r 从低到高；正值 = 焦绿石更低；两根 hold-out 标 *")
    table_rows(
        s,
        Inches(0.35),
        Inches(1.18),
        Inches(12.6),
        Inches(0.25),
        ["组分", "r", "δ_r%", "Fan", "ΔE", "谁低"],
        [
            ["YDyHoErTm", "1.425", "1.14", "", "−168", "萤石"],
            ["YHoErYbLu *", "1.408", "1.65", "", "−54", "萤石"],
            ["YDyHoTmLu", "1.417", "1.82", "", "−237", "萤石"],
            ["YSmGdDyHo", "1.463", "2.32", "", "−137", "萤石"],
            ["YSmGdDyEr", "1.460", "2.56", "", "−132", "萤石"],
            ["YGdDyYbLu", "1.426", "2.76", "", "−215", "萤石"],
            ["SmDyHoErYb", "1.439", "3.10", "", "+11", "焦绿石"],
            ["SmDyErTmYb", "1.434", "3.31", "", "−69", "萤石"],
            ["YSmGdErLu", "1.446", "3.51", "", "−236", "萤石"],
            ["SmGdHoTmLu", "1.442", "3.67", "", "−190", "萤石"],
            ["LaSmGdHoEr", "1.496", "5.25", "Fan", "−22", "萤石"],
            ["YLaSmDyTm", "1.487", "5.59", "Fan", "−90", "萤石"],
            ["LaSmDyErTm", "1.483", "5.81", "Fan", "−201", "萤石"],
            ["LaSmGdYLu *", "1.490", "5.82", "Fan", "−195", "萤石"],
            ["YLaGdErYb", "1.471", "5.94", "Fan", "−100", "萤石"],
            ["YLaSmErYb", "1.478", "6.06", "Fan", "−254", "萤石"],
            ["YLaHoErLu", "1.458", "6.20", "Fan", "−153", "萤石"],
            ["YLaHoTmLu", "1.455", "6.32", "Fan", "−75", "萤石"],
            ["YLaHoYbLu", "1.452", "6.44", "Fan", "−48", "萤石"],
            ["LaSmTmYbLu", "1.463", "6.81", "Fan", "+22", "焦绿石"],
        ],
        [Inches(2.7), Inches(1.5), Inches(1.5), Inches(1.4), Inches(1.6), Inches(2.0)],
        size=11,
        header_size=12,
    )

    # 9 梯子图
    s = blank_slide(prs)
    title_box(s, "代表点：ΔE 不随 δ_r 走向简并", "含两根片子、两条焦绿石略低、文献萤石 DyHoErTmLu")
    cats = [
        "YDyHoErTm",
        "YHoErYbLu",
        "DyHoErTmLu",
        "SmDyHoErYb",
        "LaSmGdHoEr",
        "LaSmGdYLu",
        "YLaHoYbLu",
        "LaSmTmYbLu",
    ]
    vals = [-168, -54, -211, 11, -22, -195, -48, 22]
    add_bars(
        s,
        Inches(0.35),
        Inches(1.2),
        Inches(12.6),
        Inches(4.55),
        cats,
        vals,
        "ΔE(F−P) meV",
        TEAL,
        horizontal=False,
    )
    tb = s.shapes.add_textbox(Inches(0.45), Inches(5.85), Inches(12.4), Inches(0.9))
    tf = tb.text_frame
    tf.word_wrap = True
    add_text(
        tf,
        "DyHoErTmLu 不在原 20 点梯子上，辞开计算时补了一对：ΔE = −211 meV，萤石更低，与文献单萤石一致。",
        size=14,
        color=MUTED,
        space_after=0,
    )

    # 10 文献对照
    s = blank_slide(prs)
    title_box(s, "和公开实验能对上的，只有「单萤石」这一端", "本组无新 XRD；Nd/Eu 不在池内，接不到 Fan 的纯焦绿石端元")
    table_rows(
        s,
        Inches(0.4),
        Inches(1.22),
        Inches(12.5),
        Inches(0.5),
        ["来源", "组分", "实验", "本库 r / δ_r", "Fan 盒", "本计算"],
        [
            ["片子", "YHoErYbLu", "单萤石", "1.408 / 1.65%", "否", "F 低 54 meV；辞开 −153"],
            ["片子", "LaSmGdYLu", "P+F", "1.490 / 5.82%", "是", "F 低 195；辞开 −25"],
            ["Cong 等", "YGdDyErYb", "单萤石", "1.433 / 2.24%", "否", "描述符：不在 Fan 盒"],
            ["Liu 等", "DyHoErTmLu", "单萤石", "1.413 / 1.71%", "否", "F 低 211；辞开 −252"],
            ["Fan P3", "(LaNdSmEuGd)2Hf2O7", "单焦绿石", "r≈1.54", "池外", "缺 Nd/Eu，未算"],
        ],
        [
            Inches(1.5),
            Inches(2.5),
            Inches(1.5),
            Inches(2.2),
            Inches(1.1),
            Inches(3.7),
        ],
        size=13,
        header_size=12,
    )
    bullets(
        s,
        Inches(0.55),
        Inches(4.4),
        Inches(12.2),
        Inches(2.3),
        [
            "低无序、无 La 的文献萤石：计算一致偏向单萤石，辞开焓也大幅为负。",
            "片子宣称的 P+F 纤维，同计量和辞开焓都偏向单相萤石——这是本管线与 Fan 图的主要张力。",
            "张力不能靠补 Fan 盒 123 条同计量 ΔE 来消掉，因为问句本身不是同格子近简并。",
        ],
        size=16,
    )

    # 11 辞开方法
    s = blank_slide(prs)
    title_box(s, "辞开焓：大端焦绿石 + 小端萤石", "无新实验；劈开规则写死，不靠 XRD 标定")
    card_title_body(
        s,
        Inches(0.4),
        Inches(1.22),
        Inches(6.2),
        Inches(5.45),
        "规则",
        [
            "A 位按 Shannon CN=8 从大到小排",
            "两种劈法：2 大+3 小，以及 3 大+2 小",
            "大端建 Fd-3m，小端建无序萤石",
            "x = n_大 / 5，两边都是 A2Hf2O7",
            "3 元胞：12 A + 12 Hf + 42 O",
            "2 元胞：与五元相同的 20 A 配方",
            "每条总成分取 max(两种劈法) 作倾向",
        ],
        fill=WHITE,
    )
    card_title_body(
        s,
        Inches(6.85),
        Inches(1.22),
        Inches(6.05),
        Inches(5.45),
        "短队列 9 条",
        [
            "双峰：LaSmGdYLu、LaSmTmYbLu、YLaHoYbLu、YLaSmErYb",
            "含 La 但小端不够尖：LaSmGdHoEr",
            "负对照：YHoErYbLu、YDyHoErTm、DyHoErTmLu",
            "无 La 近简并：SmDyHoErYb",
            "47 胞：16 个五元命中梯子缓存",
            "新跑 DyHoErTmLu 一对 + 29 碎片",
            "不用 kT，不把 C 型 + HfO2 当 P+F",
        ],
        fill=WHITE,
        title_color=TEAL,
    )

    # 12 辞开图
    s = blank_slide(prs)
    title_box(s, "每条总成分的最佳 ΔE_PF", "正值 = 混合物更低；只有两条弱正，量级与 SQS / 胞尺寸噪声相当")
    kpi(s, Inches(0.4), Inches(1.18), Inches(3.05), Inches(1.05), "2 / 18", "劈法 ΔE_PF > 0", GOLD)
    kpi(s, Inches(3.55), Inches(1.18), Inches(3.05), Inches(1.05), "+34", "最大（SmDyHoErYb）", ACCENT)
    kpi(s, Inches(6.7), Inches(1.18), Inches(3.05), Inches(1.05), "−346", "最低无序对照", TEAL)
    kpi(s, Inches(9.85), Inches(1.18), Inches(3.05), Inches(1.05), "−25", "片子 P+F 纤维", MUTED)
    add_bars(
        s,
        Inches(0.3),
        Inches(2.35),
        Inches(12.7),
        Inches(4.35),
        [
            "SmDyHoErYb",
            "YLaHoYbLu",
            "LaSmGdHoEr",
            "LaSmTmYbLu",
            "LaSmGdYLu",
            "YLaSmErYb",
            "YHoErYbLu",
            "DyHoErTmLu",
            "YDyHoErTm",
        ],
        [34, 24, -20, -23, -25, -70, -153, -252, -346],
        "最佳 ΔE_PF meV",
        TEAL,
        horizontal=True,
    )

    # 13 辞开全表
    s = blank_slide(prs)
    title_box(s, "18 条劈法明细", "ΔE_PF 单位 meV / 阳离子；绿意仅作标记，不是过关")
    table_rows(
        s,
        Inches(0.3),
        Inches(1.15),
        Inches(12.7),
        Inches(0.27),
        ["总成分", "劈法", "大端 P", "小端 F", "ΔE_PF", "含 La"],
        [
            ["YHoErYbLu", "2+3", "Y-Ho", "Er-Yb-Lu", "−312", ""],
            ["YHoErYbLu", "3+2", "Y-Ho-Er", "Yb-Lu", "−153", ""],
            ["LaSmGdYLu", "2+3", "La-Sm", "Y-Gd-Lu", "−25", "La"],
            ["LaSmGdYLu", "3+2", "La-Sm-Gd", "Y-Lu", "−67", "La"],
            ["YLaHoYbLu", "2+3", "Y-La", "Ho-Yb-Lu", "−74", "La"],
            ["YLaHoYbLu", "3+2", "Y-La-Ho", "Yb-Lu", "+24", "La"],
            ["YLaSmErYb", "2+3", "La-Sm", "Y-Er-Yb", "−70", "La"],
            ["YLaSmErYb", "3+2", "Y-La-Sm", "Er-Yb", "−89", "La"],
            ["LaSmGdHoEr", "2+3", "La-Sm", "Gd-Ho-Er", "−20", "La"],
            ["LaSmGdHoEr", "3+2", "La-Sm-Gd", "Ho-Er", "−60", "La"],
            ["YDyHoErTm", "2+3", "Y-Dy", "Ho-Er-Tm", "−346", ""],
            ["YDyHoErTm", "3+2", "Y-Dy-Ho", "Er-Tm", "−442", ""],
            ["DyHoErTmLu", "2+3", "Dy-Ho", "Er-Tm-Lu", "−252", ""],
            ["DyHoErTmLu", "3+2", "Dy-Ho-Er", "Tm-Lu", "−382", ""],
            ["SmDyHoErYb", "2+3", "Sm-Dy", "Ho-Er-Yb", "−57", ""],
            ["SmDyHoErYb", "3+2", "Sm-Dy-Ho", "Er-Yb", "+34", ""],
            ["LaSmTmYbLu", "2+3", "La-Sm", "Tm-Yb-Lu", "−61", "La"],
            ["LaSmTmYbLu", "3+2", "La-Sm-Tm", "Yb-Lu", "−23", "La"],
        ],
        [
            Inches(2.35),
            Inches(1.15),
            Inches(2.35),
            Inches(2.35),
            Inches(1.5),
            Inches(1.15),
        ],
        size=11,
        header_size=12,
    )

    # 14 分析
    s = blank_slide(prs)
    title_box(s, "分析：对照按预期，双相驱动力很弱", "能站得住的是「低无序不拆」；不能把 +24 / +34 写成实验双相")
    card_title_body(
        s,
        Inches(0.4),
        Inches(1.22),
        Inches(4.05),
        Inches(5.45),
        "负对照成立",
        [
            "YDyHoErTm：δ_r 最低，辞开 −346 / −442",
            "DyHoErTmLu：文献萤石，−252 / −382",
            "YHoErYbLu：片子萤石，−312 / −153",
            "三者焓上都不该出 P+F",
            "这是本轮最干净的结论",
        ],
        fill=WHITE,
        title_color=GREEN,
    )
    card_title_body(
        s,
        Inches(4.65),
        Inches(1.22),
        Inches(4.05),
        Inches(5.45),
        "含 La 双峰也不拆",
        [
            "LaSmGdYLu（片子 P+F）−25 / −67",
            "LaSmTmYbLu（δ_r 最大）−61 / −23",
            "LaSmGdHoEr −20 / −60",
            "YLaSmErYb −70 / −89",
            "单相萤石仍更低一截",
        ],
        fill=WHITE,
        title_color=TEAL,
    )
    card_title_body(
        s,
        Inches(8.9),
        Inches(1.22),
        Inches(4.0),
        Inches(5.45),
        "两条弱正要打折",
        [
            "SmDyHoErYb 3+2：+34",
            "YLaHoYbLu 3+2：+24",
            "与 SQS / 24 vs 40 阳离子噪声同量级",
            "小端含 Yb 时 F 能量偏高 ~1 eV，属已知 MACE 偏差，会压低 ΔE_PF",
            "因此弱正既不是分类器，也不是强驱动力",
        ],
        fill=WHITE,
        title_color=ACCENT,
    )

    # 15 能写不能写
    s = blank_slide(prs)
    title_box(s, "组会上可以怎么说", "无新实验，就把话停在焓，不要停在相图")
    card_title_body(
        s,
        Inches(0.4),
        Inches(1.22),
        Inches(6.2),
        Inches(5.45),
        "可以写进结论",
        [
            "本 10 元池的 A2Hf2O7 五元，同计量以无序萤石占优（梯子 18/20）",
            "Fan 半径窗切不动本库；Fan 盒在本库等价于含 La",
            "同计量 ΔE 不随 δ_r / r 单调，不能当 P+F 分类器",
            "按半径劈开后，低无序组成强烈倾向单相",
            "片子 P+F 纤维在 0 K 焓上仍偏向单萤石",
        ],
        fill=WHITE,
        title_color=GREEN,
    )
    card_title_body(
        s,
        Inches(6.85),
        Inches(1.22),
        Inches(6.05),
        Inches(5.45),
        "现在还不能说",
        [
            "不能说算出了实验双相名单",
            "不能用 1773 K 或 |ΔE|≤50 过关",
            "不能把 C 型 + HfO2 叫双向",
            "不能把 Fan 123 条铺完当成下一步必须",
            "缺 Nd/Eu 时不能讨论 r≈1.54 纯焦绿石端",
            "0 K 焓没有 TΔS，烧结相图仍要实验",
        ],
        fill=WHITE,
        title_color=ACCENT,
    )

    # 16 收束
    s = blank_slide(prs)
    title_box(s, "一页收束", "铪酸盐管线目前停在这里")
    kpi(s, Inches(0.4), Inches(1.22), Inches(3.05), Inches(1.15), "252", "描述符", TEAL)
    kpi(s, Inches(3.55), Inches(1.22), Inches(3.05), Inches(1.15), "21", "F vs P 能量", NAVY)
    kpi(s, Inches(6.7), Inches(1.22), Inches(3.05), Inches(1.15), "18", "辞开劈法", GOLD)
    kpi(s, Inches(9.85), Inches(1.22), Inches(3.05), Inches(1.15), "萤石", "本库焓优势相", GREEN)
    bullets(
        s,
        Inches(0.55),
        Inches(2.6),
        Inches(12.2),
        Inches(4.2),
        [
            "描述符层：r 太窄，Fan 盒不能当筛选门；真正拉开的是有没有 La，不是双相本身。",
            "同计量层：绝大多数五元萤石更低；两根片子里「宣称双相」的那根萤石优势更大。",
            "辞开层：低无序对照明确不拆；含 La 双峰也多为弱负；仅两条 +20–30 meV 的弱正。",
            "与 Fan 图的差别，更像是「同格子近简并」和「成分劈开」不是同一个物理量。",
            "无新 XRD 的前提下，下一步若要做，只加 Shannon 表扩 Nd/Eu 端元，或换第二势交叉检验，而不是铺 123 条同计量 ΔE。",
        ],
        size=16,
    )

    prs.save(str(OUT))
    print(OUT)


if __name__ == "__main__":
    make()
