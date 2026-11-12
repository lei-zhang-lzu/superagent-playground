# -*- coding: utf-8 -*-
"""Scheme D methods Word. ASCII source; Chinese via unicode escapes.

    python scripts/make_scheme_d_docx.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from make_he_ceramic_paper_docx import (  # noqa: E402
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

CSV = ROOT / "outputs" / "he_ceramic_screen" / "scheme_d" / "ranked_scheme_d.csv"
SUMMARY = ROOT / "outputs" / "he_ceramic_screen" / "scheme_d" / "summary_scheme_d.json"
FIG = ROOT / "docs" / "paper" / "figures" / "scheme_d"
OUTS = (
    ROOT / "docs" / "paper" / "\u8424\u77f3HEO\u5206\u5c42\u7b5b\u9009_\u65b9\u6848D.docx",
    ROOT / "docs" / "\u8424\u77f3HEO\u5206\u5c42\u7b5b\u9009_\u65b9\u6848D.docx",
)

VERDICT = {
    "support": "\u652f\u6301",
    "weak_support": "\u5f31\u652f\u6301",
    "ignorance": "\u672a\u89c1",
    "conflict": "\u51b2\u7a81",
}
EXP = {
    "single_phase": "\u5355\u76f8",
    "multi_phase": "\u591a\u76f8",
    "untested": "\u672a\u6d4b",
}


def f3(x) -> str:
    return f"{float(x):.3f}"


def save_all(doc: Document) -> Path:
    primary = None
    for out in OUTS:
        out.parent.mkdir(parents=True, exist_ok=True)
        path = out
        try:
            doc.save(path)
        except PermissionError:
            path = out.with_name(out.stem + "_new" + out.suffix)
            doc.save(path)
            print(f"{out.name} is open; wrote {path}")
        else:
            print(f"Wrote {path}")
        primary = primary or path
    return primary


def make() -> Path:
    df = pd.read_csv(CSV)
    summary = json.loads(SUMMARY.read_text(encoding="utf-8"))
    cmp_ = summary["compare"]
    n = int(len(df))
    n_ev = None
    ev_path = ROOT / "outputs" / "he_ceramic_screen" / "scheme_d" / "evidence_pool.json"
    if ev_path.is_file():
        n_ev = int(json.loads(ev_path.read_text(encoding="utf-8")).get("n", 0))

    doc = Document()
    set_document_defaults(doc)

    t = doc.add_paragraph()
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    t.paragraph_format.space_after = Pt(6)
    add_text(t, "\u6750\u6599\u4e0e\u65b9\u6cd5\uff08\u65b9\u6848 D\uff09", size=18, bold=True)

    sub = doc.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    style_paragraph(sub, space_after=14, first_line=False)
    add_text(
        sub,
        "\u6587\u732e\u68c0\u7d22  \u00b7  \u5019\u9009\u8bc4\u4ef7  \u00b7  \u4e0e \u0393_M \u5e76\u5217\u91cd\u6392",
        size=10,
        color=MUTED,
    )

    body(
        doc,
        "\u65b9\u6848 D \u63a5\u5728\u65b9\u6848 C \u4e4b\u540e\uff0c\u53ea\u5904\u7406\u53ef\u5408\u6210\u6027\u8fc7\u5173\u7684 "
        f"{n} \u6761\u7b49\u6469\u5c14\u4e94\u5143\u7f3a\u9677\u8424\u77f3\u3002"
        "\u5b83\u4e0d\u6539\u5199\u6210\u5206\u95e8\uff0c\u4e0d\u6539\u5199\u53ef\u5408\u6210\u6027\u8ddd\u79bb \u03c1_C\uff0c"
        "\u4e5f\u4e0d\u6539\u5199\u8d28\u91cf\u65e0\u5e8f \u0393_M\u3002"
        "\u6587\u732e\u7ed9\u51fa\u7684\u662f\u4e00\u6761\u4e0e \u0393_M \u5e73\u884c\u7684\u540d\u6b21\uff0c"
        "\u4e0d\u4e0e \u03c1_C\u3001\u0393_M \u5408\u6210\u65b0\u7684\u603b\u5206\u3002",
    )

    heading(doc, "1  \u8f93\u5165", level=2)
    body(
        doc,
        "\u5143\u7d20\u6c60\u4e0e\u65b9\u6848 C \u76f8\u540c\uff1aZr\u3001Hf\u3001Ce\u3001Y\u3001La\u3001Sm\u3001Gd\u3001Dy\u3001Ho\u3001Er\u3001Yb\u3002"
        "\u7b49\u6469\u5c14\u4e94\u5143\u5171 C(11,5)=462\u3002\u6210\u5206\u95e8\u53ea\u4fdd\u7559\u542b Ce \u7684 210 \u6761\u3002"
        "\u5728\u7535\u8377\u8865\u507f\u8424\u77f3 SQS \u4e0a\u8ba1\u7b97 \u03c1_C\uff0c\u4fdd\u7559 \u03c1_C\u22641\uff0c\u5f97\u5230 129 \u6761\u3002"
        "\u8fd9 129 \u6761\u5168\u90e8\u662f\u65b9\u6848 D \u7684\u8f93\u5165\uff0c\u4e0d\u6309\u6709\u6ca1\u6709 XRD \u5220\u51cf\u3002",
    )

    heading(doc, "2  \u6587\u732e\u68c0\u7d22", level=2)
    body(
        doc,
        "\u68c0\u7d22\u5bf9\u8c61\u662f\u5df2\u53d1\u8868\u8bc1\u636e\uff0c\u4e0d\u662f\u65b0\u5316\u5b66\u5f0f\u3002"
        "\u79cd\u5b50\u4e0d\u662f\u5019\u9009\u540d\u5355\u3002\u5b83\u662f\u6587\u732e\u91cc\u5df2\u7ecf\u505a\u8fc7\u7684\u4e00\u4e2a\u914d\u65b9\uff1a"
        "Gild \u4e0e Wright \u62a5\u9053\u7684\u7b49\u6469\u5c14\u8424\u77f3\uff0c\u9633\u79bb\u5b50\u4e3a Zr\u3001Hf\u3001Ce\u3001Y\u3001Gd\uff0c\u6587\u4e2d\u79f0 HEFO7B\u3002"
        "\u65b9\u6848 D \u7528\u5b83\u548c\u6bcf\u6761\u5019\u9009\u6bd4\u6709\u51e0\u4e2a\u9633\u79bb\u5b50\u76f8\u540c\u3002"
        "\u5b83\u4e5f\u662f\u65b9\u6848 C \u91cc \u03c1_C=1 \u7684\u951a\u70b9\uff0c\u6240\u4ee5\u53ea\u62a5\u544a\u540d\u6b21\uff0c\u4e0d\u7528\u5b83\u6765\u6539\u9608\u503c\u3002"
        "\u672c\u5de5\u4f5c XRD \u6807\u6210\u5355\u76f8\u6216\u591a\u76f8\u7684\u7ec4\u6210\u540c\u6837\u53c2\u4e0e\u8fd9\u4e2a\u91cd\u53e0\u3002",
    )
    ev_sentence = (
        f"\u672c\u6b21\u8fd0\u884c\u53bb\u91cd\u540e\u5171 {n_ev} \u6761\u8bc1\u636e\u3002"
        if n_ev
        else ""
    )
    body(
        doc,
        "\u8865\u5145\u68c0\u7d22\u8d70 OpenAlex\uff0c\u4e09\u6761\u67e5\u8be2\u5404\u53d6\u6700\u591a 25 \u7bc7\uff1a"
        "high-entropy fluorite oxide thermal conductivity\uff1b"
        "high-entropy fluorite thermal barrier coating\uff1b"
        "HEFO zirconia hafnia ceria thermal conductivity\u3002"
        "\u6309 DOI \u6216\u6807\u9898\u53bb\u91cd\u3002\u4ece\u6807\u9898\u548c\u6458\u8981\u4e2d\u7528\u5143\u7d20\u7b26\u53f7\u5339\u914d\u9633\u79bb\u5b50\u6c60\u3002"
        + ev_sentence
        + "OpenAlex \u547d\u4e2d\u5f88\u5c11\u5199\u51fa\u5b8c\u6574\u4e94\u5143\u9633\u79bb\u5b50\uff0c"
        "\u56e0\u6b64\u9633\u79bb\u5b50\u91cd\u53e0\u76ee\u524d\u4e3b\u8981\u7531 Gild/Wright \u79cd\u5b50\u8d21\u732e\u3002",
    )

    heading(doc, "\u6587\u732e\u8f6c\u8f93\u5165", level=2)
    body(
        doc,
        "\u68c0\u7d22\u5230\u7684\u9898\u540d\u548c\u6458\u8981\u5148\u53d8\u6210\u5411\u91cf\uff0c\u518d\u8fdb\u5165\u6392\u5e8f\u3002"
        "\u8fd9\u4e00\u6b65\u6309\u4e24\u7bc7\u5de5\u4f5c\u7684\u8f93\u5165\u5b9a\u4e49\u5206\u5217\uff0c\u4e0d\u5408\u6210\u4e00\u4e2a\u5206\u6570\u3002",
    )
    body(
        doc,
        "Tshitoyan \u7b49\u628a\u6750\u6599\u6458\u8981\u8bad\u6210 skip-gram \u8bcd\u5411\u91cf\u3002"
        "\u7ed9\u4e00\u4e2a\u5e94\u7528\u6392\u5e8f\u65f6\uff0c\u8f93\u5165\u662f\u7ec4\u6210\u5411\u91cf\u4e0e\u4e00\u4e2a\u76ee\u6807\u8bcd\u7684\u70b9\u79ef\uff1b"
        "\u6362\u5e94\u7528\u53ea\u6362\u76ee\u6807\u8bcd\uff0c\u4e0d\u6362\u6a21\u578b\uff08Nature, 2019\uff09\u3002"
        "\u672c\u65b9\u6848\u7528\u4ed6\u4eec\u516c\u5e03\u7684 mat2vec\uff0c\u76ee\u6807\u8bcd\u53d6 thermal_barrier\u3002"
        "\u4e94\u5143\u5f0f\u4e0d\u5728\u8bcd\u8868\u91cc\uff0c\u7ec4\u6210\u4fa7\u4ecd\u7528\u7aef\u5143\u6c27\u5316\u7269\u7684\u7b49\u6469\u5c14\u5e73\u5747\u3002",
    )
    body(
        doc,
        "Marwitz \u7b49\u628a\u6bcf\u7bc7\u6458\u8981\u8f6c\u6210\u6982\u5ff5\u5411\u91cf\uff08Nat. Mach. Intell., 2026\uff0c\u56fe 4\uff09\u3002"
        "\u6458\u8981\u548c\u6982\u5ff5\u90fd\u5148\u5206\u8bcd\u3002\u6982\u5ff5\u5728\u6458\u8981\u91cc\u9010\u5b57\u51fa\u73b0\u65f6\uff0c\u53d6\u8fd9\u4e9b\u8bcd\u5143\u4e0a\u4e0b\u6587\u5411\u91cf\u7684\u5e73\u5747\uff1b"
        "\u5bf9\u4e0d\u4e0a\u539f\u8bcd\u65f6\uff0c\u9000\u56de\u6574\u7bc7\u6458\u8981\u8bcd\u5143\u7684\u5e73\u5747\u3002"
        "\u672c\u65b9\u6848\u6ca1\u6709\u6539\u8bad MatSciBERT\u3002mat2vec \u4e0e\u4e0a\u4e0b\u6587\u65e0\u5173\uff0c"
        "\u8bcd\u82e5\u539f\u6837\u5728\u8bcd\u8868\u91cc\uff0c\u5e73\u5747\u5c31\u7b49\u4e8e\u8be5\u8bcd\u5411\u91cf\uff0c\u4e0e\u4e0a\u4e00\u6bb5\u662f\u540c\u4e00\u6761\u8f93\u5165\u3002"
        "\u8bcd\u4e0d\u80fd\u6574\u6bb5\u5bf9\u4e0a\u65f6\uff0c\u628a\u9898\u540d\u52a0\u6458\u8981\u91cc\u80fd\u5bf9\u4e0a\u8bcd\u8868\u7684\u8bcd\u53d6\u5e73\u5747\uff0c\u5f97\u5230\u8be5\u7bc7\u7684\u6587\u732e\u5411\u91cf\u3002"
        "\u53ea\u4fdd\u7559\u6587\u672c\u91cc\u51fa\u73b0\u70ed\u969c\u3001\u70ed\u5bfc\u3001\u8424\u77f3\u3001\u6c27\u5316\u9506\u3001\u6c27\u5316\u94c4\u3001\u6c27\u5316\u94c8\u6216\u9ad8\u71b5\u7684\u8bb0\u5f55\u3002"
        "\u7ec4\u6210\u5411\u91cf\u4e0e\u8fd9\u4e9b\u6587\u732e\u5411\u91cf\u7684\u5e73\u5747\u70b9\u79ef\u8bb0\u4e3a s_doc\u3002",
    )
    formula(doc, "s_doc = mean_i (v_composition \u00b7 v_paper,i)")

    heading(doc, "3  \u7ec4\u6210\u5411\u91cf", level=2)
    body(
        doc,
        "\u4e94\u5143\u5316\u5b66\u5f0f\u51e0\u4e4e\u4e0d\u5728 2019 \u5e74\u6750\u6599\u8bcd\u5411\u91cf\u8bcd\u8868\u4e2d\uff0c"
        "\u56e0\u6b64\u4e0d\u628a\u6574\u6761\u914d\u65b9\u5f53\u4f5c\u4e00\u4e2a\u8bcd\u3002"
        "\u8bcd\u5411\u91cf\u91c7\u7528 Tshitoyan \u7b49\u516c\u5e03\u7684 mat2vec \u9884\u8bad\u7ec3\u6a21\u578b\u3002"
        "\u6bcf\u4e2a\u9633\u79bb\u5b50\u53d6\u5bf9\u5e94\u7aef\u5143\u6c27\u5316\u7269\u7684\u8bcd\u5411\u91cf\uff1a"
        "ZrO2\u3001HfO2\u3001CeO2\u3001Y2O3\u3001La2O3\u3001Sm2O3\u3001Gd2O3\u3001Dy2O3\u3001Ho2O3\u3001Er2O3\u3001Yb2O3\u3002"
        "\u4e94\u5143\u7ec4\u6210\u5411\u91cf\u662f\u8fd9\u4e94\u4e2a\u7aef\u5143\u5411\u91cf\u7684\u7b49\u6469\u5c14\u5e73\u5747\uff0c\u518d\u5355\u4f4d\u5316\u3002"
        "\u67e5\u8be2\u4e5f\u53d6\u8bcd\u8868\u4e2d\u7684\u5355\u4e2a\u8bcd\uff0c\u5e76\u5355\u4f4d\u5316\u3002"
        "\u76f8\u4f3c\u5ea6\u662f\u4e24\u4e2a\u5355\u4f4d\u5411\u91cf\u7684\u70b9\u79ef\uff0c\u8bb0\u4e3a s\u3002",
    )
    formula(doc, "s = v_composition \u00b7 v_query")
    body(
        doc,
        "\u4e3b\u67e5\u8be2\u662f thermal_barrier\u3002"
        "\u5bf9\u7167\u67e5\u8be2\u662f thermal_conductivity\uff0c\u7528\u6765\u68c0\u67e5\u88f8\u70ed\u5bfc\u8bcd\u662f\u5426\u628a\u9ad8\u70ed\u5bfc\u4e0e\u4f4e\u70ed\u5bfc\u6df7\u5728\u4e00\u8d77\u3002"
        "thermoelectric \u7528\u6765\u6807\u8bb0\u70ed\u7535\u9886\u57df\u6c61\u67d3\u3002"
        "yttria_stabilized_zirconia \u4e0e fluorite \u53ea\u4f5c\u53c2\u7167\uff0c\u4e0d\u53c2\u4e0e\u540d\u6b21\u3002"
        "\u672c\u6b21\u4e94\u4e2a\u67e5\u8be2\u8bcd\u90fd\u80fd\u5728\u8bcd\u8868\u4e2d\u76f4\u63a5\u89e3\u6790\uff0c\u7aef\u5143\u6c27\u5316\u7269\u65e0\u7f3a\u5931\u3002",
        first_line=False,
    )

    heading(doc, "4  \u5019\u9009\u8bc4\u4ef7", level=2)
    body(
        doc,
        "\u6bcf\u6761\u8fc7\u5173\u7ec4\u6210\u4fdd\u7559\u4e09\u6761\u4e92\u4e0d\u6539\u5199\u7684\u8bb0\u5f55\u3002"
        "\u7269\u7406\u8bb0\u5f55\u53ea\u8bfb \u03c1_C\u3001\u0393_M \u4e0e n_F\u3002"
        "\u77e5\u60c5\u8bc4\u4ef7\u7528\u4e8b\u5148\u5199\u6b7b\u7684\u89c4\u5219\uff0c\u4e0d\u7528\u7559\u51fa\u7ec4\u6210\u8c03\u9608\u503c\u3002"
        "\u82e5 s(thermoelectric) \u6bd4 s(thermal_barrier) \u9ad8\u51fa 0.02 \u4ee5\u4e0a\uff0c\u8bb0\u4e3a\u51b2\u7a81\u3002"
        "\u5426\u5219\u4e0e\u6587\u732e\u8bc1\u636e\uff08\u79cd\u5b50\u3001OpenAlex\uff0c\u4ee5\u53ca\u672c\u5de5\u4f5c XRD \u5355\u76f8\u6216\u591a\u76f8\uff09\u7684\u9633\u79bb\u5b50\u91cd\u53e0"
        "\u4e0d\u5c11\u4e8e 4 \u8bb0\u4e3a\u652f\u6301\uff0c\u4e0d\u5c11\u4e8e 3 \u8bb0\u4e3a\u5f31\u652f\u6301\uff0c\u5176\u4f59\u8bb0\u4e3a\u672a\u89c1\u3002"
        "\u76f2\u8bc4\u4ef7\u53bb\u6389\u70ed\u969c\u89c4\u5219\uff0c\u53ea\u770b s(thermal_conductivity) \u662f\u5426\u4e0d\u4f4e\u4e8e 0.35\u3002",
    )

    heading(doc, "5  \u5e76\u5217\u91cd\u6392", level=2)
    body(
        doc,
        "\u6587\u732e\u540d\u6b21\u6309 s(thermal_barrier) \u4ece\u9ad8\u5230\u4f4e\u3002"
        "\u6587\u732e\u5411\u91cf\u540d\u6b21\u6309 s_doc \u4ece\u9ad8\u5230\u4f4e\u3002"
        "\u8d28\u91cf\u65e0\u5e8f\u540d\u6b21\u4ecd\u662f\u65b9\u6848 C \u7684 \u0393_M \u964d\u5e8f\uff0c\u539f\u6837\u4fdd\u7559\u3002"
        "\u4e09\u6761\u540d\u6b21\u4e0d\u52a0\u6743\u3001\u4e0d\u8fde\u4e58\uff0c\u4e5f\u4e0d\u5199\u56de\u8fc7\u5173\u8868\u3002"
        "\u9a8c\u6536\u53ea\u770b\u4e09\u4ef6\u4e8b\uff1a\u6587\u732e\u524d\u5341\u4e0e \u0393_M \u524d\u5341\u7684 Jaccard\uff1b"
        "\u5bf9\u7167\u67e5\u8be2\u524d\u5341\u4e0e \u0393_M \u524d\u5341\u7684 Jaccard\uff0c\u9884\u671f\u4e0d\u9ad8\u4e8e\u4e3b\u67e5\u8be2\uff1b"
        "\u7559\u51fa\u7ec4\u6210 Zr\u2013Hf\u2013Ce\u2013Y\u2013Gd \u7684\u6587\u732e\u540d\u6b21\u53ea\u62a5\u544a\u3001\u4e0d\u56de\u8c03\u9608\u503c\u3002",
    )

    heading(doc, "6  \u672c\u6b21\u7ed3\u679c", level=2)
    jac = float(cmp_["jaccard_lit_vs_gamma_M"])
    jac_c = float(cmp_["jaccard_control_thermal_conductivity_vs_gamma_M"])
    sp = float(cmp_["spearman_gamma_M_vs_s_barrier"])
    ygd_rank = cmp_["YGd_hold_out_rank_lit"]
    jac_doc = float(cmp_.get("jaccard_doc_vs_gamma_M", float("nan")))
    jac_doc_lit = float(cmp_.get("jaccard_doc_vs_lit", float("nan")))
    n_doc = cmp_.get("n_doc_input", "")
    n_abs = cmp_.get("n_with_abstract", "")
    ygd_doc = cmp_.get("YGd_hold_out_rank_lit_doc", "")
    body(
        doc,
        f"\u5728 {n} \u6761\u8fc7\u5173\u7ec4\u6210\u4e0a\uff0c\u6587\u732e\u524d\u5341\u4e0e \u0393_M \u524d\u5341\u7684 Jaccard \u4e3a {jac:.3f}\uff0c"
        f"\u5bf9\u7167\u67e5\u8be2\u4e3a {jac_c:.3f}\u3002"
        f"\u9898\u540d\u52a0\u6458\u8981\u8f6c\u6210\u7684\u6587\u732e\u5411\u91cf\u5171 {n_doc} \u7bc7\uff0c\u5176\u4e2d {n_abs} \u7bc7\u6709\u6458\u8981\uff0c\u5176\u4f59\u53ea\u6709\u9898\u540d\u3002"
        f"\u8fd9\u6761\u540d\u6b21\u7684\u524d\u5341\u4e0e \u0393_M \u524d\u5341\u7684 Jaccard \u4e3a {jac_doc:.3f}\uff0c"
        f"\u4e0e\u76ee\u6807\u8bcd\u524d\u5341\u7684 Jaccard \u4e3a {jac_doc_lit:.3f}\u3002"
        f"\u7559\u51fa\u7ec4\u6210\u5728 s_doc \u4e0a\u7684\u540d\u6b21\u4e3a {ygd_doc}\u3002"
        "\u6574\u7bc7\u9898\u540d\u6458\u8981\u7684\u5e73\u5747\u4e0e\u5355\u4e2a\u76ee\u6807\u8bcd\u4e0d\u662f\u540c\u4e00\u6761\u4fe1\u606f\uff0c\u56e0\u6b64\u5206\u5217\u4fdd\u7559\u3002"
        f"\u0393_M \u4e0e s(thermal_barrier) \u7684 Spearman \u7cfb\u6570\u4e3a {sp:.3f}\uff0c"
        "\u8bf4\u660e\u6587\u732e\u5206\u4ecd\u4e0e\u8d28\u91cf\u65e0\u5e8f\u540c\u5411\uff0c\u56e0\u6b64\u4e24\u6761\u5e8f\u5fc5\u987b\u5206\u5217\uff0c\u4e0d\u80fd\u5e76\u6210\u4e00\u4e2a\u5206\u6570\u3002"
        f"\u77e5\u60c5\u8bc4\u4ef7\u4e3a\u652f\u6301 {cmp_['n_support']} \u6761\u3001"
        f"\u5f31\u652f\u6301 {cmp_['n_weak_support']} \u6761\u3001"
        f"\u672a\u89c1 {cmp_['n_ignorance']} \u6761\u3001"
        f"\u51b2\u7a81 {cmp_['n_conflict']} \u6761\u3002"
        f"\u7559\u51fa\u7684 Zr\u2013Hf\u2013Ce\u2013Y\u2013Gd \u6587\u732e\u540d\u6b21\u4e3a {ygd_rank}\uff0c\u672a\u8fdb\u5165\u6587\u732e\u524d\u5341\u3002",
    )

    add_figure(
        doc,
        FIG / "fig_d_rerank.png",
        "\u56fe D1  \u5de6\uff1a\u6587\u732e\u540d\u6b21\u5bf9 \u0393_M \u540d\u6b21\uff0c\u865a\u7ebf\u4e3a\u5b8c\u5168\u4e00\u81f4\u3002"
        "\u53f3\uff1as(thermal_barrier) \u5bf9 \u0393_M\u3002"
        "\u989c\u8272\u4e3a\u77e5\u60c5\u8bc4\u4ef7\u3002\u5708\u51fa\u7684\u70b9\u4e3a\u7559\u51fa\u7ec4\u6210 YGd\u3002",
        width_cm=15.2,
    )
    add_figure(
        doc,
        FIG / "fig_d_lit_top10.png",
        "\u56fe D2  \u6587\u732e\u524d\u5341\u7684 s(thermal_barrier)\u3002"
        "\u84dd\u8272\u540c\u65f6\u5728 \u0393_M \u524d\u5341\uff0c\u6a59\u8272\u4ec5\u5728\u6587\u732e\u524d\u5341\u3002",
        width_cm=14.0,
    )

    top = df.nsmallest(10, "rank_lit")
    hold = df[df["metals"].astype(str) == "Zr-Hf-Ce-Y-Gd"]
    show = pd.concat([top, hold], ignore_index=True).drop_duplicates("metals")
    rows = []
    for rec in show.itertuples(index=False):
        tag = EXP.get(str(rec.exp_label), str(rec.exp_label))
        if bool(rec.hold_out_YGd):
            tag = tag + "\uff0c\u7559\u51fa"
        rows.append(
            [
                int(rec.rank_lit),
                str(rec.metals),
                int(rec.rank_kappa),
                f3(rec.gamma_M),
                f3(rec.s_thermal_barrier),
                VERDICT.get(str(rec.verdict_informed), str(rec.verdict_informed)),
                int(rec.evidence_overlap_n),
                tag,
            ]
        )
    add_table(
        doc,
        [
            "\u6587\u732e\u5e8f",
            "\u7ec4\u6210",
            "\u0393_M \u5e8f",
            "\u0393_M",
            "s",
            "\u8bc4\u4ef7",
            "\u91cd\u53e0",
            "XRD",
        ],
        rows,
        "\u8868 D1  \u6587\u732e\u524d\u5341\uff0c\u5e76\u9644\u7559\u51fa\u7ec4\u6210 Zr\u2013Hf\u2013Ce\u2013Y\u2013Gd\u3002"
        "s \u4e3a\u4e0e thermal_barrier \u7684\u70b9\u79ef\u3002\u91cd\u53e0\u4e3a\u4e0e\u6700\u4f73\u6587\u732e\u8bc1\u636e\u7684\u9633\u79bb\u5b50\u4ea4\u96c6\u5927\u5c0f\u3002",
    )

    note = doc.add_paragraph()
    style_paragraph(note, space_before=8, first_line=False)
    add_text(
        note,
        "\u672c\u6587\u7531 scripts/make_scheme_d_docx.py \u6839\u636e ranked_scheme_d.csv \u751f\u6210\u3002"
        "\u4e0d\u8986\u76d6\u300c\u8424\u77f3HEO\u5206\u5c42\u7b5b\u9009_\u65b9\u6cd5.docx\u300d\u3002",
        size=10,
        color=MUTED,
    )
    return save_all(doc)


if __name__ == "__main__":
    make()
