"""答辩 PPT：萤石 HEO 分层筛选（``docs/萤石HEO分层筛选_答辩.pptx``）。

    python scripts/make_he_ceramic_paper_figures.py
    python scripts/make_he_ceramic_defense_pptx.py
"""

from __future__ import annotations

import sys
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from make_he_ceramic_paper_figures import main as make_figures  # noqa: E402
from make_he_ceramic_pptx import (  # noqa: E402
    ACCENT,
    CARD,
    GOLD,
    GREEN,
    INK,
    MUTED,
    NAVY,
    PALE,
    RED,
    TEAL,
    WHITE,
    add_para,
    add_text,
    card,
    card_title_body,
    title_box,
)

OUT = ROOT / "docs" / "萤石HEO分层筛选_答辩.pptx"
FIG = ROOT / "docs" / "paper" / "figures"
FOOT = "论文答辩  ·  萤石 HEO 分层筛选  ·  硬门 → 满氧 E_mix → 补偿δ烧绿石/C型 → Γ_M"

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


def table_rows(slide, left, top, row_h, headers, rows, col_w, size=11, header_size=11):
    x = left
    for h, w in zip(headers, col_w):
        card(slide, x, top, w, row_h, NAVY)
        tb = slide.shapes.add_textbox(
            x + Inches(0.05), top + Inches(0.04), w - Inches(0.08), row_h - Inches(0.06)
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
                x + Inches(0.05), y + Inches(0.03), w - Inches(0.08), row_h - Inches(0.05)
            )
            add_text(tb.text_frame, cell, size=size, color=INK, space_after=0)
            x += w


def add_fig(slide, name, l, t, w):
    path = FIG / name
    if not path.is_file():
        raise SystemExit(f"Missing figure {path}; run make_he_ceramic_paper_figures.py")
    slide.shapes.add_picture(str(path), l, t, width=w)


def make():
    make_figures()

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
    tb = s.shapes.add_textbox(Inches(0.7), Inches(1.45), Inches(12), Inches(0.4))
    add_text(tb.text_frame, "论文答辩", size=16, color=PALE_TEAL, space_after=0)
    tb = s.shapes.add_textbox(Inches(0.7), Inches(1.95), Inches(12), Inches(1.5))
    add_text(
        tb.text_frame,
        "萤石高熵氧化物的分层成分筛选\n硬门 · 满氧混合焓 · 补偿δ有序分相 · Γ_M",
        size=30,
        bold=True,
        color=WHITE,
        space_after=0,
    )
    tb = s.shapes.add_textbox(Inches(0.7), Inches(3.7), Inches(12), Inches(1.5))
    tf = tb.text_frame
    tf.word_wrap = True
    add_text(tf, "15 元等摩尔五元 C(15,5)=3003（无 Nb）  →  硬门 495  →  满氧 E_mix / 补偿δ烧绿石·C型  →  Γ_M", size=16, color=WHITE, space_after=8)
    add_para(tf, "目标相  (Zr,Hf,Ce,RE)O₂    ·    硬门锁 Ce    ·    n_F=1,2,3 都含 Ce", size=16, color=PALE_TEAL)
    add_para(tf, "混合焓在满氧 AO₂；有序/分相对照在补偿 δ。Γ_M 是低 κ 代理，不是 W·m⁻¹·K⁻¹", size=16, color=PALE_TEAL)

    # 1 toc
    s = blank_slide(prs)
    title_box(s, "答辩提纲", "问题 → 协议 → 硬门 → Γ_M → 口径")
    items = [
        ("01", "科学问题", "要筛萤石 HEO；Score₀ / δᵣ≤8% 会把实验压成纯稀土"),
        ("02", "原理与流程", "满氧 AO₂ 上硬门；队首再算 E_mix / ΔE / Γ_M"),
        ("03", "廉价硬门", "结构族非金红石主导、含 Ce、μ_mix≤kT；3003→495（池中无 Nb）"),
        ("04", "n_F 与 δ", "n_F 计 Zr/Hf/Ce 骨架；δ=½(n−n_F)/n 只用于有序/分相"),
        ("05", "能量与 Γ_M", "满氧 E_mix；补偿 δ 烧绿石样与 C 型 ΔE≤kT；过关后再排 Γ_M"),
        ("06", "声称边界", "分层协议，不是已验证分类器"),
    ]
    for i, (n, h, b) in enumerate(items):
        t = Inches(1.18 + i * 0.88)
        badge = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(0.5), t, Inches(0.48), Inches(0.48))
        badge.fill.solid()
        badge.fill.fore_color.rgb = TEAL
        badge.line.fill.background()
        nb = s.shapes.add_textbox(Inches(0.5), t + Inches(0.08), Inches(0.48), Inches(0.36))
        add_text(nb.text_frame, n[-1], size=14, bold=True, color=WHITE, align=PP_ALIGN.CENTER, space_after=0)
        card(s, Inches(1.15), t - Inches(0.06), Inches(11.6), Inches(0.78), WHITE)
        hb = s.shapes.add_textbox(Inches(1.35), t + Inches(0.02), Inches(2.5), Inches(0.28))
        add_text(hb.text_frame, h, size=16, bold=True, color=NAVY, space_after=0)
        bb = s.shapes.add_textbox(Inches(4.0), t + Inches(0.08), Inches(8.5), Inches(0.52))
        add_text(bb.text_frame, b, size=14, color=INK, space_after=0)

    # 2 problem
    s = blank_slide(prs)
    title_box(s, "科学问题", "筛萤石固溶体，但不能用会误杀实验的全库门槛")
    card_title_body(
        s,
        Inches(0.45),
        Inches(1.2),
        Inches(6.1),
        Inches(5.5),
        "要解决什么",
        [
            "目标相：萤石 (Zr,Hf,Ce,RE)O₂，CN=8",
            "15 元池（无 Nb），等摩尔五元 3003 条",
            "本工作五元完成集：4 单相 + YGd 次相",
            "δᵣ≤8% 极严会筛掉全部萤石实验",
            "全库 Score₀ 冠军是纯稀土 C 型盘",
        ],
        title_color=NAVY,
    )
    card_title_body(
        s,
        Inches(6.75),
        Inches(1.2),
        Inches(6.1),
        Inches(5.5),
        "明确不做什么",
        [
            "不把 Score₀ 当全库排序",
            "VEC / 价态锁 δ 不进硬门",
            "硬门锁 Ce；n_F 计 Zr/Hf/Ce，不是硬门",
            "Γ_M 不写成热导系数",
            "六元不进本协议",
        ],
        title_color=ACCENT,
    )

    # 3 principle + flow
    s = blank_slide(prs)
    title_box(s, "原理与流程", "上：格子与能量定义；下：3003 → 硬门 495 → 队首能量 → Γ_M")
    add_fig(s, "fig_principle_flow.png", Inches(0.55), Inches(1.05), Inches(12.2))

    # 3b protocol strip
    s = blank_slide(prs)
    title_box(s, "方法协议（四段）", "RANK_COL 全程是 radius_SD_A；过门后小 SD 在前")
    add_fig(s, "fig1_pipeline.png", Inches(0.45), Inches(1.15), Inches(12.4))
    card(
        s,
        Inches(0.45),
        Inches(5.55),
        Inches(12.4),
        Inches(1.35),
        WHITE,
    )
    tb = s.shapes.add_textbox(Inches(0.65), Inches(5.7), Inches(12.0), Inches(1.1))
    tf = tb.text_frame
    tf.word_wrap = True
    add_text(
        tf,
        "XRD 单相事后核对硬门；不定 SD 下沿、不定焓上沿。满氧 AO₂。搜索空间是 C(15,5)=3003。",
        size=15,
        color=INK,
        space_after=4,
    )
    add_para(tf, "过门后小 SD 在前。队首与 XRD 核对组成算满氧五元 E_mix；有序/分相对照改到补偿 δ 上的烧绿石样与 C 型。过关后再按 Γ_M 合并排序。", size=15, color=INK)

    # 4 funnel
    s = blank_slide(prs)
    title_box(s, "廉价硬门：3003 → 495", "结构族非金红石主导 · 含 Ce · 同格子 μ_mix ≤ k_B T")
    add_fig(s, "fig2_funnel.png", Inches(0.35), Inches(1.12), Inches(7.6))
    card_title_body(
        s,
        Inches(8.1),
        Inches(1.2),
        Inches(4.7),
        Inches(5.5),
        "硬门是什么",
        [
            "结构族：2 n_R < n；池中无 Nb，余下仅 Mo/W",
            "结构族步 3003/3003 通过",
            "Mo/W 缺 CN=8 半径另记 missing_cn8_radius",
            "Pitike 13 元可评价；μ_mix 495 条全过 kT",
            "μ_mix ≤ k_B T ≈ 153 meV（萤石同格子 dH_mix）",
            "半径 SD 不定下沿；过门后小的在前",
            "四条 XRD 单相全部过门（事后核对）",
            "过门 495：n_F=1/2/3 为 210/240/45",
        ],
        title_color=TEAL,
    )

    # 5 n_F theory
    s = blank_slide(prs)
    title_box(
        s,
        "n_F 计 Zr、Hf、Ce：萤石 AO₂ 骨架",
        "标签不是分数；不是任意四价个数  ·  Shannon 1976 · Djenadic 2017 · Gild 2018 · Wright 2020",
    )
    card_title_body(
        s,
        Inches(0.40),
        Inches(1.18),
        Inches(4.05),
        Inches(4.55),
        "谁是形成剂",
        [
            "Shannon CN=8：Zr4+ 0.84、Hf4+ 0.83、Ce4+ 0.97 Å [1]",
            "室温仅 CeO2 立方；ZrO2/HfO2 需稳定剂 [1,2]",
            "Djenadic：无 Ce4+ 必出次相，CeO2 为母相 [3]",
            "n_F=0 是 C 型 RE2O3，不过门",
        ],
        title_color=TEAL,
    )
    card_title_body(
        s,
        Inches(4.60),
        Inches(1.18),
        Inches(4.15),
        Inches(4.55),
        "文献怎么切基体",
        [
            "Gild：等摩尔 HfZrCe 为 HEFO 基体，RE/Ca 为稳定剂 [4]",
            "Wright：(HfZrCe)1−x(Y,X)x 对齐 3YSZ/8YSZ [5]",
            "硬门只锁 Ce → 过门必有 n_F=1,2,3",
            "Gild 不同稳定剂分数都有单相，不定「越大越稳」[4]",
        ],
        title_color=NAVY,
    )
    card_title_body(
        s,
        Inches(8.90),
        Inches(1.18),
        Inches(4.00),
        Inches(4.55),
        "电荷与边界",
        [
            "本池 n_F = n_{+4}；δ=½(n−n_F)/n [8]",
            "n_F=3/2/1 → δ=0.20/0.30/0.40",
            "烧绿石 O/M=1.75，n_F=2 跨到该侧 [9]",
            "不进硬门、不切 Γ_M；Sn4+/Ti4+ 不是本基体 [4,5]",
        ],
        title_color=ACCENT,
    )
    card(s, Inches(0.40), Inches(5.85), Inches(12.50), Inches(1.05), WHITE)
    tb = s.shapes.add_textbox(Inches(0.55), Inches(5.95), Inches(12.20), Inches(0.88))
    tf = tb.text_frame
    tf.word_wrap = True
    add_text(
        tf,
        "过门 495：n_F=1/2/3 为 210/240/45。XRD 单相目前在 n_F=3，不能据此杀掉 n_F=1,2。",
        size=14,
        color=INK,
        space_after=2,
    )
    add_para(
        tf,
        "Γ_M 队首 ZrHfCeYLu（n_F=3，0.083）；YYb 单相第 2。Kröger–Vink 1956 [8] · Subramanian 1983 [9]。",
        size=13,
        color=MUTED,
    )

    # 5b n_F citations
    s = blank_slide(prs)
    title_box(s, "n_F 的文献支撑", "骨架标签的出处；不是「越大越单相」的分数")
    table_rows(
        s,
        Inches(0.40),
        Inches(1.15),
        Inches(0.62),
        ["标", "文献", "支撑什么"],
        [
            ["[1]", "Shannon, Acta Cryst. A 32, 751 (1976)", "CN=8 半径：Zr/Hf/Ce 作为 AO2 阳离子"],
            ["[3]", "Djenadic et al., Mater. Res. Lett. 5, 102 (2017)", "CeO2 为母相；无 Ce4+ 必出次相"],
            ["[4]", "Gild et al., J. Eur. Ceram. Soc. 38, 3578 (2018)", "等摩尔 HfZrCe 为 HEFO 基体，RE/Ca 为稳定剂"],
            ["[5]", "Wright et al., J. Eur. Ceram. Soc. 40, 2120 (2020)", "(HfZrCe)1−x(Y,X)x 对齐 3YSZ/8YSZ"],
            ["[8]", "Kröger & Vink, Solid State Phys. 3, 307 (1956)", "δ=½ x_{+3}=½(n−n_F)/n"],
            ["[9]", "Subramanian et al., Prog. Solid State Chem. 15, 55 (1983)", "烧绿石 O/M=1.75；n_F=2 跨到该侧"],
        ],
        [Inches(0.85), Inches(6.35), Inches(5.30)],
        size=13,
        header_size=13,
    )
    tb = s.shapes.add_textbox(Inches(0.45), Inches(6.15), Inches(12.4), Inches(0.55))
    add_text(
        tb.text_frame,
        "[2] Pauling 1929：CN=8 几何窗。硬门只锁 Ce；n_F 不定单相、不进 pass_gate、不切 Γ_M。",
        size=14,
        color=MUTED,
        space_after=0,
    )

    # 6 gamma figures
    s = blank_slide(prs)
    title_box(s, "末位评价 Γ_M：低 κ 倾向", "能量过关子集（无 Nb 的 495）合并排序；不写回硬门")
    add_fig(s, "fig5_gamma_M.png", Inches(0.25), Inches(1.05), Inches(6.9))
    add_fig(s, "fig6_sd_vs_gamma.png", Inches(7.15), Inches(1.05), Inches(5.8))

    # 7 merged top 10
    s = blank_slide(prs)
    title_box(s, "合并 Γ_M 前十", "满氧 AO₂；n_F 只标签")
    table_rows(
        s,
        Inches(0.4),
        Inches(1.15),
        Inches(0.42),
        ["序", "n_F", "组成", "Γ_M", "SD / Å"],
        [
            ["1", "3", "ZrHfCeYLu", "0.083", "0.0863"],
            ["2", "3", "ZrHfCeYYb", "0.082", "0.0875"],
            ["3", "3", "ZrHfCeYTm", "0.080", "0.0890"],
            ["4", "2", "ZrCeYYbLu", "0.080", "0.0687"],
            ["5", "3", "ZrHfCeYEr", "0.079", "0.0909"],
            ["6", "3", "ZrHfCeYHo", "0.078", "0.0932"],
            ["7", "2", "ZrCeYTmLu", "0.077", "0.0697"],
            ["8", "3", "ZrHfCeYDy", "0.076", "0.0959"],
            ["9", "2", "ZrCeYErLu", "0.076", "0.0710"],
            ["10", "2", "ZrCeYTmYb", "0.076", "0.0703"],
        ],
        [Inches(1.4), Inches(1.4), Inches(4.4), Inches(2.4), Inches(2.4)],
        size=13,
        header_size=13,
    )
    tb = s.shapes.add_textbox(Inches(0.45), Inches(6.15), Inches(12.4), Inches(0.7))
    tf = tb.text_frame
    tf.word_wrap = True
    add_text(
        tf,
        "锁 Ce 后队首是 ZrHfCeYLu；XRD 单相 YYb 第 2。无 Ce 的 ZrHf 配方已出表。",
        size=14,
        color=MUTED,
        space_after=0,
    )

    # 8 XRD hold-out
    s = blank_slide(prs)
    title_box(s, "XRD 单向在合并表中的位置", "事后核对，不定门、不定 Γ_M 序")
    table_rows(
        s,
        Inches(0.5),
        Inches(1.2),
        Inches(0.5),
        ["组成", "XRD", "合并 Γ_M 序", "全库 SD 序"],
        [
            ["ZrHfCeYLu", "未测", "1", "326"],
            ["ZrHfCeYYb", "单相", "2", "334"],
            ["ZrHfCeYEr", "单相", "5", "364"],
            ["ZrHfCeYDy", "单相", "8", "392"],
            ["ZrHfCeYGd", "次相", "13", "405"],
            ["ZrHfCeYSm", "单相", "17", "412"],
        ],
        [Inches(3.0), Inches(2.4), Inches(3.4), Inches(3.2)],
        size=14,
        header_size=14,
    )
    card_title_body(
        s,
        Inches(0.5),
        Inches(5.15),
        Inches(12.3),
        Inches(1.7),
        "怎么读",
        [
            "锁 Ce 后四条单相在合并 Γ_M 第 2、5、8、17；YYb 紧挨未测 YLu。",
            "Gild 致密点 YYb 1.29 vs YGd 1.61 W·m⁻¹·K⁻¹，方向与二者 Γ_M 一致。",
        ],
        title_color=NAVY,
    )

    # 8b order / unmix
    s = blank_slide(prs)
    title_box(s, "补偿 δ：烧绿石样与 C 型", "δ=½(n−n_F)/n [8]；n_F=3/2/1 → 0.20/0.30/0.40；烧绿石 O/M=1.75 [9]；不定成分门")
    add_fig(s, "fig8_order_unmix.png", Inches(0.25), Inches(1.1), Inches(6.6))
    table_rows(
        s,
        Inches(7.05),
        Inches(1.2),
        Inches(0.42),
        ["组成", "XRD", "ΔE序", "ΔE分"],
        [
            ["YYb", "单相", "−114", "−177"],
            ["YEr", "单相", "+1", "+61"],
            ["YDy", "单相", "+16", "+53"],
            ["YGd", "次相", "−151", "+78"],
            ["YSm", "单相", "+46", "+71"],
            ["YLa", "次相", "+29", "+27"],
        ],
        [Inches(1.7), Inches(1.3), Inches(1.4), Inches(1.4)],
        size=13,
        header_size=13,
    )
    tb = s.shapes.add_textbox(Inches(7.05), Inches(5.35), Inches(5.6), Inches(1.5))
    tf = tb.text_frame
    tf.word_wrap = True
    add_text(
        tf,
        "Γ_M 前二十 + XRD 共 21 条，15 过关。XRD 六条均过。YGd 分相 +78 与单相 YSm +71 同量级。未过 6 条均为 n_F=2，C 型分相高于 kT。",
        size=13,
        color=MUTED,
        space_after=0,
    )

    # 9 claims
    s = blank_slide(prs)
    title_box(s, "现在能说什么、不能说什么", "目前不补烧结 XRD / DFT / 实测 κ，改声称即可")
    card_title_body(
        s,
        Inches(0.45),
        Inches(1.2),
        Inches(6.1),
        Inches(5.5),
        "可写",
        [
            "XRD 萤石家族内的分层排序协议",
            "3003 → 495 的可复现漏斗（池中无 Nb，含 Ce，满氧 AO₂）",
            "队首满氧 E_mix 过关；补偿 δ 上 21 条中 15 过关后再排 Γ_M",
            "Γ_M 是质量散射代理",
            "四条 XRD 单相过硬门，合并表第 2、5、8、17；有序/分相六条核对均过关",
        ],
        title_color=GREEN,
    )
    card_title_body(
        s,
        Inches(6.75),
        Inches(1.2),
        Inches(6.1),
        Inches(5.5),
        "不能写",
        [
            "已验证的相分类器 / 发现引擎",
            "用 ΔE 分开了单向与次相（YGd 与 YSm 同量级）",
            "热导筛选得到了 W·m⁻¹·K⁻¹",
            "n_F 越大越单相，或 n_F=1/2 已有烧结单向标定",
            "未测 YLu 已验证低 κ",
            "氧空位 δ 仍是成分硬门；E_mix 过关不等于实验单相",
        ],
        title_color=RED,
    )

    # 10 close
    s = blank_slide(prs)
    title_box(s, "结论", "硬门、满氧 E_mix、补偿 δ 有序/分相、合并 Γ_M")
    pts = [
        ("3003 → 495", "结构族非金红石主导、含 Ce、μ_mix ≤ k_B T；Nb 不进枚举池"),
        ("能量", "满氧 E_mix；补偿 δ 烧绿石样与 C 型 RE₂O₃；队首 21 中 15 过关"),
        ("末位 Γ_M", "能量过关后合并排序；n_F 只标 Zr/Hf/Ce 骨架，不分割名次"),
        ("口径", "家族内分层协议。单向靠 XRD 核对。n_F 不定单相；实验目前在 n_F=3"),
    ]
    for i, (h, b) in enumerate(pts):
        t = Inches(1.25 + i * 1.25)
        card(s, Inches(0.5), t, Inches(12.3), Inches(1.1), WHITE)
        bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.5), t, Inches(0.12), Inches(1.1))
        bar.fill.solid()
        bar.fill.fore_color.rgb = (TEAL, ACCENT, GREEN, GOLD)[i]
        bar.line.fill.background()
        hb = s.shapes.add_textbox(Inches(0.85), t + Inches(0.12), Inches(3.2), Inches(0.85))
        add_text(hb.text_frame, h, size=20, bold=True, color=NAVY, space_after=0)
        bb = s.shapes.add_textbox(Inches(4.2), t + Inches(0.22), Inches(8.3), Inches(0.7))
        add_text(bb.text_frame, b, size=16, color=INK, space_after=0)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    try:
        prs.save(OUT)
        path = OUT
    except PermissionError:
        path = OUT.with_name(OUT.stem + "_new" + OUT.suffix)
        prs.save(path)
        print(f"{OUT.name} is open; wrote {path}")
    else:
        print(f"Wrote {path}")


if __name__ == "__main__":
    make()
