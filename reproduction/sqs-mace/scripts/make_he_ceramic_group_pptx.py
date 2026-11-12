"""生成组会 PPT（``docs/萤石HEO_组会_当前流程.pptx``）。叙事对齐当前 canvas，改本文件不要手改 pptx。"""

from __future__ import annotations

import sys
from pathlib import Path

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from make_he_ceramic_pptx import (  # noqa: E402
    ACCENT,
    CARD,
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

OUT = ROOT / "docs" / "萤石HEO_组会_当前流程.pptx"
FOOT = "组会  ·  萤石 HEO 当前流程  ·  硬门后倒序 SD  ·  δ=0.20 有序/分相（全胞 MACE）"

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
            x + Inches(0.06), top + Inches(0.06), w - Inches(0.08), row_h - Inches(0.08)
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
                x + Inches(0.06), y + Inches(0.05), w - Inches(0.08), row_h - Inches(0.06)
            )
            add_text(tb.text_frame, cell, size=size, color=INK, space_after=0)
            x += w


def kpi(slide, left, top, width, height, value, label, value_color=NAVY):
    card(slide, left, top, width, height, WHITE)
    vb = slide.shapes.add_textbox(left + Inches(0.12), top + Inches(0.16), width - Inches(0.2), Inches(0.5))
    add_text(vb.text_frame, value, size=22, bold=True, color=value_color, space_after=0)
    lb = slide.shapes.add_textbox(left + Inches(0.12), top + Inches(0.68), width - Inches(0.2), Inches(0.42))
    add_text(lb.text_frame, label, size=12, color=MUTED, space_after=0)


def add_clustered_bars(slide, left, top, width, height, categories, series_list, colors):
    data = CategoryChartData()
    data.categories = list(categories)
    for name, vals in series_list:
        data.add_series(name, vals)
    chart = slide.shapes.add_chart(
        XL_CHART_TYPE.COLUMN_CLUSTERED, left, top, width, height, data
    ).chart
    chart.has_legend = True
    chart.legend.include_in_layout = False
    chart.legend.position = XL_LEGEND_POSITION.BOTTOM
    chart.has_title = False
    for i, ser in enumerate(chart.series):
        ser.format.fill.solid()
        ser.format.fill.fore_color.rgb = colors[i % len(colors)]
        ser.format.line.fill.background()
        ser.has_data_labels = True
        ser.data_labels.font.size = Pt(9)
        ser.data_labels.font.bold = True
        ser.data_labels.font.color.rgb = INK
        ser.data_labels.number_format = "0"
    plot = chart.plots[0]
    plot.gap_width = 80
    va = chart.value_axis
    va.has_major_gridlines = True
    va.major_gridlines.format.line.color.rgb = RGBColor(0xD0, 0xD7, 0xDE)
    ca = chart.category_axis
    ca.tick_labels.font.size = Pt(11)
    ca.tick_labels.font.color.rgb = INK
    va.tick_labels.font.size = Pt(10)
    va.tick_labels.font.color.rgb = MUTED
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
    add_text(tb.text_frame, "组会汇报  ·  对齐当前 canvas", size=16, color=PALE_TEAL, space_after=0)
    tb = s.shapes.add_textbox(Inches(0.7), Inches(1.6), Inches(11.8), Inches(1.35))
    add_text(
        tb.text_frame,
        "萤石 HEO：硬门后倒序 SD，\n问有序 / 分相",
        size=32,
        bold=True,
        color=WHITE,
        space_after=0,
    )
    tb = s.shapes.add_textbox(Inches(0.7), Inches(3.15), Inches(11.8), Inches(0.45))
    add_text(
        tb.text_frame,
        "(ZrHfCe + RE)O2-d   ·   等摩尔五元   ·   无 Score0   ·   全胞 MACE-MPA-0",
        size=18,
        color=PALE_TEAL,
        space_after=0,
    )
    tb = s.shapes.add_textbox(Inches(0.7), Inches(4.0), Inches(11.8), Inches(2.0))
    tf = tb.text_frame
    tf.word_wrap = True
    add_text(tf, "目标格子是萤石。过门后按半径 SD 从小到大排。", size=18, color=WHITE, space_after=8)
    add_para(tf, "结构层只问：δ=0.20 无序萤石会不会有序成烧绿石 / δ，会不会拆成萤石固溶 + C 型 RE2O3。", size=18, color=PALE_TEAL)
    add_para(tf, "0 K 检查不写回成分名次。含 Yb 的焓不进名次。", size=18, color=PALE_TEAL)

    # 1 toc
    s = blank_slide(prs)
    title_box(s, "今天讲什么", "按 canvas 读图顺序：口径 → 门与倒序 → 结构问句 → 本轮数字 → 边界")
    items = [
        ("01", "口径", "萤石是目标；无 Score0；VEC 不进门"),
        ("02", "搜索空间", "XRD 圈 45 条，不是硬门"),
        ("03", "三步流程", "硬门 · 倒序 SD · 有序/分相"),
        ("04", "为何倒序", "立方窗口喜欢中小 RE"),
        ("05", "队首十名", "YYb 是地板，HoTm 是新队首"),
        ("06", "怎么算 ΔE", "同一萤石胞；全胞弛豫"),
        ("07", "本轮结果", "8 条、33 胞；HoTm / DyEr / YEr"),
        ("08", "氧·竞相·Yb", "钉 δ=0.20；旧竞相只诊断"),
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
    title_box(s, "先说口径", "和旧 Score0 / 锁价抽氧 / 萤石对打 C 型 不是同一套")
    kpi(s, Inches(0.4), Inches(1.22), Inches(3.05), Inches(1.2), "32 / 45", "过硬门", GREEN)
    kpi(s, Inches(3.55), Inches(1.22), Inches(3.05), Inches(1.2), "0.0875 Å", "SD 地板（YYb）", TEAL)
    kpi(s, Inches(6.7), Inches(1.22), Inches(3.05), Inches(1.2), "8 → 33", "队列成分 → MACE 胞", NAVY)
    kpi(s, Inches(9.85), Inches(1.22), Inches(3.05), Inches(1.2), "0 K", "有序/分相，不是成分门", ACCENT)
    card_title_body(
        s,
        Inches(0.4),
        Inches(2.6),
        Inches(4.05),
        Inches(4.05),
        "做",
        [
            "硬门 + 单一排序量 radius_SD_A",
            "XRD 只标定窗，不给配方打分",
            "过门后 SD 升序（中小 RE 在前）",
            "δ=0.20 全胞问有序 / 分相",
            "萤石是目标格子，不是跟 C 型竞选",
        ],
        fill=WHITE,
        title_color=GREEN,
    )
    card_title_body(
        s,
        Inches(4.65),
        Inches(2.6),
        Inches(4.05),
        Inches(4.05),
        "不做",
        [
            "没有加权总分 Score0",
            "VEC / 冻住价 δ_O 不进门",
            "不用 JSON 价钉死竞相 δ",
            "Yb 焓不当定量、不进名次",
            "0 K ΔE 不写回成分名次",
        ],
        fill=WHITE,
        title_color=ACCENT,
    )
    card_title_body(
        s,
        Inches(8.9),
        Inches(2.6),
        Inches(4.0),
        Inches(4.05),
        "还不是",
        [
            "不是 G(T) / CALPHAD",
            "不是凸包",
            "不是电中性锁价",
            "不是 Troparevsky 逐对窗",
            "不是静水压旧竞相 SQS",
        ],
        fill=WHITE,
        title_color=MUTED,
    )

    # 3 search space
    s = blank_slide(prs)
    title_box(s, "搜索空间：XRD 圈地盘，不是一道门", "日常只枚举这 45 条；骨架不是描述符搜出来的")
    card_title_body(
        s,
        Inches(0.4),
        Inches(1.25),
        Inches(6.35),
        Inches(5.4),
        "必须含 {Zr, Hf, Ce}，再从 10 个 RE 取 2 个",
        [
            "RE 池：Y, La, Sm, Gd, Dy, Ho, Er, Tm, Yb, Lu",
            "C(10,2) = 45 条等摩尔五元",
            "CN = 8（萤石阳离子配位）",
            "实验标签只贴 exp_label",
            "n=5 单相名单：只标定 SD 下限和 Pitike 上沿",
            "n=6 名单不进枚举、不标定窗",
            "盆地 = 问题定义，不是 pass/fail",
        ],
        fill=WHITE,
    )
    card_title_body(
        s,
        Inches(6.95),
        Inches(1.25),
        Inches(5.95),
        Inches(2.5),
        "四条 n=5 实验单相（全部含 Y）",
        [
            "YSm · YDy · YEr · YYb",
            "正是立方萤石窗口的中小 RE 经验",
            "不按标签给配方加分或减分",
        ],
        fill=WHITE,
        title_color=GREEN,
    )
    card_title_body(
        s,
        Inches(6.95),
        Inches(3.95),
        Inches(5.95),
        Inches(2.7),
        "读图顺序（canvas 提示）",
        [
            "45 条 → 无金红石 × SD≥YYb × Pitike 盒",
            "留下 32 条 → 过门后 SD 升序",
            "队首 8 条在 δ=0.20 全胞问有序/分相",
        ],
        fill=WHITE,
        title_color=TEAL,
    )

    # 4 three steps
    s = blank_slide(prs)
    title_box(s, "三步：门 → 倒序 → 结构问句", "RANK_COL 仍是 radius_SD_A，只倒了方向")
    steps = [
        (
            "1  硬门",
            "32 / 45 留下",
            [
                "无金红石前驱（这 45 条自动满足）",
                "SD ≥ 0.0875 Å（YYb 单相下限）",
                "μ ≤ 416.8、σ ≤ 167 meV（YEr 盒）",
                "XRD 标签只标定窗，盆地不是门",
            ],
        ),
        (
            "2  排序",
            "radius_SD_A 升序",
            [
                "过门后从小到大，小 SD 先走",
                "对应立方 YSZ 窗口的中小 RE",
                "队首 YYb 是地板，不是发现",
                "LaSm 仍过门，但排到第 32",
            ],
        ),
        (
            "3  结构检查",
            "δ = 0.20",
            [
                "同一萤石胞：SQS vs 烧绿石样 vs δ 样",
                "分相：0.6 E((ZrHfCe)O2) + 0.4 E(C-RE2O3)",
                "全胞弛豫，允许 t/m 从萤石格子长出",
                "不写回 pass_gate，不改名次",
            ],
        ),
    ]
    for i, (title, stat, lines) in enumerate(steps):
        l = Inches(0.4 + i * 4.25)
        card(s, l, Inches(1.25), Inches(4.05), Inches(5.4), WHITE)
        tb = s.shapes.add_textbox(l + Inches(0.18), Inches(1.4), Inches(3.7), Inches(0.38))
        add_text(tb.text_frame, title, size=18, bold=True, color=TEAL, space_after=0)
        tb = s.shapes.add_textbox(l + Inches(0.18), Inches(1.82), Inches(3.7), Inches(0.42))
        add_text(tb.text_frame, stat, size=20, bold=True, color=NAVY, space_after=0)
        body = s.shapes.add_textbox(l + Inches(0.18), Inches(2.4), Inches(3.7), Inches(3.9))
        tf = body.text_frame
        tf.word_wrap = True
        add_text(tf, "• " + lines[0], size=15, color=INK, space_after=10)
        for line in lines[1:]:
            add_para(tf, line, size=15, bullet=True, space_after=10)

    # 5 gate table
    s = blank_slide(prs)
    title_box(s, "硬门：是什么 / 不是什么", "VEC 已从门里拿掉；冻住价的 δ_O 只诊断")
    table_rows(
        s,
        Inches(0.4),
        Inches(1.22),
        Inches(12.5),
        Inches(0.68),
        ["层", "当前口径", "明确不是"],
        [
            ["半径窗", "SD ≥ 0.0875 Å（单相最小，YYb）", "文献 0.095 Å；Zhang「δ 越小越好」当门"],
            ["Pitike", "10 个二元 dH_pair 的 μ、σ 落在单相盒内", "Troparevsky 逐对窗；电中性锁价"],
            ["合取", "两项同时真（外加无金红石）", "加权总分；把搜索空间当成门"],
            ["排序", "过门后 radius_SD_A 升序（立方萤石窗口）", "Spiridigliozzi 大的在前；Zhang 当门"],
        ],
        [Inches(1.7), Inches(5.7), Inches(5.4)],
        size=14,
        header_size=14,
    )
    tb = s.shapes.add_textbox(Inches(0.5), Inches(4.2), Inches(12.3), Inches(2.45))
    tf = tb.text_frame
    tf.word_wrap = True
    add_text(tf, "这 45 条怎么被切开", size=16, bold=True, color=NAVY, space_after=8)
    add_para(tf, "过门 32  ·  只因 Pitike 4（LaLu / SmLu / YTm / DyLu）  ·  只因 SD 4（小半径含 Yb 盘）  ·  两项都不过 5", size=15)
    add_para(tf, "实验四条单相全部过门。YEr 贴在盒角上（μ=416.8、σ=167），用 ≤ 所以能过。", size=15)
    add_para(tf, "倒序只改过门后的排队，不改谁过门。", size=15, color=TEAL)

    # 6 why reverse
    s = blank_slide(prs)
    title_box(s, "为什么过门后要倒序", "硬门仍要 SD 够大；排队则贴着立方萤石窗口")
    card_title_body(
        s,
        Inches(0.4),
        Inches(1.25),
        Inches(6.35),
        Inches(5.4),
        "两段逻辑不要拧成一句",
        [
            "硬门：萤石经验要 SD 够大（相对 Hume–Rothery 反着）",
            "下限由实验单相最小 SD 标定：YYb = 0.0875 Å",
            "文献 0.095 Å 会切掉实验 YYb，只写诊断列",
            "过门之后：立方 YSZ 窗口喜欢中小 RE（Y、Dy、Yb）",
            "若仍按 SD 从大到小，大方 RE（La、Sm）会冲到队首",
            "那和实验四条全含 Y 是反着的",
            "所以 RANK_COL 不变，RANK_SD_ASCENDING = True",
        ],
        fill=WHITE,
    )
    card_title_body(
        s,
        Inches(6.95),
        Inches(1.25),
        Inches(5.95),
        Inches(5.4),
        "倒序的直接后果",
        [
            "队首变成贴着 SD 下限的中小 RE",
            "YYb #1 = 地板标定，不是新发现",
            "HoTm #2 = 本轮真正要盯的未测队首",
            "LaSm 仍过门，名次掉到 32",
            "不是把 Zhang「越小越好」当成硬门",
            "只是过门后先看立方窗口这一侧",
        ],
        fill=WHITE,
        title_color=ACCENT,
    )

    # 7 top 10
    s = blank_slide(prs)
    title_box(s, "过门后前十（SD 升序）", "黄点：含 Yb 不排焓；绿点：实验单相")
    table_rows(
        s,
        Inches(0.4),
        Inches(1.18),
        Inches(12.5),
        Inches(0.46),
        ["名次", "RE 对", "SD / Å", "XRD", "角色"],
        [
            ["1", "YYb", "0.0875", "单相", "地板标定；Yb 焓不定量"],
            ["2", "HoTm", "0.0881", "未测", "新队首（本轮结构问句）"],
            ["3", "DyYb", "0.0896", "未测", "含 Yb，不进名次"],
            ["4", "HoEr", "0.0900", "未测", "本轮结构问句"],
            ["5", "YEr", "0.0909", "单相", "Pitike 盒上沿 / 单相对照"],
            ["6", "DyTm", "0.0911", "未测", "本轮结构问句"],
            ["7", "DyEr", "0.0929", "未测", "本轮结构问句"],
            ["8", "YHo", "0.0932", "未测", "过门，尚未做结构问句"],
            ["9", "DyHo", "0.0950", "未测", "过门，尚未做结构问句"],
            ["10", "YDy", "0.0959", "单相", "实验四条之一；本轮未做"],
        ],
        [Inches(1.1), Inches(1.7), Inches(1.7), Inches(1.5), Inches(6.5)],
        size=13,
        header_size=13,
    )

    # 8 queue
    s = blank_slide(prs)
    title_box(s, "本轮 MACE 队列：8 条 → 33 胞", "头部未测 + AIMD 锚 YSm + 单相对照 YEr；不复用旧静水压 SQS")
    table_rows(
        s,
        Inches(0.4),
        Inches(1.2),
        Inches(12.5),
        Inches(0.52),
        ["#", "角色", "配方", "SD / Å", "可排焓"],
        [
            ["1", "队首 / 地板", "(ZrHfCeYYb)O2-d", "0.0875", "否（Yb）"],
            ["2", "未测低 SD", "(ZrHfCeHoTm)O2-d", "0.0881", "是"],
            ["3", "未测低 SD", "(ZrHfCeDyYb)O2-d", "0.0896", "否（Yb）"],
            ["4", "未测低 SD", "(ZrHfCeHoEr)O2-d", "0.0900", "是"],
            ["5", "未测低 SD", "(ZrHfCeDyTm)O2-d", "0.0911", "是"],
            ["6", "未测低 SD", "(ZrHfCeDyEr)O2-d", "0.0929", "是"],
            ["7", "AIMD 锚", "(ZrHfCeYSm)O2-d", "0.1099", "是（总表 rank 22）"],
            ["8", "单相对照", "(ZrHfCeYEr)O2-d", "0.0909", "是（总表 rank 5）"],
        ],
        [Inches(0.7), Inches(2.0), Inches(4.2), Inches(1.7), Inches(3.9)],
        size=13,
        header_size=13,
    )
    tb = s.shapes.add_textbox(Inches(0.5), Inches(5.7), Inches(12.3), Inches(0.95))
    tf = tb.text_frame
    tf.word_wrap = True
    add_text(
        tf,
        "YHo / DyHo / YDy 过门且 SD 仍在前十附近，但还没进本轮结构问句。下一轮优先补它们，而不是回头做 La 富队列。",
        size=15,
        color=INK,
        space_after=0,
    )

    # 9 how we compute
    s = blank_slide(prs)
    title_box(s, "结构问句怎么建", "钉在电荷补偿 δ=0.20（O/M=1.80）；同一萤石格子上比")
    card_title_body(
        s,
        Inches(0.4),
        Inches(1.22),
        Inches(4.05),
        Inches(5.4),
        "无序参考：萤石 SQS",
        [
            "20 阳离子萤石超胞",
            "阳离子 SQS 打乱",
            "空位按 δ=0.20 抽（4 个 O）",
            "这是「无序萤石固溶」的 0 K 代理",
        ],
        fill=WHITE,
    )
    card_title_body(
        s,
        Inches(4.65),
        Inches(1.22),
        Inches(4.05),
        Inches(5.4),
        "有序：两种装饰，不是理想大胞",
        [
            "烧绿石样：阳离子 A/B 分居，空位靠 Zr/Hf/Ce",
            "δ 样：阳离子仍 SQS，空位落到 C 型 16c 动机",
            "不是 160 阳离子的理想 A2B2O7",
            "问的是「会不会从无序滑向这些有序花样」",
        ],
        fill=WHITE,
        title_color=TEAL,
    )
    card_title_body(
        s,
        Inches(8.9),
        Inches(1.22),
        Inches(4.0),
        Inches(5.4),
        "分相：萤石固溶 + C 型 RE2O3",
        [
            "E_tie = 0.6 E((ZrHfCe)O2) + 0.4 E(C-RE2O3)",
            "对应 40% RE3+ 的电荷补偿化学计量",
            "Pitike 五二元 tie 只作旁路诊断",
            "La 的 GS 是 A 型不是 C 型，旁路要注明",
        ],
        fill=WHITE,
        title_color=ACCENT,
    )

    # 10 sign + relax
    s = blank_slide(prs)
    title_box(s, "ΔE 怎么读，格子怎么放", "正值 = 无序萤石更高 = 0 K 倾向离开无序萤石")
    table_rows(
        s,
        Inches(0.4),
        Inches(1.2),
        Inches(12.5),
        Inches(0.7),
        ["量", "定义", "正值含义", "负值含义"],
        [
            ["烧绿石 ΔE", "E(SQS) − E(烧绿石样)", "想有序成烧绿石花样", "无序比这种有序更低"],
            ["δ 样 ΔE", "E(SQS) − E(δ 样)", "想有序成 δ 花样", "无序比这种有序更低"],
            ["分相 ΔE", "E(SQS) − E(萤石固溶+C 型)", "想拆成固溶 + RE2O3", "无序固溶更低"],
        ],
        [Inches(2.0), Inches(3.7), Inches(3.5), Inches(3.3)],
        size=14,
        header_size=14,
    )
    bullets(
        s,
        Inches(0.5),
        Inches(3.55),
        Inches(12.3),
        Inches(3.1),
        [
            "单位 meV/阳离子。跨成分、跨 δ 不能直接比总能量（氧个数不同）。",
            "弛豫：FrechetCellFilter(hydrostatic_strain=False)。YSZ 的 CE 训练允许连续畸变，单斜/四方才能从萤石格子里长出来。",
            "不锁立方。不复用旧竞相的静水压 SQS 能量，避免两套自由度混比。",
            "势：MACE-MPA-0，matterchat_5080 CUDA。0 K 焓，不是 G(T)，不是烧结 pO2。",
        ],
        size=16,
    )

    # 11 results table
    s = blank_slide(prs)
    title_box(s, "本轮结果总表（δ=0.20，全胞）", "ΔE / meV·cation−1。含 Yb 行只诊断，不进名次")
    table_rows(
        s,
        Inches(0.35),
        Inches(1.18),
        Inches(12.6),
        Inches(0.52),
        ["RE 对", "角色", "烧绿石", "δ 样", "分相", "0 K 读法"],
        [
            ["YYb", "地板 / Yb", "−114.1", "−13.9", "−177.3", "Yb 焓，不进名次"],
            ["HoTm", "队首未测", "+117.1", "+52.2", "+107.8", "既想有序也想分相"],
            ["DyYb", "含 Yb", "+7.5", "+32.8", "−99.4", "Yb 焓，不进名次"],
            ["HoEr", "未测", "−64.1", "+25.6", "+10.2", "相对烧绿石样，无序更低"],
            ["DyTm", "未测", "+43.7", "+30.1", "+72.6", "分相压过有序"],
            ["DyEr", "未测", "−80.3", "−156.3", "+17.3", "相对两种有序，无序更低"],
            ["YSm", "AIMD 锚", "+45.9", "−28.0", "+71.2", "分相压过有序"],
            ["YEr", "单相对照", "+0.7", "−21.5", "+60.7", "烧绿石几乎打平；分相仍正"],
        ],
        [Inches(1.3), Inches(1.7), Inches(1.5), Inches(1.4), Inches(1.5), Inches(5.2)],
        size=13,
        header_size=13,
    )
    tb = s.shapes.add_textbox(Inches(0.45), Inches(5.65), Inches(12.4), Inches(1.0))
    add_text(
        tb.text_frame,
        "可排序 6 条里，没有任何一条「有序、分相全是负」——0 K 无序萤石从未同时赢下三种参照。",
        size=15,
        color=NAVY,
        space_after=0,
    )

    # 12 chart
    s = blank_slide(prs)
    title_box(s, "可排序 6 条：三种 ΔE", "正柱 = 0 K 倾向离开无序萤石；负柱 = 无序更低")
    add_clustered_bars(
        s,
        Inches(0.35),
        Inches(1.15),
        Inches(12.6),
        Inches(5.5),
        ["HoTm", "HoEr", "DyTm", "DyEr", "YSm", "YEr"],
        [
            ("烧绿石样", (117.1, -64.1, 43.7, -80.3, 45.9, 0.7)),
            ("δ 样", (52.2, 25.6, 30.1, -156.3, -28.0, -21.5)),
            ("分相（萤石固溶+C 型）", (107.8, 10.2, 72.6, 17.3, 71.2, 60.7)),
        ],
        [TEAL, ACCENT, NAVY],
    )

    # 13 HoTm
    s = blank_slide(prs)
    title_box(s, "队首 HoTm 不是「已经是萤石」", "未测 #1：0 K 无序萤石两边都不稳")
    kpi(s, Inches(0.4), Inches(1.22), Inches(4.05), Inches(1.25), "+117 meV", "烧绿石样 ΔE", ACCENT)
    kpi(s, Inches(4.65), Inches(1.22), Inches(4.05), Inches(1.25), "+52 meV", "δ 样 ΔE", ACCENT)
    kpi(s, Inches(8.9), Inches(1.22), Inches(4.0), Inches(1.25), "+108 meV", "分相 ΔE", ACCENT)
    card_title_body(
        s,
        Inches(0.4),
        Inches(2.65),
        Inches(6.35),
        Inches(4.0),
        "这意味着什么",
        [
            "SD 把它排到未测队首，只说明半径贴着立方窗口",
            "0 K 焓说：无序萤石既想滑向烧绿石花样，也想拆成萤石固溶 + C-Tm/Ho 氧化物",
            "不能把「倒序后的第一名」读成「最该去烧的萤石」",
            "下一步应问高温 / 烧结动力学，而不是把 +100 meV 当成分门砍掉",
        ],
        fill=WHITE,
        title_color=ACCENT,
    )
    card_title_body(
        s,
        Inches(6.95),
        Inches(2.65),
        Inches(5.95),
        Inches(4.0),
        "和实验单相对照",
        [
            "YEr（实验萤石）烧绿石 ΔE ≈ 0，分相仍 +61",
            "烧结能站住萤石、0 K 仍想往 C 型拆 —— 并不矛盾",
            "所以 HoTm 的大正 ΔE 是警告，不是否决票",
            "名次继续用 radius_SD_A，结构层只出诊断",
        ],
        fill=WHITE,
        title_color=TEAL,
    )

    # 14 anchors
    s = blank_slide(prs)
    title_box(s, "实验锚：YEr 与 YSm", "用来校准「0 K 正分相 ΔE 不等于烧不成萤石」")
    card_title_body(
        s,
        Inches(0.4),
        Inches(1.22),
        Inches(6.35),
        Inches(5.4),
        "YEr  单相对照  ·  rank 5  ·  Pitike 盒角",
        [
            "烧绿石 ΔE = +0.7  → 无序 vs 烧绿石样几乎打平",
            "δ 样 ΔE = −21.5  → 相对 δ 装饰，无序更低",
            "分相 ΔE = +60.7  → 0 K 仍想往 C 型拆",
            "XRD 单相萤石 + 0 K 正分相，是本流程的校准点",
            "说明：结构问句不能改写成新的成分门",
        ],
        fill=WHITE,
        title_color=GREEN,
    )
    card_title_body(
        s,
        Inches(6.95),
        Inches(1.22),
        Inches(5.95),
        Inches(5.4),
        "YSm  AIMD 锚  ·  总表 rank 22",
        [
            "烧绿石 ΔE = +45.9",
            "δ 样 ΔE = −28.0",
            "分相 ΔE = +71.2",
            "SD 更大（0.110 Å），排队靠后，但仍是实验单相",
            "AIMD 阳离子 MSD 已有，结构层与动力学锚对齐",
        ],
        fill=WHITE,
        title_color=TEAL,
    )

    # 15 DyEr / others
    s = blank_slide(prs)
    title_box(s, "未测盘里谁相对「更爱无序」", "DyEr 相对两种有序装饰最稳；HoEr 分相几乎打平")
    table_rows(
        s,
        Inches(0.4),
        Inches(1.2),
        Inches(12.5),
        Inches(0.7),
        ["RE 对", "相对有序", "相对分相", "组会一句话"],
        [
            ["DyEr", "烧绿石 −80，δ 样 −156", "+17（弱）", "本轮最接近「钉在无序萤石」"],
            ["HoEr", "烧绿石 −64，δ 样 +26", "+10（弱）", "分相几乎不驱动"],
            ["DyTm", "两种有序都为正", "+73", "分相警告强于 HoEr / DyEr"],
            ["HoTm", "两种有序都为正且大", "+108", "队首，但 0 K 两边都不稳"],
        ],
        [Inches(1.5), Inches(3.6), Inches(2.4), Inches(5.0)],
        size=14,
        header_size=14,
    )
    tb = s.shapes.add_textbox(Inches(0.5), Inches(4.3), Inches(12.3), Inches(2.3))
    tf = tb.text_frame
    tf.word_wrap = True
    add_text(tf, "怎么跟组里讲优先级", size=16, bold=True, color=NAVY, space_after=8)
    add_para(tf, "合成优先级仍按倒序 SD：HoTm 仍是未测第一，但实验设计要防有序/分相，而不是当纯萤石固溶去烧。", size=15)
    add_para(tf, "若只想先验证「无序萤石能不能在 0 K 站住」，DyEr / HoEr 比 HoTm 更干净。", size=15)
    add_para(tf, "YHo、DyHo、YDy 还没做结构问句，补完才能说前十的结构图像。", size=15)

    # 16 oxygen
    s = blank_slide(prs)
    title_box(s, "氧含量是独立变量", "本轮结构问句钉死 δ=0.20；不再用 5 个 δ 筛成分")
    table_rows(
        s,
        Inches(0.4),
        Inches(1.2),
        Inches(12.5),
        Inches(0.58),
        ["层", "钉在哪", "干什么", "不干什么"],
        [
            ["描述符 delta_O", "0.20（这 45 条都一样）", "JSON 整数价诊断", "不进门、不抽空位"],
            ["Pitike", "δ=0（连 RE 也建成 AO2）", "成对焓氧守恒", "不声称 YO2 稳定"],
            ["结构问句", "δ=0.20，O/M=1.80", "有序 / 分相", "不扫网格当成分门"],
            ["旧竞相网格", "0.00–0.50 五个点", "氧化学诊断", "不和本轮全胞能量混比"],
        ],
        [Inches(2.3), Inches(3.3), Inches(3.2), Inches(3.7)],
        size=14,
        header_size=14,
    )
    bullets(
        s,
        Inches(0.5),
        Inches(3.85),
        Inches(12.3),
        Inches(2.7),
        [
            "δ=0.20 对应 40% RE3+ 电荷补偿，借鉴 YSZ：先钉萤石格子和补偿空位，再问有序/分相。",
            "跨 δ 不能比总能量（氧个数不同）。要比就用 Φ = E/N_cat − (O/M) μ_O，那是旧竞相的事。",
            "δ、delta_O、delta_r_pct 不是同一个 δ。组会上被问到先把这三个拆开。",
        ],
        size=16,
    )

    # 17 old compete
    s = blank_slide(prs)
    title_box(s, "旧竞相：氧诊断，不是成分门", "静水压、旧 La 富队列；实验萤石 0 K 也输给整胞 C 型")
    table_rows(
        s,
        Inches(0.4),
        Inches(1.2),
        Inches(12.5),
        Inches(0.52),
        ["配方", "δ=0.20", "δ=0（满氧）", "胜者"],
        [
            ["(ZrHfCeLaSm)O2-d  旧队首", "+43 meV/cat", "+213", "C 型"],
            ["(ZrHfCeLaGd)O2-d", "+47", "+241", "C 型"],
            ["(ZrHfCeLaHo)O2-d", "+50", "+186", "C 型"],
            ["(ZrHfCeYLa)O2-d", "+61", "+148", "C 型"],
            ["(ZrHfCeYDy)O2-d  实验单相", "+85", "+184", "C 型"],
            ["(ZrHfCeYSm)O2-d  实验单相", "+141", "+207", "C 型"],
        ],
        [Inches(4.2), Inches(2.9), Inches(2.9), Inches(2.5)],
        size=13,
        header_size=13,
    )
    tb = s.shapes.add_textbox(Inches(0.5), Inches(4.65), Inches(12.3), Inches(2.0))
    tf = tb.text_frame
    tf.word_wrap = True
    add_text(
        tf,
        "可排序 35 点里萤石从未更低。那说明「整胞 C 型 vs 小萤石 SQS、再锁静水压」会系统偏向 C 型，不能拿来筛配方。",
        size=15,
        color=INK,
        space_after=8,
    )
    add_para(tf, "本轮能量不要和那批 SQS 混比。竞相脚本仍保留，只当氧化学旁路。", size=15)

    # 18 Yb + Pitike reminder
    s = blank_slide(prs)
    title_box(s, "Yb 焓、Pitike 盒：两件不要混", "YYb 标定 SD 地板；YEr 标定 Pitike 上沿")
    card_title_body(
        s,
        Inches(0.4),
        Inches(1.22),
        Inches(6.35),
        Inches(5.4),
        "Yb：焓不定量，半径可以用",
        [
            "YYb / DyYb 的 MACE 焓已知偏置",
            "rank_eligible = False，不进有序/分相名次",
            "YYb 的 SD=0.0875 Å 仍是硬门地板",
            "本轮 YYb 三个 ΔE 全负、DyYb 分相为负 —— 只记录，不解释成「Yb 最稳」",
            "正分相 ΔE 的可排序点才进讨论",
        ],
        fill=WHITE,
        title_color=ACCENT,
    )
    card_title_body(
        s,
        Inches(6.95),
        Inches(1.22),
        Inches(5.95),
        Inches(5.4),
        "Pitike：门用 dH_pair（mix+trans）",
        [
            "萤石二元钉在 δ=0，只为氧原子数对齐",
            "RE 基态仍是 RE2O3；贵的是「搬过来」",
            "五元取 C(5,2)=10 个 dH_pair 的 μ、σ",
            "盒由实验 YEr 钉上沿：416.8 / 167 meV",
            "78 对比已算完；表在 pair_dH.json 就进门",
        ],
        fill=WHITE,
        title_color=TEAL,
    )

    # 19 caveats
    s = blank_slide(prs)
    title_box(s, "现在能说什么、不能说什么", "组会讨论用；不要把诊断写成新的总分")
    card_title_body(
        s,
        Inches(0.4),
        Inches(1.22),
        Inches(6.35),
        Inches(5.4),
        "可以主张",
        [
            "日常筛选 = 半径窗 × Pitike 盒 + 倒序 SD",
            "氧钉在 δ=0.20 问有序/分相，不锁 JSON 价",
            "实验单相标定窗，不给配方打分",
            "HoTm 是未测队首，但 0 K 两边都不稳",
            "DyEr 相对两种有序装饰最「爱无序」",
            "YEr 证明 0 K 正分相 ≠ 烧不成萤石",
            "Yb 焓偏置已知，不当定量",
        ],
        fill=WHITE,
        title_color=GREEN,
    )
    card_title_body(
        s,
        Inches(6.95),
        Inches(1.22),
        Inches(5.95),
        Inches(5.4),
        "还不能主张",
        [
            "没有 G(T)，没有烧结 pO2",
            "没有凸包 / 相分离动力学",
            "烧绿石/δ 是装饰，不是理想有序相",
            "C 型胞更大，有限尺寸未收敛",
            "μ_O 不是实验氧库",
            "没有把 ΔE 当成新的成分排序量",
            "前十里 YHo / DyHo / YDy 结构层还空着",
        ],
        fill=WHITE,
        title_color=ACCENT,
    )

    # 20 scripts
    s = blank_slide(prs)
    title_box(s, "脚本（改物理改 JSON / 改门改 screen）", "MACE 在 matterchat_5080；不要停 AutoDL / ComfyUI")
    table_rows(
        s,
        Inches(0.4),
        Inches(1.22),
        Inches(12.5),
        Inches(0.68),
        ["脚本", "干什么", "日常"],
        [
            ["he_ceramic_basin.py", "在 45 条里枚举、倒序排名、写 sqs_queue.csv", "搜索空间"],
            ["he_ceramic_screen.py", "描述符、硬门、rank_frame（SD 升序）", "盆地已调用"],
            ["he_ceramic_pitike.py", "78 对 pair_dH.json，标定 μ–σ 盒", "表在就进门"],
            ["he_ceramic_order_unmix.py", "δ=0.20 全胞有序/分相，不进门", "本轮主结果"],
            ["he_ceramic_compete_sqs.py", "萤石 vs C 型 E(δ) 网格（静水压）", "氧诊断"],
        ],
        [Inches(3.6), Inches(6.3), Inches(2.6)],
        size=14,
        header_size=14,
    )
    tb = s.shapes.add_textbox(Inches(0.5), Inches(4.9), Inches(12.3), Inches(1.7))
    tf = tb.text_frame
    tf.word_wrap = True
    add_text(tf, "数字出处", size=15, bold=True, color=NAVY, space_after=6)
    add_para(tf, "排序：outputs/he_ceramic_screen/exp_basin_score0/ranked_n5_cn8.csv", size=13, color=MUTED)
    add_para(tf, "结构：outputs/he_ceramic_screen/order_unmix/order_unmix.csv", size=13, color=MUTED)
    add_para(tf, "canvas：fluorite-heo-current-flow.canvas.tsx（与本 PPT 同叙事）", size=13, color=MUTED)

    # 21 close
    s = prs.slides.add_slide(prs.slide_layouts[6])
    bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, prs.slide_height)
    bg.fill.solid()
    bg.fill.fore_color.rgb = NAVY
    bg.line.fill.background()
    acc = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(0.18), prs.slide_height)
    acc.fill.solid()
    acc.fill.fore_color.rgb = TEAL
    acc.line.fill.background()
    tb = s.shapes.add_textbox(Inches(0.7), Inches(1.15), Inches(12), Inches(0.4))
    add_text(tb.text_frame, "一句话带走", size=16, color=PALE_TEAL, space_after=0)
    tb = s.shapes.add_textbox(Inches(0.7), Inches(1.65), Inches(12), Inches(2.2))
    tf = tb.text_frame
    tf.word_wrap = True
    add_text(
        tf,
        "XRD 圈 45 条；半径窗 × Pitike 盒切到 32 条；\n过门后按 SD 从小到大排。萤石是目标，名次不跟 ΔE 走。",
        size=24,
        bold=True,
        color=WHITE,
        space_after=12,
    )
    add_para(
        tf,
        "队首该问：δ=0.20 无序萤石会不会有序成烧绿石 / δ，会不会拆成萤石固溶 + C 型 RE2O3。",
        size=16,
        color=PALE_TEAL,
    )
    tb = s.shapes.add_textbox(Inches(0.7), Inches(4.35), Inches(12), Inches(2.2))
    tf = tb.text_frame
    tf.word_wrap = True
    add_text(tf, "本轮数字", size=16, bold=True, color=TEAL, space_after=8)
    add_para(tf, "未测队首 HoTm：烧绿石 +117、δ 样 +52、分相 +108 —— 0 K 两边都不稳。", size=16, color=WHITE)
    add_para(tf, "DyEr 相对两种有序最「爱无序」（δ 样 −156），分相只剩 +17。", size=16, color=WHITE)
    add_para(tf, "实验 YEr 烧绿石几乎打平、分相仍 +61：烧结萤石能站住，并不否定 0 K 想拆。", size=16, color=WHITE)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    try:
        prs.save(str(OUT))
        print(f"Wrote {OUT}")
    except PermissionError:
        alt = OUT.with_name(OUT.stem + "_new.pptx")
        prs.save(str(alt))
        print(f"Wrote {alt} (close the original PPT if you want it overwritten)")


if __name__ == "__main__":
    make()
