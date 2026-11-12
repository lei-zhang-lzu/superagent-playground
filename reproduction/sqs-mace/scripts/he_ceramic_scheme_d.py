# -*- coding: utf-8 -*-
"""Scheme D: literature retrieve -> candidate evaluate -> rerank.

Parallel to Scheme C. Does not rewrite pass_gate, rho_C, or Gamma_M.

1. Physics retrieve stays Scheme C: pass_gate AND rho_C<=1 -> 129 rows.
   This script only reads ranked_kappa_pass_C.csv.
2. L1 retrieves papers/evidence, not new compositions.
3. L2 informed verdict uses TBC rules + evidence overlap; blind uses
   thermal_conductivity cosine only. YGd is held out of threshold choice.
4. L3 rank_lit is parallel to rank_kappa. No Score0.
5. Pentanary formulas are not embedded; composition vectors are equimolar
   averages of end-member oxide embeddings (Gilligan).

    python scripts/he_ceramic_scheme_d.py
    python scripts/he_ceramic_scheme_d.py --skip-openalex
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from he_ceramic_dicks_common import json_ready  # noqa: E402

DEFAULT_KAPPA = (
    ROOT / "outputs" / "he_ceramic_screen" / "dicks_c_synth" / "ranked_kappa_pass_C.csv"
)
DEFAULT_OUT = ROOT / "outputs" / "he_ceramic_screen" / "scheme_d"
DEFAULT_MAT2VEC = Path(
    r"f:\cursor_project\cursor_project\Matterchat\MatterChat_code\data_sample\mat2vec"
)
MAT2VEC_NAME = "pretrained_embeddings"

POOL = ("Zr", "Hf", "Ce", "Y", "La", "Sm", "Gd", "Dy", "Ho", "Er", "Yb")
HOLD_OUT = "Zr-Hf-Ce-Y-Gd"
TOP_K = 10
MAILTO = "scheme-d@local"

QUERIES = (
    ("thermal_barrier", "primary"),
    ("yttria_stabilized_zirconia", "comparator"),
    ("fluorite", "structure"),
    ("thermal_conductivity", "control"),
    ("thermoelectric", "contamination"),
)

SEED_EVIDENCE = (
    {
        "metals": "Zr-Hf-Ce-Y-Gd",
        "source": "Gild HEFO7B / Wright equimolar HEFO",
        "structure": "fluorite",
        "role": "tbc_heo",
        "hold_out": True,
        "note": "rho_C=1 anchor; held out of Scheme D threshold choice.",
    },
    {
        "metals": "Zr-Hf-Ce-Y-Yb",
        "source": "in-campaign XRD single_phase",
        "structure": "fluorite",
        "role": "campaign_xrd",
        "hold_out": False,
        "note": "In-campaign XRD label. Counted in cation overlap with the other labeled rows.",
    },
)

ENDMEMBER = {
    "Zr": ("ZrO2", "O2Zr", "zirconia"),
    "Hf": ("HfO2", "O2Hf", "hafnia"),
    "Ce": ("CeO2", "O2Ce", "ceria"),
    "Y": ("Y2O3", "O3Y2", "yttria"),
    "La": ("La2O3", "O3La2", "lanthana"),
    "Sm": ("Sm2O3", "O3Sm2"),
    "Gd": ("Gd2O3", "O3Gd2", "gadolinia"),
    "Dy": ("Dy2O3", "O3Dy2"),
    "Ho": ("Ho2O3", "O3Ho2"),
    "Er": ("Er2O3", "O3Er2"),
    "Yb": ("Yb2O3", "O3Yb2"),
}


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("--kappa", type=Path, default=DEFAULT_KAPPA)
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument("--mat2vec-dir", type=Path, default=DEFAULT_MAT2VEC)
    p.add_argument("--top-k", type=int, default=TOP_K)
    p.add_argument("--skip-openalex", action="store_true")
    p.add_argument("--openalex-n", type=int, default=25)
    p.add_argument(
        "--reuse-evidence",
        action="store_true",
        help="Read evidence_pool.json in --out instead of calling OpenAlex.",
    )
    return p.parse_args()


def resolve(path: Path) -> Path:
    p = Path(path)
    return p.resolve() if p.is_absolute() else (ROOT / p).resolve()


def metals_tuple(text: str) -> tuple[str, ...]:
    return tuple(x for x in str(text).split("-") if x)


def metals_key(metals: tuple[str, ...] | str) -> str:
    if isinstance(metals, str):
        metals = metals_tuple(metals)
    return "-".join(metals)


class Mat2Vec:
    def __init__(self, model_dir: Path, name: str = MAT2VEC_NAME):
        try:
            from gensim.models import Word2Vec
        except ImportError as e:
            raise SystemExit(
                "Scheme D needs gensim. Example:\n"
                "  F:\\Users\\lzu\\anaconda3\\envs\\matterchat_5080\\python.exe "
                "scripts/he_ceramic_scheme_d.py"
            ) from e
        path = Path(model_dir) / name
        if not path.is_file():
            raise SystemExit(f"Official mat2vec not found: {path}")
        self.model = Word2Vec.load(str(path))
        self.wv = self.model.wv
        self.missing: list[str] = []

    def has(self, token: str) -> bool:
        return token in self.wv

    def resolve(self, word: str) -> str | None:
        raw = (word or "").strip()
        if not raw:
            return None
        for c in (raw, raw.lower(), raw.replace(" ", "_"), raw.lower().replace(" ", "_")):
            if c and self.has(c):
                return c
        return None

    def vector(self, word: str) -> np.ndarray | None:
        tok = self.resolve(word)
        if tok is None:
            return None
        v = np.asarray(self.wv.get_vector(tok, norm=True), dtype=np.float64)
        n = np.linalg.norm(v)
        if n < 1e-12:
            return None
        return v / n

    def endmember_vector(self, metal: str) -> np.ndarray | None:
        for cand in ENDMEMBER.get(metal, ()):
            v = self.vector(cand)
            if v is not None:
                return v
        self.missing.append(metal)
        return None

    def tokenize(self, text: str) -> list[str]:
        """Greedy phrase match. Longer mat2vec phrases win (thermal_barrier)."""
        words = re.findall(r"[a-z0-9]+", (text or "").lower())
        out: list[str] = []
        i = 0
        n = len(words)
        while i < n:
            hit: tuple[int, str] | None = None
            for k in (4, 3, 2, 1):
                if i + k > n:
                    continue
                phrase = "_".join(words[i : i + k])
                if self.has(phrase):
                    hit = (k, phrase)
                    break
            if hit is None:
                i += 1
            else:
                out.append(hit[1])
                i += hit[0]
        return out

    def text_vector(self, text: str, min_tokens: int = 3) -> np.ndarray | None:
        """Mean of in-vocabulary token vectors, then L2-normalised.

        mat2vec is not contextual, so a verbatim concept collapses to that
        word vector (Tshitoyan). A phrase absent as a single token falls
        back to the mean of the tokens that do resolve (Marwitz Fig. 4).
        """
        vecs = [self.vector(tok) for tok in self.tokenize(text)]
        vecs = [v for v in vecs if v is not None]
        if len(vecs) < min_tokens:
            return None
        v = np.mean(np.stack(vecs, axis=0), axis=0)
        n = np.linalg.norm(v)
        if n < 1e-12:
            return None
        return v / n

    def composition_vector(self, metals: tuple[str, ...]) -> np.ndarray | None:
        parts = [self.endmember_vector(m) for m in metals]
        parts = [p for p in parts if p is not None]
        if not parts:
            return None
        v = np.mean(np.stack(parts, axis=0), axis=0)
        n = np.linalg.norm(v)
        if n < 1e-12:
            return None
        return v / n


def cosine(a: np.ndarray | None, b: np.ndarray | None) -> float:
    if a is None or b is None:
        return float("nan")
    return float(np.dot(a, b))


def jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def spearman(x: np.ndarray, y: np.ndarray) -> float:
    if len(x) < 3:
        return float("nan")
    rx = pd.Series(x).rank(method="average").to_numpy()
    ry = pd.Series(y).rank(method="average").to_numpy()
    if np.std(rx) < 1e-12 or np.std(ry) < 1e-12:
        return float("nan")
    return float(np.corrcoef(rx, ry)[0, 1])


def reconstruct_abstract(inv: dict | None) -> str:
    if not inv:
        return ""
    slots: dict[int, str] = {}
    for word, pos in inv.items():
        for i in pos:
            slots[int(i)] = str(word)
    if not slots:
        return ""
    return " ".join(slots[i] for i in range(max(slots) + 1) if i in slots)


def extract_metals(text: str) -> tuple[str, ...]:
    found = [m for m in POOL if re.search(rf"\b{m}\b", text)]
    return tuple(found)


def openalex_search(query: str, n: int) -> list[dict]:
    params = urllib.parse.urlencode(
        {
            "search": query,
            "per-page": max(1, min(int(n), 50)),
            "mailto": MAILTO,
        }
    )
    url = f"https://api.openalex.org/works?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "SQS_MACE-schemeD"})
    with urllib.request.urlopen(req, timeout=40) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    rows = []
    for hit in payload.get("results") or []:
        title = str(hit.get("display_name") or "")
        abs_text = reconstruct_abstract(hit.get("abstract_inverted_index"))
        blob = f"{title} {abs_text}"
        metals = extract_metals(blob)
        rows.append(
            {
                "title": title,
                "doi": (hit.get("doi") or "").replace("https://doi.org/", ""),
                "year": hit.get("publication_year"),
                "query": query,
                "metals": metals_key(metals) if metals else "",
                "n_metals": len(metals),
                "structure": "fluorite" if re.search(r"fluorite", blob, re.I) else "",
                "role": "openalex",
                "hold_out": False,
                "abstract": abs_text[:1200],
            }
        )
    return rows


DOC_DOMAIN = re.compile(
    r"thermal|barrier|conductiv|fluorite|zirconia|hafnia|ceria|entropy|pyrochlore|coating",
    re.I,
)


def load_evidence(
    skip_openalex: bool, n_oa: int, reuse: Path | None = None
) -> tuple[list[dict], list[str]]:
    notes: list[str] = []
    if reuse is not None:
        if not reuse.is_file():
            raise SystemExit(f"No evidence pool to reuse: {reuse}")
        payload = json.loads(reuse.read_text(encoding="utf-8"))
        records = [dict(row) for row in (payload.get("records") or [])]
        notes.append(f"Reused evidence pool {reuse} n={len(records)}.")
        return records, notes
    evidence = [dict(row) for row in SEED_EVIDENCE]
    if skip_openalex:
        notes.append("OpenAlex skipped.")
        return evidence, notes
    queries = (
        "high-entropy fluorite oxide thermal conductivity",
        "high-entropy fluorite thermal barrier coating",
        "HEFO zirconia hafnia ceria thermal conductivity",
    )
    seen: set[str] = set()
    for q in queries:
        try:
            hits = openalex_search(q, n_oa)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            notes.append(f"OpenAlex failed ({q}): {e}")
            continue
        notes.append(f"OpenAlex {q!r}: {len(hits)} hits.")
        for h in hits:
            key = h.get("doi") or h.get("title") or ""
            if not key or key in seen:
                continue
            seen.add(key)
            evidence.append(h)
    return evidence, notes


def overlap_n(cand: tuple[str, ...], rec_metals: str) -> int:
    return len(set(cand) & set(metals_tuple(rec_metals)))


def best_overlap(cand: tuple[str, ...], evidence: list[dict], roles: set[str]) -> dict:
    best = {"n": 0, "source": "", "metals": "", "role": "", "doi": ""}
    for rec in evidence:
        if rec.get("role") not in roles:
            continue
        n = overlap_n(cand, str(rec.get("metals") or ""))
        if n > best["n"]:
            best = {
                "n": n,
                "source": str(rec.get("source") or rec.get("title") or ""),
                "metals": str(rec.get("metals") or ""),
                "role": str(rec.get("role") or ""),
                "doi": str(rec.get("doi") or ""),
            }
    return best


def document_inputs(m2v: Mat2Vec, evidence: list[dict]) -> list[dict]:
    """Turn title+abstract into one unit vector per paper.

    Records without text are skipped. Domain filter follows Tshitoyan.
    """
    kept: list[dict] = []
    for rec in evidence:
        text = " ".join(
            str(x) for x in (rec.get("title"), rec.get("abstract")) if x
        ).strip()
        n_tok = len(m2v.tokenize(text)) if text else 0
        rec["doc_tokens"] = n_tok
        use = bool(text) and DOC_DOMAIN.search(text) is not None
        vec = m2v.text_vector(text) if use else None
        rec["doc_input"] = vec is not None
        if vec is None:
            continue
        kept.append(
            {
                "vec": vec,
                "title": str(rec.get("title") or rec.get("source") or ""),
                "doi": str(rec.get("doi") or ""),
                "year": rec.get("year"),
                "n_tokens": n_tok,
                "has_abstract": bool(str(rec.get("abstract") or "").strip()),
                "role": str(rec.get("role") or ""),
            }
        )
    return kept


def informed_verdict(s_barrier: float, s_thermo: float, overlap: int) -> str:
    """Fixed a priori rules. YGd is not used to set these cuts."""
    if not math.isnan(s_barrier) and not math.isnan(s_thermo) and s_thermo > s_barrier + 0.02:
        return "conflict"
    if overlap >= 4:
        return "support"
    if overlap >= 3:
        return "weak_support"
    return "ignorance"


def main() -> None:
    args = parse_args()
    kappa_path = resolve(args.kappa)
    if not kappa_path.is_file():
        raise SystemExit(f"Missing Scheme C table: {kappa_path}")
    df = pd.read_csv(kappa_path)
    if "pass_C" in df.columns:
        df = df[df["pass_C"].astype(bool)].copy()
    if df.empty:
        raise SystemExit("pass_C is empty.")
    need = {"metals", "rank_kappa", "gamma_M"}
    missing = need - set(df.columns)
    if missing:
        raise SystemExit(f"{kappa_path} missing {sorted(missing)}")

    m2v = Mat2Vec(resolve(args.mat2vec_dir))
    query_vecs: dict[str, np.ndarray] = {}
    query_resolved: dict[str, str | None] = {}
    for q, _kind in QUERIES:
        query_resolved[q] = m2v.resolve(q)
        v = m2v.vector(q)
        if v is not None:
            query_vecs[q] = v

    out = resolve(args.out)
    reuse = (out / "evidence_pool.json") if args.reuse_evidence else None
    evidence, oa_notes = load_evidence(args.skip_openalex, args.openalex_n, reuse)
    have_metals = {str(r.get("metals") or "") for r in evidence}
    if "exp_label" in df.columns:
        labeled = df[df["exp_label"].astype(str).isin(["single_phase", "multi_phase"])]
        for rec in labeled.itertuples(index=False):
            key = metals_key(metals_tuple(str(rec.metals)))
            if key in have_metals:
                continue
            evidence.append(
                {
                    "metals": key,
                    "source": f"in-campaign XRD {rec.exp_label}",
                    "structure": "fluorite",
                    "role": "campaign_xrd",
                    "hold_out": False,
                    "note": "Experimental label on a pass_C row; included in overlap.",
                }
            )
            have_metals.add(key)
    lit_roles = {"tbc_heo", "openalex", "campaign_xrd"}
    docs = document_inputs(m2v, evidence)
    doc_vecs = [d["vec"] for d in docs]

    rows = []
    for rec in df.itertuples(index=False):
        metals = metals_tuple(str(rec.metals))
        v_c = m2v.composition_vector(metals)
        scores = {q: cosine(v_c, query_vecs.get(q)) for q, _k in QUERIES}
        hit = best_overlap(metals, evidence, lit_roles)
        s_b = scores.get("thermal_barrier", float("nan"))
        s_t = scores.get("thermoelectric", float("nan"))
        s_c = scores.get("thermal_conductivity", float("nan"))
        if doc_vecs and v_c is not None:
            s_doc = float(np.mean([cosine(v_c, v) for v in doc_vecs]))
        else:
            s_doc = float("nan")
        verdict = informed_verdict(s_b, s_t, int(hit["n"]))
        hold = metals_key(metals) == HOLD_OUT
        rows.append(
            {
                "metals": metals_key(metals),
                "formula": getattr(rec, "formula", ""),
                "n_F": getattr(rec, "n_F", ""),
                "exp_label": getattr(rec, "exp_label", ""),
                "rho_C": getattr(rec, "rho_C", float("nan")),
                "rank_rho_C": getattr(rec, "rank_rho_C", ""),
                "gamma_M": rec.gamma_M,
                "rank_kappa": rec.rank_kappa,
                "pass_C": True,
                "hold_out_YGd": hold,
                "endmember_ok": v_c is not None,
                "s_thermal_barrier": s_b,
                "s_yttria_stabilized_zirconia": scores.get(
                    "yttria_stabilized_zirconia", float("nan")
                ),
                "s_fluorite": scores.get("fluorite", float("nan")),
                "s_thermal_conductivity": s_c,
                "s_thermoelectric": s_t,
                "s_doc": s_doc,
                "n_doc": len(doc_vecs),
                "evidence_overlap_n": int(hit["n"]),
                "evidence_metals": hit["metals"],
                "evidence_source": hit["source"],
                "evidence_doi": hit["doi"],
                "verdict_informed": verdict,
                "verdict_blind": (
                    "high_control" if not math.isnan(s_c) and s_c >= 0.35 else "low_control"
                ),
            }
        )

    out_df = pd.DataFrame(rows)
    out_df["rank_lit"] = out_df["s_thermal_barrier"].rank(ascending=False, method="first").astype(
        "Int64"
    )
    out_df["rank_lit_control"] = (
        out_df["s_thermal_conductivity"].rank(ascending=False, method="first").astype("Int64")
    )
    out_df["rank_lit_thermo"] = (
        out_df["s_thermoelectric"].rank(ascending=False, method="first").astype("Int64")
    )
    out_df["rank_lit_doc"] = (
        out_df["s_doc"].rank(ascending=False, method="first").astype("Int64")
    )
    lead = [
        "metals",
        "formula",
        "n_F",
        "rank_lit",
        "rank_kappa",
        "rank_lit_control",
        "verdict_informed",
        "s_thermal_barrier",
        "s_doc",
        "s_thermal_conductivity",
        "s_thermoelectric",
        "evidence_overlap_n",
        "hold_out_YGd",
        "gamma_M",
        "rho_C",
        "exp_label",
    ]
    cols = [c for c in lead if c in out_df.columns] + [c for c in out_df.columns if c not in lead]
    out_df = out_df[cols].sort_values("rank_lit", kind="mergesort")

    k = max(1, int(args.top_k))
    lit_top = set(out_df.nsmallest(k, "rank_lit")["metals"].astype(str))
    kappa_top = set(out_df.nsmallest(k, "rank_kappa")["metals"].astype(str))
    control_top = set(out_df.nsmallest(k, "rank_lit_control")["metals"].astype(str))
    doc_top = set(out_df.nsmallest(k, "rank_lit_doc")["metals"].astype(str))
    jac = jaccard(lit_top, kappa_top)
    jac_ctrl = jaccard(control_top, kappa_top)
    jac_doc = jaccard(doc_top, kappa_top)
    jac_doc_lit = jaccard(doc_top, lit_top)
    rho = spearman(
        out_df["gamma_M"].to_numpy(dtype=float),
        out_df["s_thermal_barrier"].to_numpy(dtype=float),
    )
    ygd_rank = out_df.loc[out_df["hold_out_YGd"], "rank_lit"]
    ygd_in_topk = HOLD_OUT in lit_top

    out = resolve(args.out)
    out.mkdir(parents=True, exist_ok=True)
    ranked_path = out / "ranked_scheme_d.csv"
    lit_path = out / "ranked_lit.csv"
    eval_path = out / "evaluation.csv"
    ev_path = out / "evidence_pool.json"
    doc_path = out / "literature_input.json"
    cmp_path = out / "rerank_compare.json"
    sum_path = out / "summary_scheme_d.json"

    out_df.to_csv(ranked_path, index=False)
    out_df.sort_values("rank_lit", kind="mergesort").to_csv(lit_path, index=False)
    eval_cols = [
        c
        for c in (
            "metals",
            "formula",
            "verdict_informed",
            "verdict_blind",
            "evidence_overlap_n",
            "evidence_source",
            "evidence_doi",
            "s_thermal_barrier",
            "s_thermoelectric",
            "hold_out_YGd",
        )
        if c in out_df.columns
    ]
    out_df[eval_cols].to_csv(eval_path, index=False)

    ev_path.write_text(
        json.dumps(json_ready({"n": len(evidence), "records": evidence}), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    doc_meta = [{k2: v2 for k2, v2 in d.items() if k2 != "vec"} for d in docs]
    n_abs = sum(1 for r in evidence if str(r.get("abstract") or "").strip())
    doc_path.write_text(
        json.dumps(
            json_ready(
                {
                    "rule": (
                        "Tshitoyan 2019: one target word, cosine to the composition vector. "
                        "Marwitz 2026 Fig. 4: title+abstract mean of in-vocabulary tokens "
                        "when the concept is not one verbatim word. mat2vec is static, so a "
                        "verbatim token is that word vector. "
                        "s_doc is the mean cosine and is not fused with rho_C or Gamma_M."
                    ),
                    "n_evidence": len(evidence),
                    "n_with_abstract": n_abs,
                    "n_doc_input": len(doc_meta),
                    "records": doc_meta,
                }
            ),
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    ygd_doc = out_df.loc[out_df["hold_out_YGd"], "rank_lit_doc"]
    compare = {
        "top_k": k,
        "jaccard_lit_vs_gamma_M": jac,
        "jaccard_doc_vs_gamma_M": jac_doc,
        "jaccard_doc_vs_lit": jac_doc_lit,
        "jaccard_control_thermal_conductivity_vs_gamma_M": jac_ctrl,
        "control_jaccard_should_be_lower": bool(jac_ctrl <= jac),
        "spearman_gamma_M_vs_s_barrier": rho,
        "lit_top": sorted(lit_top),
        "gamma_M_top": sorted(kappa_top),
        "control_top": sorted(control_top),
        "doc_top": sorted(doc_top),
        "n_doc_input": len(doc_meta),
        "n_with_abstract": n_abs,
        "YGd_hold_out_rank_lit_doc": None if ygd_doc.empty else int(ygd_doc.iloc[0]),
        "YGd_hold_out_rank_lit": None if ygd_rank.empty else int(ygd_rank.iloc[0]),
        "YGd_in_lit_top": bool(ygd_in_topk),
        "n_support": int((out_df["verdict_informed"] == "support").sum()),
        "n_weak_support": int((out_df["verdict_informed"] == "weak_support").sum()),
        "n_conflict": int((out_df["verdict_informed"] == "conflict").sum()),
        "n_ignorance": int((out_df["verdict_informed"] == "ignorance").sum()),
        "not_score0": True,
        "not_rewriting_pass_C": True,
    }
    cmp_path.write_text(
        json.dumps(json_ready(compare), indent=2, ensure_ascii=False), encoding="utf-8"
    )
    summary = {
        "scheme": "D",
        "stages": ["L1_retrieve_literature", "L2_evaluate_candidates", "L3_rerank_parallel"],
        "n_pass_C": int(len(out_df)),
        "mat2vec": str(resolve(args.mat2vec_dir) / MAT2VEC_NAME),
        "query_resolved": query_resolved,
        "missing_endmembers": sorted(set(m2v.missing)),
        "openalex": oa_notes,
        "hold_out": HOLD_OUT,
        "primary_query": "thermal_barrier",
        "control_query": "thermal_conductivity",
        "compare": compare,
        "outputs": {
            "ranked": str(ranked_path),
            "lit": str(lit_path),
            "evaluation": str(eval_path),
            "evidence": str(ev_path),
            "literature_input": str(doc_path),
        },
        "note": (
            "Scheme D ranks the 129 Scheme C passers only. "
            "rank_lit is parallel to rank_kappa; no Score0; rho_C unchanged. "
            "Composition vectors are equimolar end-member oxide averages, not pentanary tokens. "
            "s_doc is the Marwitz-style mean over domain title+abstract vectors and stays parallel."
        ),
    }
    sum_path.write_text(
        json.dumps(json_ready(summary), indent=2, ensure_ascii=False), encoding="utf-8"
    )

    print(f"Wrote {ranked_path}  n={len(out_df)}", flush=True)
    print(f"Wrote {lit_path}", flush=True)
    print(f"Wrote {eval_path}", flush=True)
    print(f"Wrote {ev_path}  evidence={len(evidence)}", flush=True)
    print(f"Wrote {cmp_path}", flush=True)
    print(f"Wrote {sum_path}", flush=True)
    print(
        f"Jaccard lit vs Gamma_M top-{k}={jac:.3f}  "
        f"doc vs Gamma_M={jac_doc:.3f}  "
        f"control vs Gamma_M={jac_ctrl:.3f}  "
        f"Spearman Gamma_M vs s_barrier={rho:.3f}  "
        f"YGd rank_lit={compare['YGd_hold_out_rank_lit']}",
        flush=True,
    )
    print("verdict:", out_df["verdict_informed"].value_counts().to_dict(), flush=True)
    print(
        "lit top:",
        ", ".join(out_df.nsmallest(k, "rank_lit")["metals"].astype(str)),
        flush=True,
    )


if __name__ == "__main__":
    main()
