"""萤石 HEO 方法章 Word。

``docs/萤石HEO分层筛选_方法.docx`` 以手工修改稿为准。
默认不再整篇重写。以后只在对应段落增删改，其余段落保持不动。
整篇重写会盖掉手工修改，仅在明确要求时使用 ``--rebuild``。
"""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "萤石HEO分层筛选_方法.docx"
FIG = ROOT / "docs" / "paper" / "figures"
DICKS_FIG = FIG / "dicks"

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
        set_run(run, size=16 if level == 1 else 13, bold=True, color=NAVY)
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
        add_text(p, h, size=10, bold=True, color=RGBColor(0xFF, 0xFF, 0xFF))
        shade_header(cell)
    for r, row in enumerate(rows):
        for i, val in enumerate(row):
            cell = table.rows[r + 1].cells[i]
            cell.text = ""
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            add_text(p, str(val), size=10)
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


def save_doc(doc: Document) -> Path:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    try:
        doc.save(OUT)
        path = OUT
    except PermissionError:
        path = OUT.with_name(OUT.stem + "_new" + OUT.suffix)
        try:
            doc.save(path)
        except PermissionError:
            path = ROOT / "docs" / "paper" / (OUT.stem + OUT.suffix)
            path.parent.mkdir(parents=True, exist_ok=True)
            try:
                doc.save(path)
            except PermissionError:
                path = path.with_name(path.stem + "_最新" + path.suffix)
                doc.save(path)
        print(f"{OUT.name} is open; wrote {path}")
    else:
        print(f"Wrote {path}")
    return path


def make() -> Path:
    doc = Document()
    set_document_defaults(doc)

    t = doc.add_paragraph()
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    t.paragraph_format.space_after = Pt(6)
    add_text(t, "材料与方法", size=18, bold=True, color=NAVY)

    sub = doc.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    style_paragraph(sub, space_after=14, first_line=False)
    add_text(
        sub,
        "先图后文  ·  图 1 可合成性 ρ_C  ·  图 2 Γ_r–Γ_M  ·  图 3 Γ_M 前十",
        size=10,
        color=MUTED,
    )

    body(
        doc,
        "缺陷萤石等摩尔五元高熵氧化物（HEO）的筛选按三步实验设置进行，分别对应图 1、图 2 与图 3。"
        "第一步在电荷补偿化学计量的立方萤石特殊准随机结构（SQS）上计算可合成性距离 ρ_C，切 ρ_C≤1。"
        "第二步只保留过关组成，在无量纲 (Γ_r, Γ_M) 平面上展示；簇名沿用标准化 (SD, Γ_M) 上的 Ward 划分。"
        "第三步按阳离子质量反差 Γ_M 降序，只列前十。"
        "成分门只强制含 Ce。ρ_C 不定半径下沿，Γ_M 不定可合成性；本工作 XRD 单相不是 ρ=1 的必要条件。",
    )

    heading(doc, "图 1  可合成性平面", level=2)
    add_figure(
        doc,
        DICKS_FIG / "dicks_C_sigma_vs_dH.png",
        "图 1  补偿 δ 萤石 SQS 上的可合成性平面。横轴为混合焓 ΔH_HEO，纵轴为阳离子局域能量无序 σ_Ei。"
        "金色曲线为 ρ_C=1（w_H=2 k_B T=219 meV；w_σ 由文献可合成锚点 ZrHfCeYGd 反解为 85.7 meV）。"
        "星号标该锚点。曲线内按 n_F 分色；灰色点 ρ_C>1。",
        width_cm=15.2,
    )
    body(
        doc,
        "图 1 按下列流程得到。目标格子为立方萤石 Fm-3m。阳离子配位数 8，氧配位数 4。"
        "离子半径取 Shannon 修订有效离子半径的 CN=8 栏 [1]。"
        "本工作表中 Zr4+ 为 0.84 Å、Hf4+ 为 0.83 Å、Ce4+ 为 0.97 Å。"
        "元素池为 Zr, Hf, Ce, Y, La, Sm, Gd, Dy, Ho, Er, Yb。"
        "Nb 不进枚举（一元 NbO2 为金红石型）。Mo、W 无 CN=8 半径，不编造。Lu、Tm 按池定义移出。"
        "等摩尔五元组合数为 C(11,5)=462。进入能量计算的组成必须含 Ce [3–5]。不含 Ce 的 252 条不过门，余 210 条。"
        "记 n_F 为配方中 Zr、Hf、Ce 的个数，过门组成 n_F=1、2、3 分别为 70、112、28 条。n_F 是基体标签，不是硬门。",
    )
    body(
        doc,
        "池内 Zr、Hf、Ce 取 +4，Y 与稀土取 +3。电荷补偿空位按 Kröger–Vink 计量 [8]",
    )
    formula(doc, "δ = ½ x_{+3} = ½ (n − n_F) / n")
    body(
        doc,
        "五元时 n_F=3、2、1 对应 δ=0.20、0.30、0.40，即 O/M=1.80、1.70、1.60。"
        "图 1 的两个轴全部在这一补偿化学计量的缺陷萤石上计算。δ 不写入成分门。",
        first_line=False,
    )
    body(
        doc,
        "无序固溶体用特殊准随机结构表示 [14]。萤石从 Fm-3m 常规胞出发，初始边长",
    )
    formula(doc, "a = (4/√3) (r̄ + 1.38 Å)")
    body(
        doc,
        "其中 r̄ 为 Shannon CN=8 阳离子半径的等摩尔平均，1.38 Å 为 O2− 的 CN=4 半径 [1]。"
        "五元超胞取 5×1×1 常规胞阵列，20 个阳离子、每种 4 份。"
        "满氧时 40 个氧；补偿空位后为 36、34 或 32 个氧。"
        "每种组成在等摩尔阳离子标签上打乱 400 次。近邻对取最短阳离子–阳离子距离的 1.15 倍以内。"
        "记对数为 N，随机固溶期望为 N_aa^0 = x_a² N、N_ab^0 = 2 x_a x_b N。保留 S = Σ_ab (N_ab − N_ab^0)² 最小的占位。"
        "该目标与 Zunger 等的特殊准随机结构一致：有限超胞的近邻对统计去贴近随机固溶 [14]。"
        "Yang 等在 Fm-3m 超胞上用 SQS 填充 Ce–稀土阳离子亚晶格，氧空位按非化学计量另放，不并入阳离子关联 [21]。"
        "Duan 等用 SQS 萤石超胞计算 (Bi,W,Gd,A,B)O2−δ 的混合焓，并以此筛选可合成组成 [22]。"
        "缺阴离子萤石衍生物的计算综述把阳离子与氧空位的径向关联都匹配到随机固溶 [23]；"
        "本工作只对阳离子第一近邻最小化 S。"
        "随机流由种子 0 按组成派生。空位在满氧胞上去掉 round(N_cation δ) 个氧，使空位彼此尽量远离，不另做氧的准随机搜索。",
        first_line=False,
    )
    body(
        doc,
        "能量用 MACE-MPA-0 的 medium 模型，128 通道，球谐最高阶 L=1，计算精度 float64 [18]。"
        "结构用 ASE 的 LBFGS 做全胞弛豫：Fréchet 胞滤波器放开全部应变，不锁立方。"
        "力阈值 0.05 eV/Å，步数上限 80。能量是 0 K 势能。端元、二元基态与五元 SQS 使用同一套设置。",
    )
    body(
        doc,
        "图 1 横轴为补偿 δ 萤石 SQS 相对二元氧化物基态的混合焓 ΔH_HEO [19]。"
        "二元基态对齐到每阳离子 AO2 化学计量",
    )
    formula(doc, "ε = E / n_cat + (n_ox / n_cat − 2) · ½ E_O2")
    formula(doc, "ΔH_HEO = ε_SQS − (1/n) Σ_i ε_i")
    body(
        doc,
        "ΔH_HEO 带符号，不铰链。图 1 纵轴为同一套 SQS 的阳离子局域能量标准差 σ_Ei [19]。"
        "MACE 给出每个原子的能量，氧不计入。对每种阳离子取其超胞内能量的总体标准差，再对阳离子种类取平均。"
        "两轴合成到原点的无量纲距离 [19]",
        first_line=False,
    )
    formula(doc, "ρ_C = (1/√2) [ (σ_Ei / w_σ)² + (ΔH_HEO / w_H)² ]^{1/2}")
    body(
        doc,
        "权重不照搬 Dicks 等使实验化合物 (Hf,Sn,Ti,Zr)O2 的 ρ=1 的锚点 [19]："
        "本池不含 Sn、Ti，不能把别人的 ρ=1 搬过来。"
        "焓权 w_H 取保温温度下的 Metropolis 因子 [13]。"
        "Metropolis 等在正则系综抽样中，能量升高 ΔE 的试探构型以",
        first_line=False,
    )
    formula(doc, "P = exp(−ΔE / k_B T)")
    body(
        doc,
        "被接受；能量不升高则 P=1。"
        "本工作把补偿 δ 萤石相对二元基态的混合焓 ΔH_HEO 读成这一 ΔE：正焓表示固溶相对端元升高，负焓表示放热。"
        "于是 P 给出该 0 K 正焓在温度 T 下仍被热库接受的相对频次。这是焓尺，不是合成过程的蒙特卡洛。"
        "T 取保温 T_hold=1000 °C（1273 K），k_B T=109.7 meV，不用烧结峰值 1500 °C："
        "描述符对应保温可驻留的固溶，不是瞬间烧成。ΔH_HEO ≤ 0 时 P=1。",
        first_line=False,
    )
    body(
        doc,
        "正焓取三档。第一档 ΔH=k_B T，P=e^{−1}≈0.37，是热激发的典型尺度；"
        "第三档 ΔH=3 k_B T，P=e^{−3}≈0.05，已是稀有涨落。"
        "也不用等摩尔五元的构型熵补偿 k_B T ln 5 ≈ 177 meV：TΔS 抵的是平均混合焓，不定正焓尾巴的接受率。"
        "第二档 ΔH=2 k_B T，P=e^{−2}≈0.14，比典型热激发严一档、高于稀有事件；"
        "同时 2 k_B T=219.4 meV 与池中位焓 227 meV 同量级。故取 w_H=2 k_B T。"
        "图 1 金色曲线 ρ_C=1 在纯焓轴上的截距为 √2 w_H ≈ 310 meV，不是 219 meV。"
        "P 只定 w_H，不单独当过关切；ρ_C 仍用带符号的 ΔH_HEO，不铰链。",
    )
    body(
        doc,
        "无序权 w_σ 不用池中位数（中位为 58.1 meV，仅作对照）。"
        "在固定 w_H=2 k_B T 下，取文献报道可合成等摩尔萤石 ZrHfCeYGd"
        "（Gild 等 HEFO7B；Wright 等同一阳离子组合的高熵变体）[4,5] 为锚点，解",
    )
    formula(doc, "w_σ = σ_Ei^{YGd} / [2 − (ΔH_HEO^{YGd} / w_H)²]^{1/2}")
    body(
        doc,
        "使该点 ρ_C=1，得 w_σ=85.7 meV。"
        "锚的是文献可合成性，不是本工作 XRD 单相证明；本工作该组成 XRD 为多相，"
        "说明 ρ 筛的是相对可合成性距离，不代替工艺与物相判决。"
        "过关取 ρ_C≤1，故锚点本身过关。"
        "过门 210 条中 205 条有完整能量，进入图 1；缺 σ_Ei 的 5 条不画。"
        "曲线上及以内 129 条过关（n_F=1/2/3 为 24/78/27）。"
        "ZrHfCeYSm 现为 ρ_C=0.89，不再手并。"
        "Yb 进入名次；C 型 Yb2O3 基态偏高，含 Yb 配方的 |ΔH_HEO| 会被低估。",
        first_line=False,
    )

    heading(doc, "图 2  尺寸无序–质量无序", level=2)
    add_figure(
        doc,
        DICKS_FIG / "dicks_C_gamma_r_vs_gamma_M.png",
        "图 2  方案 C 过关组成的尺寸无序–质量无序散点。横轴为 Γ_r，纵轴为 Γ_M。"
        "两点均无量纲。着色沿用在标准化 (SD, Γ_M) 上的 Ward 簇名。不画椭圆，不按 n_F 着色。",
        width_cm=15.2,
    )
    body(
        doc,
        "图 1 切完之后，按下列流程得到图 2。只保留 ρ_C≤1 的 129 条。"
        "横轴为阳离子半径反差，与纵轴同一形式 [7,20]",
    )
    formula(doc, "Γ_r = Σ_i x_i (1 − r_i / r̄)²")
    formula(doc, "Γ_M = Σ_i x_i (1 − M_i / M̄)²")
    body(
        doc,
        "等摩尔时 x_i=1/5。半径取 Shannon CN=8。"
        "Γ_r=(δ_r/100)²，Γ_M=(δ_M/100)²；δ_r、δ_M 为相对 RMS 错配百分数。"
        "半径样本标准差 SD=[1/(n−1) Σ_i (r_i−r̄)²]^{1/2}，单位为 Å，只用于成簇，不作为图 2 的轴。"
        "Γ_M 越大，质量涨落引起的声子散射越强，晶格热导倾向越低。单位不是 W·m⁻¹·K⁻¹。"
        "图 2 不以 Γ_r 为排序量，也不回写 ρ_C。名次放到图 3。",
        first_line=False,
    )
    body(
        doc,
        "成簇在标准化后的 (SD, Γ_M) 上做 Ward 层次聚合，图 2 只换显示坐标。"
        "k 取轮廓系数最大、且最小簇不少于 5 条的值，得 k=6（轮廓系数 0.563）。"
        "先成簇，再按宿主与元素出现率命名：ZrHfCeY+RE（7 条，含锚点 YGd 与 YSm/YLa，Γ_M 中位 0.076）；"
        "ZrCe+Y（12 条）；Zr+La（27 条）；ZrHfCe+La（5 条）；Ce+Y（5 条）；Ce+Sm（4 条）；"
        "HfCe+La（12 条）；Ce/HfCe（23 条）；其余为混合带（34 条）。"
        "其中 ZrCeYLaYb 由 ZrCe+Y 并入 Zr+La。"
        "Γ_M 是质量散射代理，不是实测热导。",
    )

    heading(doc, "图 3  质量无序前十", level=2)
    add_figure(
        doc,
        FIG / "fig6_gamma_M_bars.png",
        "图 3  方案 C 过关组成按质量无序 Γ_M 降序的前十。横轴为 Mass disorder。"
        "配色与图 2 的簇一致：蓝 ZrHfCeY+RE，绿 ZrCe+Y，朱红 Zr+La，酒红 ZrHfCe+La。无标题。",
        width_cm=15.2,
    )
    body(
        doc,
        "图 2 切完之后，按下列流程得到图 3。129 条过关组成按 Γ_M 降序，只画前十，不画其余 119 条。"
        "条形颜色沿用图 2 的簇，不另做一次聚类，也不按 n_F 分色。"
        "Klemens 质量涨落散射随 Γ_M 增强，晶格热导倾向降低 [7]。单位不是 W·m⁻¹·K⁻¹。"
        "前四为 ZrHfCeY+RE（Yb/Er/Ho/Dy），Γ_M=0.082–0.076。"
        "第 6 为锚点 ZrHfCeYGd（ρ_C=1）。第 9 为 ZrHfCeYSm。"
        "短名单不问 XRD，也不回写 ρ_C。Γ_M 是质量散射代理，不是实测热导。",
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
        "表 1  图 3 过关名单按 Γ_M 降序的前十。",
    )

    heading(doc, "参考文献", level=2)
    refs = [
        "[1] Shannon R D. Revised effective ionic radii and systematic studies of interatomic distances in halides and chalcogenides. Acta Crystallogr A, 1976, 32: 751–767.",
        "[3] Djenadic R, Sarkar A, Clemens O, Loho C, Botros M, Chakravadhanula V S K, Kübel C, Bhattacharya S S, Gandhi A S, Hahn H. Multicomponent equiatomic rare earth oxides. Mater Res Lett, 2017, 5(2): 102–109.",
        "[4] Gild J, Samiee M, Braun J L, Harrington T, Vega H, Hopkins P E, Vecchio K, Luo J. High-entropy fluorite oxides. J Eur Ceram Soc, 2018, 38(10): 3578–3584.",
        "[5] Wright A J, Wang Q, Huang C Y, Nieto A, Chen R, Luo J. From high-entropy ceramics to compositionally-complex ceramics: A case study of fluorite oxides. J Eur Ceram Soc, 2020, 40(5): 2120–2129.",
        "[7] Klemens P G. The scattering of low-frequency lattice waves by static imperfections. Proc Phys Soc A, 1955, 68: 1113–1128.",
        "[8] Kröger F A, Vink H J. Relations between the concentrations of imperfections in crystalline solids. Solid State Phys, 1956, 3: 307–435.",
        "[13] Metropolis N, Rosenbluth A W, Rosenbluth M N, Teller A H, Teller E. Equation of state calculations by fast computing machines. J Chem Phys, 1953, 21(6): 1087–1092.",
        "[14] Zunger A, Wei S-H, Ferreira L G, Bernard J E. Special quasirandom structures. Phys Rev Lett, 1990, 65(3): 353–356.",
        "[18] Batatia I, Kovács D P, Simm G N C, Ortner C, Csányi G. MACE: Higher order equivariant message passing neural networks for fast and accurate force fields. Advances in Neural Information Processing Systems, 2022, 35: 11423–11436.",
        "[19] Dicks O A, Aamlid S S, Hallas A M, Rottler J. Expanding the search space of high entropy oxides and predicting synthesizability using machine learning interatomic potentials. Comput Mater Sci, 2026: 114581. arXiv:2508.13389.",
        "[20] Song C, Zhao Y, Chen J, Yan Z, Laima S, Xue G, Chou Z, Zhao H, Deng Y, Dang S, Wang D, Liu D, Li C, Zhang J, Lin T, Zhao H, Zhang S, Guo J, Li H, Xu X. Turbulent-centrifugal-spun ceramic aerogels with elemental difference maximization design for thermal protection over 2000 K in air. Sci Adv, 2026, 12: eaee9953.",
        "[21] Yang B E, Almishal S S I, Ayyagari S V G, Caucci M K, Bejger G, Rost C M, Alem N, Sinnott S B, Maria J-P. Resolving structural transitions in lanthanide high-entropy oxides. arXiv:2512.03881, 2025.",
        "[22] Duan X, Zhao J, Li Z, Song S, Zhou N, He X, Fan J, Xu P, Tian B, Du Y. Synergistic electron density and oxygen defect regulation in fluorite high-entropy oxides for superior ionizing radiation shielding. Rare Met, 2026. doi:10.1002/rar2.70231.",
        "[23] Kocevski V, Pilania G, Uberuaga B P. Modeling disorder in pyrochlores and other anion-deficient fluorite structural derivative oxides. Front Chem, 2021, 9: 712543.",
    ]
    for r in refs:
        body(doc, r, first_line=False)

    note = doc.add_paragraph()
    style_paragraph(note, first_line=False, space_before=6)
    add_text(
        note,
        "口径：先图后文。图 1 切 ρ_C≤1（129 条；w_σ 由 ZrHfCeYGd 锚点反解）。"
        "图 2 以 (Γ_r, Γ_M) 展示过关名单，簇名来自 (SD, Γ_M)。图 3 按 Γ_M 列前十。不写 XRD 验证过程。Γ_M 不定可合成性。",
        size=10,
        color=MUTED,
    )

    return save_doc(doc)


if __name__ == "__main__":
    import sys

    if "--rebuild" not in sys.argv:
        raise SystemExit(
            "docs/萤石HEO分层筛选_方法.docx 以手工修改稿为准，"
            "不整篇重写。请只改对应段落；确需从头生成时加 --rebuild。"
        )
    make()
