"""Editable PowerPoint for the composition-screening funnel (methods chapter).

Shapes + text boxes only — no baked-in PNG. Regenerate with:

    python scripts/make_composition_screening_pptx.py
"""

from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "paper" / "figures" / "fig_composition_screening.pptx"

NAVY = RGBColor(0x1B, 0x3A, 0x5F)
INK = RGBColor(0x1A, 0x23, 0x32)
MUTED = RGBColor(0x5A, 0x66, 0x75)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
BLUE = RGBColor(0x2F, 0x6D, 0xB5)
BLUE_EDGE = RGBColor(0x1E, 0x4F, 0x8A)
GREEN = RGBColor(0x2F, 0x8A, 0x4E)
GREEN_SOFT = RGBColor(0xE8, 0xF5, 0xEC)
YELLOW = RGBColor(0xC9, 0xA2, 0x27)
YELLOW_SOFT = RGBColor(0xFB, 0xF3, 0xD8)
RED = RGBColor(0xC4, 0x47, 0x3A)
RED_SOFT = RGBColor(0xFB, 0xE9, 0xE7)
PILL = RGBColor(0xE8, 0xF1, 0xFB)
GRID = RGBColor(0xC5, 0xCD, 0xD6)
FONT = "Arial"


def set_run_font(run, size=14, bold=False, color=INK, font=FONT):
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    rPr = run._r.get_or_add_rPr()
    ea = rPr.find(qn("a:ea"))
    if ea is None:
        ea = rPr.makeelement(qn("a:ea"), {})
        rPr.append(ea)
    ea.set("typeface", "Microsoft YaHei")


def fill_shape(sh, color, line=None):
    sh.fill.solid()
    sh.fill.fore_color.rgb = color
    if line is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = line
        sh.line.width = Pt(1.0)


def textbox(slide, l, t, w, h, lines, *, size=12, bold=False, color=INK, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE):
    tb = slide.shapes.add_textbox(l, t, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.auto_size = None
    try:
        tf.paragraphs[0].alignment = align
    except Exception:
        pass
    # vertical anchor via bodyPr
    bodyPr = tf._txBody.find(qn("a:bodyPr"))
    if bodyPr is not None:
        bodyPr.set("anchor", {MSO_ANCHOR.TOP: "t", MSO_ANCHOR.MIDDLE: "ctr", MSO_ANCHOR.BOTTOM: "b"}[anchor])
    first = True
    for line in lines:
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.alignment = align
        p.space_after = Pt(2)
        run = p.add_run()
        run.text = line
        set_run_font(run, size=size, bold=bold if first and len(lines) == 1 else bold, color=color)
    # re-bold first line if multi-line title style requested separately
    return tb


def multilines(slide, l, t, w, h, rows, *, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE):
    """rows: list of (text, size, bold, color)."""
    tb = slide.shapes.add_textbox(l, t, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    bodyPr = tf._txBody.find(qn("a:bodyPr"))
    if bodyPr is not None:
        bodyPr.set("anchor", {MSO_ANCHOR.TOP: "t", MSO_ANCHOR.MIDDLE: "ctr", MSO_ANCHOR.BOTTOM: "b"}[anchor])
    for i, (text, size, bold, color) in enumerate(rows):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(3)
        run = p.add_run()
        run.text = text
        set_run_font(run, size=size, bold=bold, color=color)
    return tb


def rounded(slide, l, t, w, h, fill, line=GRID, adjust=0.12):
    sh = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, l, t, w, h)
    fill_shape(sh, fill, line)
    try:
        sh.adjustments[0] = adjust
    except Exception:
        pass
    return sh


def trapezoid_band(slide, l, t, w, h, fill, invert=False):
    """Horizontal trapezoid used as a funnel band (short edge at bottom if not invert)."""
    sh = slide.shapes.add_shape(MSO_SHAPE.TRAPEZOID, l, t, w, h)
    fill_shape(sh, fill, WHITE)
    sh.line.color.rgb = WHITE
    sh.line.width = Pt(2.5)
    # adjustment: fraction of half-width cut on top
    try:
        sh.adjustments[0] = 0.18 if not invert else 0.18
    except Exception:
        pass
    if invert:
        sh.rotation = 180
    return sh


def chip(slide, l, t, w, h, fill, rows):
    rounded(slide, l, t, w, h, fill, GRID)
    multilines(slide, l + Inches(0.08), t + Inches(0.06), w - Inches(0.16), h - Inches(0.1), rows, align=PP_ALIGN.CENTER)


def pill(slide, cx, cy, text, w=Inches(2.2), h=Inches(0.42)):
    l = cx - w / 2
    t = cy - h / 2
    rounded(slide, l, t, w, h, PILL, BLUE_EDGE, adjust=0.2)
    textbox(slide, l, t, w, h, [text], size=14, bold=True, color=NAVY)


def side_badge(slide, l, t, w, h, fill, lines):
    rounded(slide, l, t, w, h, fill, fill, adjust=0.15)
    # vertical text via individual lines (rotation of textbox)
    tb = slide.shapes.add_textbox(l, t, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    bodyPr = tf._txBody.find(qn("a:bodyPr"))
    if bodyPr is not None:
        bodyPr.set("anchor", "ctr")
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = PP_ALIGN.CENTER
        p.space_after = Pt(2)
        run = p.add_run()
        run.text = line
        set_run_font(run, size=11, bold=True, color=WHITE)
    # rotate the text box 270 deg around center — python-pptx sets shape.rotation
    tb.rotation = 270.0
    return tb


def add_table_slide(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, prs.slide_height)
    fill_shape(bg, WHITE)

    textbox(
        slide,
        Inches(0.5),
        Inches(0.28),
        Inches(12.3),
        Inches(0.45),
        ["Top 10 by Γ_M (ranking set 98 = 97 + ZrHfCeYSm)"],
        size=22,
        bold=True,
        color=NAVY,
        align=PP_ALIGN.LEFT,
        anchor=MSO_ANCHOR.TOP,
    )
    textbox(
        slide,
        Inches(0.5),
        Inches(0.72),
        Inches(12.3),
        Inches(0.32),
        ["Methods chapter · XRD does not rewrite ranks · YSm force-merged for Fig. 2 only"],
        size=12,
        color=MUTED,
        align=PP_ALIGN.LEFT,
        anchor=MSO_ANCHOR.TOP,
    )

    headers = ["Rank", "Composition", "Cluster", "Γ_M", "ρ_C", "XRD"]
    rows = [
        ["1", "ZrHfCeYYb", "ZrHfCeY+RE", "0.082", "0.45", "single"],
        ["2", "ZrHfCeYEr", "ZrHfCeY+RE", "0.079", "0.92", "single"],
        ["3", "ZrHfCeYHo", "ZrHfCeY+RE", "0.078", "0.90", "untested"],
        ["4", "ZrHfCeYDy", "ZrHfCeY+RE", "0.076", "0.95", "single"],
        ["5", "ZrCeYErYb", "ZrCe+Y", "0.075", "0.80", "untested"],
        ["6", "ZrCeYHoYb", "ZrCe+Y", "0.073", "0.70", "untested"],
        ["7", "ZrCeYDyYb", "ZrCe+Y", "0.072", "0.49", "untested"],
        ["8", "ZrHfCeYSm*", "Zr+La", "0.072", "1.05", "single"],
        ["9", "ZrHfCeYLa", "ZrHfCe+La", "0.070", "0.83", "secondary"],
        ["10", "ZrCeYGdYb", "ZrCe+Y", "0.070", "0.61", "untested"],
    ]
    ncols = len(headers)
    nrows = 1 + len(rows)
    table_shape = slide.shapes.add_table(nrows, ncols, Inches(0.5), Inches(1.2), Inches(12.3), Inches(5.4))
    table = table_shape.table
    widths = [1.0, 2.6, 2.4, 1.5, 1.5, 2.0]
    for i, w in enumerate(widths):
        table.columns[i].width = Inches(w)

    for j, h in enumerate(headers):
        cell = table.cell(0, j)
        cell.text = h
        for p in cell.text_frame.paragraphs:
            p.alignment = PP_ALIGN.CENTER
            for run in p.runs:
                set_run_font(run, size=13, bold=True, color=WHITE)
        cell.fill.solid()
        cell.fill.fore_color.rgb = NAVY

    for i, row in enumerate(rows, start=1):
        for j, val in enumerate(row):
            cell = table.cell(i, j)
            cell.text = val
            for p in cell.text_frame.paragraphs:
                p.alignment = PP_ALIGN.CENTER
                for run in p.runs:
                    set_run_font(run, size=12, bold=False, color=INK)
            cell.fill.solid()
            cell.fill.fore_color.rgb = WHITE if i % 2 else RGBColor(0xF4, 0xF7, 0xFA)

    textbox(
        slide,
        Inches(0.5),
        Inches(6.85),
        Inches(12.3),
        Inches(0.4),
        ["* ZrHfCeYSm has ρ_C = 1.05 (outside the ellipse) and is merged only for Fig. 2."],
        size=11,
        color=MUTED,
        align=PP_ALIGN.LEFT,
        anchor=MSO_ANCHOR.TOP,
    )


def make_funnel_slide(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, prs.slide_height)
    fill_shape(bg, WHITE)

    # Title
    textbox(
        slide,
        Inches(0.4),
        Inches(0.18),
        Inches(12.5),
        Inches(0.45),
        ["Composition Screening"],
        size=26,
        bold=True,
        color=NAVY,
    )
    textbox(
        slide,
        Inches(0.4),
        Inches(0.58),
        Inches(12.5),
        Inches(0.32),
        ["Fluorite AO₂  |  Fm-3m  |  Equimolar Five-Component Oxides"],
        size=13,
        color=MUTED,
    )

    # Funnel bands as stacked trapezoids (approximate narrowing via width)
    # Top blue
    band1 = slide.shapes.add_shape(MSO_SHAPE.TRAPEZOID, Inches(2.6), Inches(1.0), Inches(8.6), Inches(2.35))
    fill_shape(band1, BLUE, WHITE)
    band1.line.color.rgb = WHITE
    band1.line.width = Pt(2)
    try:
        band1.adjustments[0] = 0.12
    except Exception:
        pass
    band1.rotation = 180  # wide on top

    # Mid yellow
    band2 = slide.shapes.add_shape(MSO_SHAPE.TRAPEZOID, Inches(3.35), Inches(3.25), Inches(7.1), Inches(2.15))
    fill_shape(band2, YELLOW, WHITE)
    band2.line.color.rgb = WHITE
    band2.line.width = Pt(2)
    try:
        band2.adjustments[0] = 0.12
    except Exception:
        pass
    band2.rotation = 180

    # Bottom red
    band3 = slide.shapes.add_shape(MSO_SHAPE.TRAPEZOID, Inches(4.15), Inches(5.3), Inches(5.5), Inches(1.7))
    fill_shape(band3, RED, WHITE)
    band3.line.color.rgb = WHITE
    band3.line.width = Pt(2)
    try:
        band3.adjustments[0] = 0.14
    except Exception:
        pass
    band3.rotation = 180

    # Side badges (horizontal labels to stay editable without rotation issues)
    def badge(l, t, h, fill, title):
        rounded(slide, l, t, Inches(1.55), h, fill, fill)
        textbox(slide, l, t, Inches(1.55), h, title, size=11, bold=True, color=WHITE)

    badge(Inches(0.35), Inches(1.35), Inches(1.6), GREEN, ["Composition", "Screening"])
    badge(Inches(0.35), Inches(3.55), Inches(1.5), YELLOW, ["Synthesizability"])
    badge(Inches(0.35), Inches(5.45), Inches(1.4), RED, ["Thermal-Transport", "Assessment"])

    # ---- Tier 1 content ----
    rounded(slide, Inches(4.15), Inches(1.12), Inches(5.5), Inches(0.95), WHITE, RGBColor(0x8F, 0xA3, 0xB8))
    multilines(
        slide,
        Inches(4.25),
        Inches(1.15),
        Inches(5.3),
        Inches(0.9),
        [
            ("Candidate composition space", 10, False, MUTED),
            ("Zr  Hf  Ce  Y  La   ·   Sm  Gd  Dy  Ho  Er   ·   Yb", 12, True, NAVY),
        ],
    )

    rounded(slide, Inches(5.35), Inches(2.12), Inches(3.1), Inches(0.34), WHITE, GRID)
    textbox(slide, Inches(5.35), Inches(2.12), Inches(3.1), Inches(0.34), ["C(11,5) = 462"], size=13, bold=True, color=NAVY)

    chip(
        slide,
        Inches(3.0),
        Inches(2.55),
        Inches(3.35),
        Inches(0.72),
        GREEN_SOFT,
        [
            ("Shannon CN = 8", 11, True, INK),
            ("Pool definition (no radius cut)", 10, False, MUTED),
            ("Excluded: Nb, Mo, W, Lu, Tm", 10, False, MUTED),
        ],
    )
    chip(
        slide,
        Inches(6.9),
        Inches(2.55),
        Inches(3.35),
        Inches(0.72),
        GREEN_SOFT,
        [
            ("Hard gate: must contain Ce", 11, True, INK),
            ("n_F = #{Zr,Hf,Ce} is a label only", 10, False, MUTED),
            ("Passers: 210", 10, False, MUTED),
        ],
    )
    pill(slide, Inches(6.9), Inches(3.42), "210 Candidates")

    # ---- Tier 2 ----
    chip(
        slide,
        Inches(3.55),
        Inches(3.65),
        Inches(6.7),
        Inches(0.95),
        YELLOW_SOFT,
        [
            ("Charge-compensating δ = ½(n − n_F)/n on defect-fluorite SQS", 11, True, INK),
            ("ΔH_HEO = ε_SQS − (1/n) Σ ε_i", 11, False, MUTED),
            ("ρ_C = (1/√2) √[(σ_Ei/w_σ)² + (ΔH_HEO/w_H)²]", 11, False, MUTED),
        ],
    )
    chip(
        slide,
        Inches(3.55),
        Inches(4.7),
        Inches(3.15),
        Inches(0.72),
        YELLOW_SOFT,
        [
            ("w_σ = median = 58.1 meV", 10, True, INK),
            ("w_H = 2 k_B T = 219 meV", 10, False, MUTED),
            ("(1000 °C hold)", 10, False, MUTED),
        ],
    )
    chip(
        slide,
        Inches(7.1),
        Inches(4.7),
        Inches(3.15),
        Inches(0.72),
        YELLOW_SOFT,
        [
            ("Ellipse cut: ρ_C < 1", 10, True, INK),
            ("205 of 210 enter plane", 10, False, MUTED),
            ("Passers: 97", 10, False, MUTED),
        ],
    )
    pill(slide, Inches(6.9), Inches(5.55), "97 Candidates")

    # ---- Tier 3 ----
    chip(
        slide,
        Inches(4.35),
        Inches(5.85),
        Inches(5.1),
        Inches(0.85),
        RED_SOFT,
        [
            ("Rank ρ_C passers by Γ_M (descending)", 11, True, INK),
            ("Γ_M = Σ x_i (1 − M_i / M̄)²", 11, False, MUTED),
            ("Size disorder SD mapped; does not rewrite rank", 10, False, MUTED),
        ],
    )

    rounded(slide, Inches(5.15), Inches(6.85), Inches(3.5), Inches(0.42), GREEN, GREEN)
    textbox(slide, Inches(5.15), Inches(6.85), Inches(3.5), Inches(0.42), ["Top-10 Candidates"], size=14, bold=True, color=WHITE)

    textbox(
        slide,
        Inches(0.4),
        Inches(7.2),
        Inches(12.5),
        Inches(0.28),
        [
            "XRD does not rewrite ranks.  ρ_C does not set a radius floor; Γ_M does not rewrite synthesizability.  "
            "Ranking set 98 = 97 + ZrHfCeYSm (Fig. 2)."
        ],
        size=10,
        color=MUTED,
        align=PP_ALIGN.LEFT,
        anchor=MSO_ANCHOR.TOP,
    )


def make():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    make_funnel_slide(prs)
    add_table_slide(prs)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(OUT)
    print(OUT)


if __name__ == "__main__":
    make()
