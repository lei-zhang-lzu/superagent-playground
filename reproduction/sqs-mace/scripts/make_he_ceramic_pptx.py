"""生成架构简报 PPT（``docs/萤石HEO筛选_数据与架构.pptx``）。与答辩稿共用配色辅助函数。"""

from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "萤石HEO筛选_数据与架构.pptx"

NAVY = RGBColor(0x0F, 0x2C, 0x4C)
TEAL = RGBColor(0x1A, 0x6B, 0x6B)
ACCENT = RGBColor(0xC4, 0x5C, 0x26)
GREEN = RGBColor(0x2E, 0x7D, 0x4F)
RED = RGBColor(0xA3, 0x3B, 0x3B)
GOLD = RGBColor(0xB8, 0x86, 0x0B)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
INK = RGBColor(0x1C, 0x1C, 0x1C)
MUTED = RGBColor(0x5A, 0x64, 0x70)
PALE = RGBColor(0xF4, 0xF1, 0xEA)
CARD = RGBColor(0xE8, 0xEE, 0xF2)
FONT = "Microsoft YaHei"


def set_run_font(run, size=18, bold=False, color=INK, font=FONT):
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    rPr = run._r.get_or_add_rPr()
    ea = rPr.find(qn("a:ea"))
    if ea is None:
        ea = rPr.makeelement(qn("a:ea"), {})
        rPr.append(ea)
    ea.set("typeface", font)


def add_text(tf, text, size=18, bold=False, color=INK, align=PP_ALIGN.LEFT, space_after=6):
    tf.clear()
    p = tf.paragraphs[0]
    p.alignment = align
    p.space_after = Pt(space_after)
    run = p.add_run()
    run.text = text
    set_run_font(run, size, bold, color)
    return p


def add_para(tf, text, size=16, bold=False, color=INK, space_after=4, bullet=False):
    p = tf.add_paragraph()
    p.alignment = PP_ALIGN.LEFT
    p.space_after = Pt(space_after)
    p.level = 0
    if bullet:
        p.text = ""
    run = p.add_run()
    run.text = ("• " if bullet else "") + text
    set_run_font(run, size, bold, color)
    return p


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
        Inches(0.4), prs.slide_height - Inches(0.34), Inches(12), Inches(0.28)
    )
    add_text(
        tb.text_frame,
        "萤石高熵氧化物筛选  ·  数据与架构  ·  Chemeleon2 仓库并行工作",
        size=11,
        color=WHITE,
    )
    return slide


def title_box(slide, title, subtitle=None):
    tb = slide.shapes.add_textbox(Inches(0.45), Inches(0.22), Inches(12.4), Inches(0.55))
    add_text(tb.text_frame, title, size=26, bold=True, color=NAVY, space_after=0)
    if subtitle:
        sb = slide.shapes.add_textbox(Inches(0.45), Inches(0.72), Inches(12.4), Inches(0.38))
        add_text(sb.text_frame, subtitle, size=14, color=MUTED, space_after=0)


def card(slide, l, t, w, h, fill=CARD):
    sh = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, l, t, w, h)
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill
    sh.line.color.rgb = RGBColor(0xD0, 0xD7, 0xDE)
    sh.adjustments[0] = 0.08
    return sh


def card_title_body(slide, l, t, w, h, title, lines, fill=WHITE, title_color=TEAL):
    card(slide, l, t, w, h, fill)
    tb = slide.shapes.add_textbox(l + Inches(0.12), t + Inches(0.08), w - Inches(0.2), Inches(0.36))
    add_text(tb.text_frame, title, size=15, bold=True, color=title_color, space_after=0)
    body = slide.shapes.add_textbox(
        l + Inches(0.12), t + Inches(0.42), w - Inches(0.22), h - Inches(0.5)
    )
    tf = body.text_frame
    tf.word_wrap = True
    add_text(tf, lines[0], size=13, color=INK, space_after=3)
    for line in lines[1:]:
        add_para(tf, line, size=13, color=INK, space_after=3)
    return body


def bullets(slide, l, t, w, h, items, size=16):
    box = slide.shapes.add_textbox(l, t, w, h)
    tf = box.text_frame
    tf.word_wrap = True
    add_text(tf, "• " + items[0], size=size, color=INK, space_after=8)
    for it in items[1:]:
        add_para(tf, it, size=size, bullet=True, space_after=8)
    return box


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
    tb = s.shapes.add_textbox(Inches(0.7), Inches(1.7), Inches(11.8), Inches(1.1))
    add_text(tb.text_frame, "萤石高熵氧化物筛选", size=40, bold=True, color=WHITE, space_after=0)
    tb = s.shapes.add_textbox(Inches(0.7), Inches(2.85), Inches(11.8), Inches(0.7))
    add_text(
        tb.text_frame,
        "数据从哪来、整体怎么算、哪些能信",
        size=22,
        color=RGBColor(0xC5, 0xD5, 0xD5),
        space_after=0,
    )
    tb = s.shapes.add_textbox(Inches(0.7), Inches(4.3), Inches(11.8), Inches(1.4))
    tf = tb.text_frame
    tf.word_wrap = True
    add_text(tf, "目标相  (ZrHfCe + RE)O₂-δ", size=18, color=WHITE, space_after=8)
    add_para(tf, "挂在 Chemeleon2 仓库，但生成模型与成分筛选是两条轨道", size=16, color=RGBColor(0xC5, 0xD5, 0xD5))
    add_para(tf, "当前能对外用的是硬门 495 的 Γ_M 表，不是全池 RL 或 E_mix 排行榜", size=16, color=RGBColor(0xC5, 0xD5, 0xD5))

    # 1 toc
    s = blank_slide(prs)
    title_box(s, "内容", "按「是什么 → 怎么算 → 数据可不可信 → 现在怎么用」")
    items = [
        ("01", "两条轨道", "Chemeleon2 复现  vs  萤石 HEO 筛选"),
        ("02", "目标与盆地", "15 元池（无 Nb）、实验 22 条、萤石 vs C 型 vs 金红石"),
        ("03", "整体架构", "Score₀ · 成分 MDP · SQS+MACE，三块不混训"),
        ("04", "数据地图", "实验 / Shannon / MP / MACE / 枚举产物"),
        ("05", "关键结论", "Yb、NbMoW、无政策反馈、CHGNet 对照"),
        ("06", "怎么用", "现在能做的、不能做的、下一步"),
    ]
    for i, (num, h, sub) in enumerate(items):
        col, row = i % 2, i // 2
        l = Inches(0.5 + col * 6.35)
        t = Inches(1.25 + row * 1.75)
        card(s, l, t, Inches(6.1), Inches(1.55), WHITE)
        nbox = s.shapes.add_textbox(l + Inches(0.2), t + Inches(0.22), Inches(1.0), Inches(0.5))
        add_text(nbox.text_frame, num, size=22, bold=True, color=TEAL, space_after=0)
        tbox = s.shapes.add_textbox(l + Inches(1.2), t + Inches(0.22), Inches(4.6), Inches(0.45))
        add_text(tbox.text_frame, h, size=18, bold=True, color=NAVY, space_after=0)
        sbox = s.shapes.add_textbox(l + Inches(1.2), t + Inches(0.72), Inches(4.6), Inches(0.6))
        add_text(sbox.text_frame, sub, size=14, color=MUTED, space_after=0)

    # 2 two tracks
    s = blank_slide(prs)
    title_box(s, "先分清两条轨道", "不要把晶体生成和成分筛选当成同一个模型")
    card_title_body(
        s,
        Inches(0.45),
        Inches(1.25),
        Inches(6.05),
        Inches(5.4),
        "轨道 A · Chemeleon2 论文复现（已收口）",
        [
            "官方 v0.0.1，MP-20 VAE / LDM",
            "生成有序晶体，原子数 ≤ 20",
            "Windows 超时已处理，冒烟在 outputs/mp20_smoke/",
            "—",
            "结论：不是无序萤石固溶体",
            "不要和成分政策联合训练",
            "--compositions 主要约束原子个数，不是 CSP",
        ],
        title_color=MUTED,
    )
    card_title_body(
        s,
        Inches(6.8),
        Inches(1.25),
        Inches(6.05),
        Inches(5.4),
        "轨道 B · 萤石 HEO 筛选（当前主线）",
        [
            "目标：(ZrHfCe+RE)O₂-δ  萤石 AO₂ 骨架",
            "15 元枚举池（无 Nb）：Zr Hf Ce + 10 稀土 + Mo W",
            "实验 22 条全部含 Zr+Hf+Ce，n=5 或 6",
            "—",
            "描述符排序 + 成分 MDP + SQS/MACE",
            "盆地由实验定义，不是算法发现的",
            "本 briefing 讲的都是这一条",
        ],
        title_color=TEAL,
    )

    # 3 chemistry
    s = blank_slide(prs)
    title_box(s, "目标相：萤石，不是纯稀土氧化物", "矿物萤石 CaF₂ 的原子排列 → 氧化物里的 AO₂ 结构")
    card_title_body(
        s,
        Inches(0.45),
        Inches(1.25),
        Inches(4.05),
        Inches(5.4),
        "萤石 AO₂（要）",
        [
            "阳离子 FCC，CN = 8",
            "n_F 计 Zr/Hf/Ce 形成剂（Gild/Wright 基体）",
            "RE³⁺ 掺入 → δ=½(n−n_F)/n",
            "高熵：阳离子无序占位",
            "写成 (ZrHfCe+RE)O₂-δ；n_F 不是硬门",
        ],
        title_color=GREEN,
    )
    card_title_body(
        s,
        Inches(4.7),
        Inches(1.25),
        Inches(4.05),
        Inches(5.4),
        "C 型 RE₂O₃（易误筛到）",
        [
            "方铁锰矿 / Ia-3",
            "Y₂O₃、Yb₂O₃ 等",
            "全池 δᵣ≤8% 或全池 Score₀",
            "会把实验萤石杀掉",
            "剩下纯稀土，不是目标",
        ],
        title_color=ACCENT,
    )
    card_title_body(
        s,
        Inches(8.95),
        Inches(1.25),
        Inches(3.9),
        Inches(5.4),
        "金红石族（盆地外）",
        [
            "NbO2 金红石；Nb 已出枚举池",
            "MoO₃、WO₃ 仍在池中",
            "缺 Shannon CN=8 半径另记",
            "不是把 Mo/W 写成禁元素",
            "与 Yb 势误差不是一类问题",
        ],
        title_color=RED,
    )

    # 4 pool vs basin
    s = blank_slide(prs)
    title_box(s, "15 元是候选池（无 Nb），实验盆地更窄", "Y 不是先验必选；当前硬门只枚举五元")
    card(s, Inches(0.45), Inches(1.25), Inches(12.4), Inches(1.35), WHITE)
    tb = s.shapes.add_textbox(Inches(0.7), Inches(1.4), Inches(12), Inches(1.1))
    tf = tb.text_frame
    tf.word_wrap = True
    add_text(tf, "15 元池（Nb 不进枚举）", size=14, bold=True, color=TEAL, space_after=4)
    add_para(tf, "Zr  Hf  Ce      Y  La  Sm  Gd  Dy  Ho  Er  Tm  Yb  Lu      Mo  W", size=18, bold=True)

    card_title_body(
        s,
        Inches(0.45),
        Inches(2.8),
        Inches(6.05),
        Inches(3.85),
        "实验真正站住的窗口",
        [
            "必须有 Zr + Hf + Ce",
            "再加稀土，n = 5 或 6",
            "14 条 XRD 单相",
            "8 条「做了但不在单相名单里」",
            "22 条全部在 ZrHfCe 上",
            "不能拿来学盆地外的 P(单相)",
        ],
        title_color=NAVY,
    )
    card_title_body(
        s,
        Inches(6.8),
        Inches(2.8),
        Inches(6.05),
        Inches(3.85),
        "对元素的使用规则（当前）",
        [
            "Yb：实验可留；MACE E_mix 含 Yb 不可排序",
            "Nb 不进枚举池；Mo/W 仍在池，缺 CN=8 半径另记",
            "Y、La 及其余稀土：留在盆地",
            "当前硬门只五元：C(15,5)=3003 → 495",
            "盆地内 n=5 的 ZrHfCe+RE：45 条（对照，不锁死搜索）",
        ],
        title_color=NAVY,
    )

    # 5 architecture
    s = blank_slide(prs)
    title_box(s, "整体架构：三块串联，禁止混训", "实验定盘子 → 描述符在盘子里挑 → SQS/MACE 只做锁定后检查")
    stages = [
        (NAVY, "0  先验", ["实验 22 条", "定 ZrHfCe+RE 盆地", "标签不进奖励"]),
        (TEAL, "1  硬门", ["结构族 · 含 Ce · μ_mix", "C(15,5)=3003 → 495", "Nb 不进枚举池"]),
        (GOLD, "2  成分 MDP", ["精确 DP，不是神经 GRPO", "greedy = 最优加元素路径", "无实验反馈"]),
        (ACCENT, "3  SQS+MACE", ["萤石超胞近似无序", "E_mix = E(SQS)−Σ nε", "含 Yb 不可排序"]),
    ]
    for i, (col, title, lines) in enumerate(stages):
        l = Inches(0.4 + i * 3.2)
        sh = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, l, Inches(1.3), Inches(3.0), Inches(3.55))
        sh.fill.solid()
        sh.fill.fore_color.rgb = col
        sh.line.fill.background()
        sh.adjustments[0] = 0.06
        tb = s.shapes.add_textbox(l + Inches(0.15), Inches(1.45), Inches(2.7), Inches(0.5))
        add_text(tb.text_frame, title, size=18, bold=True, color=WHITE, space_after=0)
        tb = s.shapes.add_textbox(l + Inches(0.15), Inches(2.05), Inches(2.7), Inches(2.5))
        tf = tb.text_frame
        tf.word_wrap = True
        add_text(tf, lines[0], size=14, color=WHITE, space_after=8)
        for ln in lines[1:]:
            add_para(tf, ln, size=14, color=WHITE, space_after=8)
        if i < 3:
            ar = s.shapes.add_shape(
                MSO_SHAPE.RIGHT_ARROW,
                l + Inches(2.95),
                Inches(2.85),
                Inches(0.28),
                Inches(0.22),
            )
            ar.fill.solid()
            ar.fill.fore_color.rgb = MUTED
            ar.line.fill.background()
    tb = s.shapes.add_textbox(Inches(0.45), Inches(5.05), Inches(12.4), Inches(1.55))
    tf = tb.text_frame
    tf.word_wrap = True
    add_text(tf, "硬约束", size=15, bold=True, color=NAVY, space_after=6)
    add_para(tf, "Chemeleon2 扩散模型不进入这条流水线；MACE 对坐标的梯度不回传到「选哪个元素」。", size=15)
    add_para(tf, "可微成分政策未训练：|Δε_Yb| 须 ≤ 1.5 eV/阳离子，且 holdout MAE ≤ 80 meV/atom。前者从未满足。", size=15)

    # 6 three engines
    s = blank_slide(prs)
    title_box(s, "三块分别算什么", "同一仓库里的脚本，输入输出不要串台")
    card_title_body(
        s,
        Inches(0.4),
        Inches(1.2),
        Inches(4.05),
        Inches(5.45),
        "Score₀  ·  he_ceramic_screen / basin",
        [
            "输入：element_properties.json",
            "半径差、熵、价态、结构相容、Tm",
            "输出：配方表 + 盆地排序",
            "CN=8 n=6 前列：YYbLu、YTmLu…",
            "实验单相（YErLu、YErTm、YDyTm）可对照",
            "—",
            "这是当前成分推荐引擎",
        ],
    )
    card_title_body(
        s,
        Inches(4.65),
        Inches(1.2),
        Inches(4.05),
        Inches(5.45),
        "成分 MDP  ·  backbone_rl",
        [
            "状态：已选元素子集，|s|≤6",
            "动作：加元素 或  n∈{5,6} 时 STOP",
            "γ=1，精确反向归纳",
            "奖励：n_F、S_Tm、δᵣ、金红石惩罚…",
            "实验标签：validation only",
            "—",
            "greedy 随奖励变，不是发现",
        ],
    )
    card_title_body(
        s,
        Inches(8.9),
        Inches(1.2),
        Inches(4.05),
        Inches(5.45),
        "SQS + MACE  ·  fluorite_sqs",
        [
            "Vegard 萤石超胞 + 400 次占位",
            "n=5 → 20 阳离子；n=6 → 12",
            "电荷平衡氧空位",
            "MACE-MPA-0 静水弛豫",
            "ε_M 来自 MP 基态端元",
            "—",
            "几何可查；含 Yb 的 E_mix 不可信",
        ],
    )

    # 6b parameter dictionary
    s = blank_slide(prs)
    title_box(s, "组分参数怎么读", "排序 CSV 已并入这些列。Score₀ 是打分，不是 G")
    rows = [
        ("S_δr / δᵣ", "权重 0.25。Shannon CN=8 半径错配。盆地 165 条里 ρ(Score₀,δᵣ)≈−0.998，名次几乎只看半径。"),
        ("S_config", "权重 0.08。等摩尔 −Σx ln x / ln n ≈1，不排序。不是 −TS，也不是自由能。"),
        ("S_valence / S_structure", "权重 0.17 / 0.25。盆地内几乎常数（全 +3/+4、全 ZrHfCe+RE），相关为空。"),
        ("S_Tm / S_oxide", "熔点与 |ΔH_f|/氧 的 0–1 分。手册端元，不是烧结 T，不是 E_mix。"),
        ("δ_O  vs  δᵣ", "δ_O=(4−VEC)/2 是电荷守恒氧空位（O₂₋δ）。n=5→0.20，n=6→0.25。与半径错配 δᵣ 不是同一个 δ。"),
        ("VEC / has_Yb", "VEC=平均价，与 δ_O 共线。Score₀ 可含 Yb；MACE E_mix 含 Yb 不可排序。"),
    ]
    for i, (a, b) in enumerate(rows):
        t = Inches(1.18 + i * 0.9)
        card(s, Inches(0.45), t, Inches(12.4), Inches(0.82), WHITE)
        ta = s.shapes.add_textbox(Inches(0.65), t + Inches(0.18), Inches(2.9), Inches(0.5))
        add_text(ta.text_frame, a, size=15, bold=True, color=TEAL, space_after=0)
        tb = s.shapes.add_textbox(Inches(3.6), t + Inches(0.12), Inches(9.0), Inches(0.6))
        add_text(tb.text_frame, b, size=13, color=INK, space_after=0)

    # 7 data map
    s = blank_slide(prs)
    title_box(s, "数据地图：不是一套数，是分层叠起来的", "越往下越「算出来的」，越不能单独当发现依据")
    rows = [
        ("实验 XRD 名单", "AI组分筛选.docx → element_properties.json", "定盆地：可靠。8 条未列入不是干净负例。", GREEN),
        ("元素描述符", "Shannon 半径、手册 Tm/ΔHf、结构相容分数", "盆地内排序可用。δᵣ≤8% 硬门会误杀实验配方。", TEAL),
        ("端元晶体", "Materials Project API，16 个基态氧化物 CIF", "结构可靠。Yb₂O₃ = mp-2814，C 型 Ia-3。", TEAL),
        ("SQS 几何", "本仓库萤石超胞，不是 ATAT", "小胞近似无序，可作结构检查。", GOLD),
        ("MACE 能量", "现成势 MACE-MPA-0（MPTrj + Alexandria DFT）", "不是你们的配方表训的。含 Yb 的 E_mix 不可排序。", ACCENT),
        ("AIMD MSD", "兄弟项目 3 条：YSm / YYb / ZrHfYDyTm", "太窄，撑不起全库。", GOLD),
        ("3003 / greedy / Ê_mix", "枚举 + 手写奖励或岭回归", "跟奖励/标签绑定，不是测量值。", RED),
    ]
    for i, (a, b, c, col) in enumerate(rows):
        t = Inches(1.18 + i * 0.75)
        bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.45), t, Inches(0.12), Inches(0.65))
        bar.fill.solid()
        bar.fill.fore_color.rgb = col
        bar.line.fill.background()
        card(s, Inches(0.57), t, Inches(12.3), Inches(0.65), WHITE)
        ta = s.shapes.add_textbox(Inches(0.75), t + Inches(0.05), Inches(2.6), Inches(0.55))
        add_text(ta.text_frame, a, size=13, bold=True, color=NAVY, space_after=0)
        tb = s.shapes.add_textbox(Inches(3.4), t + Inches(0.05), Inches(4.3), Inches(0.55))
        add_text(tb.text_frame, b, size=12, color=INK, space_after=0)
        tc = s.shapes.add_textbox(Inches(7.8), t + Inches(0.05), Inches(4.9), Inches(0.55))
        add_text(tc.text_frame, c, size=12, color=MUTED, space_after=0)

    # 8 how E_mix
    s = blank_slide(prs)
    title_box(s, "E_mix 怎么算（同一套 MACE，两套结构相减）", "不是 Materials Project 上查现成混合焓，也不是每条配方做 DFT")
    card(s, Inches(0.45), Inches(1.25), Inches(12.4), Inches(1.15), WHITE)
    tb = s.shapes.add_textbox(Inches(0.7), Inches(1.45), Inches(12), Inches(0.8))
    add_text(
        tb.text_frame,
        "E_mix  =  E(SQS)  −  Σ  n_M · ε_M          ε_M  =  E(端元) / n_阳离子",
        size=22,
        bold=True,
        color=NAVY,
        align=PP_ALIGN.CENTER,
        space_after=0,
    )
    card_title_body(
        s,
        Inches(0.45),
        Inches(2.6),
        Inches(6.05),
        Inches(4.05),
        "SQS 支路",
        [
            "Shannon CN=8 Vegard 晶格 → 萤石胞",
            "超胞使阳离子数能被组元整除",
            "等摩尔随机占位 400 次，近邻对最接近无序",
            "三价离子按电荷扣氧（+3 → 相对 AO₂ 少 0.25 O）",
            "ASE + MACE，LBFGS，fmax=0.05 eV/Å，静水胀缩",
        ],
    )
    card_title_body(
        s,
        Inches(6.8),
        Inches(2.6),
        Inches(6.05),
        Inches(4.05),
        "端元支路",
        [
            "MP 基态 CIF：斜锆石 ZrO₂/HfO₂、萤石 CeO₂、C 型 RE₂O₃",
            "同一计算器、同一套弛豫",
            "除以阳离子个数得到 ε_M",
            "Yb：ε ≈ −14.7 eV/阳离子，其它 C 型 RE ≈ −21",
            "Δ ≈ +6.4 eV/阳离子 → E_mix 被系统性压低",
        ],
    )

    # 9 Yb numbers
    s = blank_slide(prs)
    title_box(s, "为什么含 Yb 的 E_mix 不能信", "结构对了（mp-2814，Ia-3），是势把 Yb 算浅了")
    card(s, Inches(0.45), Inches(1.25), Inches(12.4), Inches(1.5), WHITE)
    tb = s.shapes.add_textbox(Inches(0.7), Inches(1.4), Inches(12), Inches(1.2))
    tf = tb.text_frame
    tf.word_wrap = True
    add_text(tf, "E_mix(错)  ≈  E_mix(真)  −  6.4 eV × n_Yb", size=22, bold=True, color=ACCENT, space_after=8)
    add_para(tf, "greedy 的 (ZrHfCeTmYbLu)O₂-δ：2 个 Yb、33 原子 → 仅这一项可压低约 390 meV/atom。表上这条只有 ~6 meV/atom，绝大部分是假便宜。", size=15)

    card_title_body(
        s,
        Inches(0.45),
        Inches(2.95),
        Inches(6.05),
        Inches(3.7),
        "弃用范围要分清",
        [
            "弃用：含 Yb 的 MACE E_mix 排序",
            "不弃用：Score₀、实验名单里的 Yb 配方",
            "Y 的 ε 只偏约 1.6 eV，不可与 Yb 同等处理",
            "Tm / Lu / Er 等 C 型簇在 −21，没有同样证据要弃",
        ],
        title_color=ACCENT,
    )
    card_title_body(
        s,
        Inches(6.8),
        Inches(2.95),
        Inches(6.05),
        Inches(3.7),
        "第二种势对照（已做，未换库）",
        [
            "只弛豫 10 个 C 型 RE₂O₃，未重跑 SQS",
            "CHGNet：Δε_Yb ≈ +6.35（MACE +6.43）",
            "门控 1.5 eV 未过 → 禁止换势、禁止重算全库",
            "CHGNet 还把 Gd 算飞（约 −9 eV）",
            "要修 ε_Yb：DFT 标定端元，不是再换 MP 通用势",
        ],
        title_color=TEAL,
    )

    # 10 ablation
    s = blank_slide(prs)
    title_box(s, "拟合消融：greedy 在证明「奖励绑架」，不是推荐配方", "政策目前没有实验反馈；22 条 XRD 从不进奖励")
    headers = ["设置", "greedy 摘要", "说明"]
    data = [
        ["手写奖励 + n_F", "Zr→Hf→Ce→Tm→Yb→Lu", "先验锁萤石形成剂"],
        ["−Ê_mix 全标签", "Zr→Hf→Ce→La→Yb→W", "Yb 假稳定 + Nb 标签"],
        ["去掉 Yb 训练标签", "Zr→Hf→Ce→La→W", "Yb 消失，假说成立"],
        ["再去掉 Nb 标签（池仍 16 元）", "Zr→Hf→La→Mo→W", "VEC 与 n_F 共线，泄漏"],
        ["元素池去掉 Nb/Mo/W", "Zr→Hf→Ce→La→STOP", "才回到萤石骨干"],
    ]
    top = Inches(1.2)
    # header
    hs = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.45), top, Inches(12.4), Inches(0.42))
    hs.fill.solid()
    hs.fill.fore_color.rgb = NAVY
    hs.line.fill.background()
    widths = [3.3, 4.5, 4.6]
    x = 0.45
    for w, h in zip(widths, headers):
        tb = s.shapes.add_textbox(Inches(x + 0.08), top + Inches(0.05), Inches(w - 0.1), Inches(0.35))
        add_text(tb.text_frame, h, size=13, bold=True, color=WHITE, space_after=0)
        x += w
    for i, row in enumerate(data):
        t = top + Inches(0.42 + i * 0.72)
        bgc = WHITE if i % 2 == 0 else CARD
        sh = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.45), t, Inches(12.4), Inches(0.72))
        sh.fill.solid()
        sh.fill.fore_color.rgb = bgc
        sh.line.fill.background()
        x = 0.45
        for j, (w, val) in enumerate(zip(widths, row)):
            tb = s.shapes.add_textbox(Inches(x + 0.08), t + Inches(0.14), Inches(w - 0.12), Inches(0.48))
            add_text(tb.text_frame, val, size=13, bold=(j == 0), color=INK, space_after=0)
            x += w
    tb = s.shapes.add_textbox(Inches(0.5), Inches(6.35), Inches(12.3), Inches(0.5))
    add_text(
        tb.text_frame,
        "去掉 Yb 标签后，那 4 条的 MACE「实际」E_mix 仍比无 Yb 模型预期低 100–145 meV/atom。",
        size=14,
        color=MUTED,
        space_after=0,
    )

    # 11 locked conclusions
    s = blank_slide(prs)
    title_box(s, "已经锁死的结论", "后面改代码也不应推翻这些，除非新证据针对同一假说")
    cons = [
        "全池 8% 半径门槛 / 全池 Score₀ → 纯稀土 C 型，不是萤石。",
        "盆地由实验定义（ZrHfCe+RE，n=5/6）；Score₀ 只在盆地内用。",
        "MDP 锁 Zr–Hf–Ce 是因为奖励写了 n_F，不是数据自己学出来的。",
        "半监督 P(单相) 已回退：正负例都在 ZrHfCe 上。",
        "E_mix 可当标量检查；MACE 力/坐标梯度不回传到选元素。",
        "含 Yb 的 MACE E_mix 不能信；Yb 不要从 Score₀/实验里删掉。",
        "Nb 不进枚举池。Mo/W 仍在池中，缺 CN=8 半径另记。",
        "CHGNet 修不好 Yb，禁止因此换势重算 SQS 库。",
        "没有对政策的实验反馈；可微政策未训练。",
        "Chemeleon2 不能生成无序萤石固溶体。",
    ]
    bullets(s, Inches(0.55), Inches(1.2), Inches(12.2), Inches(5.5), cons, size=16)

    # 12 use now
    s = blank_slide(prs)
    title_box(s, "现在怎么用这套框架", "能帮你在已经认准的盘子里挑，不能替你把盘子算出来")
    card_title_body(
        s,
        Inches(0.45),
        Inches(1.25),
        Inches(6.05),
        Inches(5.4),
        "现在能做（可靠边界）",
        [
            "硬门 495 上按 Γ_M 排序（可含 Yb 标签）",
            "枚举池不含 Nb；Mo/W 缺 CN=8 半径另记",
            "对不含 Yb 的候选跑 SQS+MACE：看弛豫、看相对能",
            "继续消融 / 对照实验单相在表中的位置",
            "C 型 RE₂O₃ 上换势诊断（已做完）",
        ],
        title_color=GREEN,
    )
    card_title_body(
        s,
        Inches(6.8),
        Inches(1.25),
        Inches(6.05),
        Inches(5.4),
        "现在做了会误导",
        [
            "用 E_mix / Ê_mix 在全库里做发现",
            "给含 Yb 配方排混合能名次",
            "把 greedy 路径当成推荐烧什么",
            "用 Chemeleon2 生成萤石 HEO",
            "用 22 条 XRD 学盆地外 P(单相)",
            "换 CHGNet 后整库重算 E_mix",
        ],
        title_color=RED,
    )

    # 13 next
    s = blank_slide(prs)
    title_box(s, "下一步（按优先级）", "能量侧要 DFT；政策侧要实验闭环；日常推荐已经可跑")
    nxt = [
        ("1", "日常交付", "硬门 495 的 Γ_M 表（无 Nb）。这是现在对外能讲的成分排序。"),
        ("2", "能量检查", "只对不含 Yb 的候选 SQS+MACE，不当发现引擎。"),
        ("3", "ε_Yb", "DFT 标定 C 型端元。通用 MLIP 对照已否决换势。"),
        ("4", "补标签", "若要盆地内拟合 Ê_mix，需更多不含 Yb 的 ZrHfCe+RE SQS（现在几乎只剩 TmLu 一条非 holdout）。"),
        ("5", "政策反馈", "盆地内新的 XRD 或可靠能量进奖励之后，才谈训政策。"),
        ("6", "结构层", "成分锁定后 SQS + 本体系势/DFT。不要把钙钛矿 ALIGNN 贴到萤石上。"),
    ]
    for i, (n, h, b) in enumerate(nxt):
        t = Inches(1.18 + i * 0.85)
        circ = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(0.5), t + Inches(0.08), Inches(0.42), Inches(0.42))
        circ.fill.solid()
        circ.fill.fore_color.rgb = TEAL
        circ.line.fill.background()
        nb = s.shapes.add_textbox(Inches(0.5), t + Inches(0.12), Inches(0.42), Inches(0.36))
        add_text(nb.text_frame, n, size=14, bold=True, color=WHITE, align=PP_ALIGN.CENTER, space_after=0)
        card(s, Inches(1.1), t, Inches(11.7), Inches(0.75), WHITE)
        hb = s.shapes.add_textbox(Inches(1.3), t + Inches(0.06), Inches(2.2), Inches(0.28))
        add_text(hb.text_frame, h, size=14, bold=True, color=NAVY, space_after=0)
        bb = s.shapes.add_textbox(Inches(3.5), t + Inches(0.08), Inches(9.1), Inches(0.58))
        add_text(bb.text_frame, b, size=14, color=INK, space_after=0)

    # 14 files
    s = blank_slide(prs)
    title_box(s, "主要脚本与结果位置", "仓库：SQS_MACE")
    files = [
        ("筛选 / 盆地", "scripts/he_ceramic_screen.py、he_ceramic_basin.py"),
        ("成分 MDP", "scripts/he_ceramic_backbone_rl.py  →  outputs/.../backbone_rl/"),
        ("SQS+MACE", "scripts/he_ceramic_fluorite_sqs.py"),
        ("MP 端元", "scripts/he_ceramic_mp_endmembers.py  →  data/he_ceramic/mp_endmembers/"),
        ("Ê_mix 消融", "scripts/he_ceramic_emix_surrogate.py  →  emix_surrogate/drop_yb(_rutile)/"),
        ("势对照", "scripts/he_ceramic_re2o3_mlip_compare.py  →  mlip_compare_re2o3/"),
        ("描述符+实验", "data/he_ceramic/element_properties.json"),
        ("盆地排名+相关", "exp_basin_score0/ranked_score0_joint_cn8.csv；corr_score0_vs_descriptors_cn8.csv"),
    ]
    for i, (a, b) in enumerate(files):
        t = Inches(1.2 + i * 0.65)
        card(s, Inches(0.5), t, Inches(12.3), Inches(0.58), WHITE)
        ta = s.shapes.add_textbox(Inches(0.7), t + Inches(0.12), Inches(2.6), Inches(0.38))
        add_text(ta.text_frame, a, size=14, bold=True, color=TEAL, space_after=0)
        tb = s.shapes.add_textbox(Inches(3.4), t + Inches(0.12), Inches(9.2), Inches(0.38))
        add_text(tb.text_frame, b, size=13, color=INK, space_after=0)

    # 15 close
    s = prs.slides.add_slide(prs.slide_layouts[6])
    bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, prs.slide_height)
    bg.fill.solid()
    bg.fill.fore_color.rgb = NAVY
    bg.line.fill.background()
    acc = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(0.18), prs.slide_height)
    acc.fill.solid()
    acc.fill.fore_color.rgb = TEAL
    acc.line.fill.background()
    tb = s.shapes.add_textbox(Inches(0.7), Inches(2.0), Inches(12), Inches(1.0))
    add_text(tb.text_frame, "一句话", size=18, color=RGBColor(0xC5, 0xD5, 0xD5), space_after=0)
    tb = s.shapes.add_textbox(Inches(0.7), Inches(2.6), Inches(12), Inches(2.4))
    tf = tb.text_frame
    tf.word_wrap = True
    add_text(
        tf,
        "实验圈定萤石盘子，Score₀ 在盘子里挑；\nSQS+MACE 是检查，不是发现引擎。",
        size=28,
        bold=True,
        color=WHITE,
        space_after=12,
    )
    add_para(tf, "含 Yb 的混合能先放下。政策还没有实验闭环。", size=18, color=RGBColor(0xC5, 0xD5, 0xD5))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    try:
        prs.save(str(OUT))
        print(f"Wrote {OUT}")
    except PermissionError:
        alt = OUT.with_name(OUT.stem + "_n56.pptx")
        prs.save(str(alt))
        print(f"Wrote {alt} (close the original PPT if you want it overwritten)")


if __name__ == "__main__":
    make()
