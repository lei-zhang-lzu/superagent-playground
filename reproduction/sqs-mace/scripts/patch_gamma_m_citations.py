"""Insert Γ_M phonon-scattering citations into the edited methods Word.

Loads ``docs/萤石HEO分层筛选_方法.docx`` and only:
- extends the short Γ_M sentence
- adds [24–27] beside the existing Klemens citation in the Fig. 3 paragraph
- appends references [24]–[27] after [23]

    python scripts/patch_gamma_m_citations.py
"""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "docs" / "萤石HEO分层筛选_方法.docx"

EXTRA = (
    "Klemens 点缺陷散射给出 τ_M^{−1} ∝ ω^4 Γ_M；声子寿命变短，平均自由程变短，"
    "晶格热导下降 [7]。Chen 等在相同氧空位浓度的萤石高熵氧化物中看到热导与质量无序、"
    "尺寸无序负相关，高质量无序样品热导可至 1.24 W·m⁻¹·K⁻¹ [24]。"
    "Hou 等比较了 (Zr,Hf,Pr,La,X)O2−δ 的质量差与尺寸差对热学性质的影响 [25]。"
    "Kumar 等将熵稳定萤石约 1.4–1.7 W·m⁻¹·K⁻¹ 的低热导归因于质量、半径不同的阳离子增强声子散射 [26]。"
    "Wang 等指出定量预测还需计入力常数无序，Γ_M 只是质量项 [27]。"
)

REFS = [
    "[24] Chen G, Li C, Jia H, Zhang Y, Gong B, Li X, Liu T, Chen K. A novel approach for the composition design of high-entropy fluorite oxides with low thermal conductivity. J Adv Ceram, 2024, 13(9): 1369–1381.",
    "[25] Hou J, Liu Y, Cheng C, Cheng F, Qin P, Miao Y, Ji W, Wang X. Thermal properties of high-entropy fluorite (Zr0.2Hf0.2Pr0.2La0.2X0.2)O2−δ (X = Dy, Ho, Er, Y, Tm): a first-principles combined with experimental study investigating the influence of size and mass difference effect. J Alloys Compd, 2024. doi:10.1016/j.jallcom.2024.174774.",
    "[26] Kumar A, Bérardan D, Brisset F, Dragoe D, Dragoe N. Novel entropy-stabilized fluorite oxides with multifunctional properties. J Mater Chem A, 2023. doi:10.1039/D3TA02124F.",
    "[27] Wang Y, Lan G, Song J. Critical assessment of mass and lattice disorder in thermal conductivity prediction for medium and high entropy ceramics. arXiv:2405.15078, 2024.",
]


def insert_after(paragraph: Paragraph, text: str) -> Paragraph:
    new_p = deepcopy(paragraph._p)
    for child in list(new_p):
        if child.tag != qn("w:pPr"):
            new_p.remove(child)
    paragraph._p.addnext(new_p)
    inserted = Paragraph(new_p, paragraph._parent)
    inserted.add_run(text)
    return inserted


def main() -> None:
    doc = Document(DOC)
    hit_sentence = False
    hit_fig3 = False
    anchor = None
    for para in doc.paragraphs:
        text = para.text
        if text.startswith("Γ_M 越大，质量涨落引起的声子散射越强") and "[24]" not in text:
            para.add_run(EXTRA)
            hit_sentence = True
        if "Klemens" in text and "质量涨落散射随" in text and "[7]" in text and "[24" not in text:
            for run in para.runs:
                if run.text == " [7]":
                    run.text = " [7,24–27]"
                    hit_fig3 = True
                    break
        if text.startswith("[23] "):
            anchor = para
    if anchor is None:
        raise SystemExit("reference [23] not found; Word was not patched")
    if not any(p.text.startswith("[24] ") for p in doc.paragraphs):
        cursor = anchor
        for ref in REFS:
            cursor = insert_after(cursor, ref)
    if not hit_sentence:
        raise SystemExit("Γ_M sentence not found or already patched")
    doc.save(DOC)
    print(f"Patched {DOC}")
    print(f"  sentence: {hit_sentence}  fig3 citation: {hit_fig3}")


if __name__ == "__main__":
    main()
