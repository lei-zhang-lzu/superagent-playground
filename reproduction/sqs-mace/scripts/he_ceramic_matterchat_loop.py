"""从空集门控 SD 政策出发，把已有 SQS 弛豫 CIF 交给 MatterChat 做结构旁路。

阅读顺序
--------
1. ``greedy_from_empty``：r = gate_reward（过门为 REF−SD，未过门为 0），无 n_F。
2. ``proximity``：用 RAG 近邻化学式打分（烧绿石+、钙钛矿/C 型−）。CIF 本按萤石搭，
   LLM 说「像 AO₂」是同义反复，近邻族才有信息。
3. Gibbs / 熔点 / CHGNet 形成能只记日志，**禁止写回成分奖励**。
4. 描述符按 CN=8 并到 ranked_proximity.csv，便于和盆地表对相关。

    python scripts/he_ceramic_matterchat_loop.py --dry-run
    python scripts/he_ceramic_matterchat_loop.py --max 3
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from he_ceramic_screen import (  # noqa: E402
    DEFAULT_DATA,
    attach_descriptors,
    gate_reward,
    layout_rank_columns,
    load_data,
    spearman_vs,
)
from he_ceramic_backbone_rl import (  # noqa: E402
    FLUORITE,
    GAMMA,
    N_MAX,
    greedy_path,
    radius_of,
    solve_mdp,
    usable_elements,
)

DEFAULT_LIB = ROOT / "outputs" / "he_ceramic_screen" / "backbone_rl" / "all_n5_reward.csv"
CIF_DIRS = (
    ROOT / "outputs" / "he_ceramic_screen" / "fluorite_sqs" / "cifs",
    ROOT / "outputs" / "he_ceramic_screen" / "emix_surrogate" / "sqs_mace" / "cifs",
)
DEFAULT_OUT = ROOT / "outputs" / "he_ceramic_screen" / "matterchat_loop"
API = "http://127.0.0.1:8000"


def _json_default(obj):
    if hasattr(obj, "item"):
        return obj.item()
    return str(obj)

QUESTION = (
    "What crystal structure family is this oxide? "
    "Is cation coordination closer to fluorite AO2 (CN=8) or C-type RE2O3? "
    "Which Materials Project materials are most similar?"
)

AO2 = ("ZrO2", "HfO2", "CeO2", "ThO2", "UO2")
RE2O3 = (
    "Y2O3",
    "La2O3",
    "Sm2O3",
    "Gd2O3",
    "Dy2O3",
    "Ho2O3",
    "Er2O3",
    "Tm2O3",
    "Yb2O3",
    "Lu2O3",
)
RUTILE_OX = ("Nb2O5", "MoO3", "WO3", "MoO2", "WO2")

SEED_ROLES = (
    ("Y-Dy-Ho-Er-Tm", "from_empty_score0_family", False),
    ("Zr-Hf-Ce-Tm-Lu", "basin_no_Yb", False),
    ("Zr-Hf-Ce-Y-Sm", "exp_single_phase", False),
    ("Zr-Hf-Ce-Yb-Lu", "basin_has_Yb", True),
    ("Zr-Hf-Y-Tm-Lu", "no_Ce_contrast", False),
)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--library", type=Path, default=DEFAULT_LIB)
    p.add_argument("--data", type=Path, default=DEFAULT_DATA)
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument("--cn", type=int, default=6)
    p.add_argument("--max", type=int, default=3, dest="max_n")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--skip-yb-rank", action="store_true", default=True)
    p.add_argument("--api", type=str, default=API)
    p.add_argument("--poll-interval", type=float, default=8.0)
    p.add_argument("--max-wait", type=float, default=1800.0)
    p.add_argument("--rag", action="store_true", default=True)
    return p.parse_args()


def http_json(method: str, url: str, body=None, timeout: float = 120):
    data = None
    headers = {"Accept": "application/json"}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "replace")
            return resp.status, json.loads(raw or "{}")
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            parsed = json.loads(raw)
        except Exception:
            parsed = {"detail": raw}
        return e.code, parsed


def health(api: str) -> dict:
    try:
        code, data = http_json("GET", f"{api}/api/health", timeout=15)
    except urllib.error.URLError as e:
        raise SystemExit(
            f"MatterChat not reachable at {api}: {e}\n"
            "Start the local MatterChat API (default http://127.0.0.1:8000), e.g.\n"
            "  powershell -File F:\\cursor_project\\cursor_project\\start-all.ps1 "
            "-SkipScigen -SkipFlask\n"
            "Or set MATTERCHAT_API_URL."
        ) from e
    if code != 200:
        raise SystemExit(f"MatterChat health HTTP {code}: {data}")
    return data


def compact_metals(metals: str) -> str:
    return "".join(metals.split("-"))


def find_cif(metals: str) -> Path | None:
    stem = compact_metals(metals)
    names = (f"{stem}_sqs_relaxed.cif", f"{stem}_sqs_init.cif")
    for folder in CIF_DIRS:
        for name in names:
            p = folder / name
            if p.is_file():
                return p
    return None


def classify_formula(formula: str) -> str:
    """把 MP 近邻化学式粗分成萤石 / C 型 / 烧绿石 / 钙钛矿 / 金红石。用于 proximity，不是空间群。"""
    f = formula.replace(" ", "")
    if any(x in f for x in AO2):
        return "fluorite_AO2"
    if f.endswith("2O7") and any(x in f for x in ("Zr", "Hf", "Ce")):
        return "pyrochlore_fluorite_related"
    if any(x in f for x in RE2O3):
        return "C_type_RE2O3"
    if f.endswith("O3") and not f.endswith("2O3"):
        return "perovskite_REO3"
    if any(x in f for x in RUTILE_OX):
        return "rutile_like"
    return "other"


def text_proximity(answer: str) -> float:
    t = (answer or "").lower()
    score = 0.0
    if any(
        w in t
        for w in (
            "fluorite",
            "fm-3m",
            "fm3m",
            "ao2",
            "cn=8",
            "cn = 8",
            "coordination 8",
            "eight-coordinate",
        )
    ):
        score += 1.0
    if any(
        w in t
        for w in (
            "c-type",
            "c type",
            "bixbyite",
            "ia-3",
            "ia3",
            "sesquioxide",
            "re2o3",
            "cn=6",
            "six-coordinate",
        )
    ):
        score -= 1.0
    return score


def proximity(neighbors: list[dict], has_yb: bool, answer: str = "") -> dict:
    """近邻族打分。有 Yb 的 CHGNet 嵌入不用于排名（与 E_mix 同一条禁令）。"""
    tags = [classify_formula(str(n.get("formula", ""))) for n in neighbors]
    n_ao2 = tags.count("fluorite_AO2")
    n_c = tags.count("C_type_RE2O3")
    n_r = tags.count("rutile_like")
    n_pyr = tags.count("pyrochlore_fluorite_related")
    n_pv = tags.count("perovskite_REO3")
    if neighbors:
        score = float(2 * n_ao2 + n_pyr - n_c - n_r - n_pv)
        source = "rag_neighbors"
    else:
        score = text_proximity(answer)
        source = "answer_keywords"
    if has_yb:
        usable = False
        note = "has_Yb: CHGNet embedding not used for ranking"
    else:
        usable = True
        note = ""
    return {
        "n_AO2": n_ao2,
        "n_RE2O3": n_c,
        "n_rutile": n_r,
        "n_pyrochlore": n_pyr,
        "n_perovskite": n_pv,
        "proximity": score,
        "proximity_source": source,
        "usable_for_rank": usable,
        "note": note,
        "neighbor_tags": tags,
    }


def greedy_from_empty(lib_path: Path, data_path: Path, cn: int) -> dict:
    """在已有五元库上用 r=Score₀ 从空集 DP。默认 CN=6 与 MDP 库一致。"""
    data = load_data(data_path)
    props = data["elements"]
    pool = usable_elements(props, cn)
    skipped = [e for e in props if e not in pool]
    if skipped:
        print(f"Pool CN={cn} dropped {skipped}")
    if not Path(lib_path).is_file():
        legacy = ROOT / "outputs" / "he_ceramic_screen" / "backbone_rl" / "all_n5n6_reward.csv"
        if legacy.is_file():
            print(f"n=5 library missing; filtering {legacy.name}")
            lib_path = legacy
    lib = pd.read_csv(lib_path)
    if "n" in lib.columns:
        lib = lib[lib["n"] == 5].copy()
    lib["mask"] = lib["metals"].map(
        lambda s: sum(1 << pool.index(e) for e in s.split("-") if e in pool)
        if all(e in pool for e in str(s).split("-"))
        else -1
    )
    lib = lib[lib["mask"] >= 0].copy()
    data = load_data(data_path)
    lib = attach_descriptors(
        lib,
        data["elements"],
        data["structure_pair_scores"],
        cn,
        experimental=data.get("experimental", {}),
    )
    lib["reward"] = lib.apply(gate_reward, axis=1)
    w = {k: 0.0 for k in ("w_F", "w_T", "w_O", "w_delta", "w_S", "w_R", "w_seq")}
    V, policy, _, _ = solve_mdp(lib, pool, w, GAMMA)
    path = greedy_path(pool, policy)
    els = [e for e in path if e != "STOP"]
    return {
        "start": "empty",
        "pool": pool,
        "greedy_sd": path,
        "greedy_metals": "-".join(els),
        "greedy_n": len(els),
        "greedy_n_F": sum(e in FLUORITE for e in els),
        "V_empty": float(V[0]),
        "n_library": int(len(lib)),
        "n_max": N_MAX,
    }


def build_queue(greedy_metals: str, max_n: int, skip_yb_rank: bool) -> list[dict]:
    seen = set()
    rows = []
    ordered = [(greedy_metals, "from_empty_sd_greedy", "Yb" in greedy_metals.split("-"))]
    for metals, role, has_yb in SEED_ROLES:
        ordered.append((metals, role, has_yb))
    for metals, role, has_yb in ordered:
        key = "-".join(sorted(metals.split("-")))
        if key in seen:
            continue
        cif = find_cif(metals)
        if cif is None:
            continue
        if skip_yb_rank and has_yb:
            # still upload one Yb diagnostic at the end if room
            rows.append(
                {
                    "metals": metals,
                    "role": role,
                    "has_Yb": True,
                    "cif": str(cif),
                    "rank_eligible": False,
                }
            )
        else:
            rows.append(
                {
                    "metals": metals,
                    "role": role,
                    "has_Yb": has_yb,
                    "cif": str(cif),
                    "rank_eligible": not has_yb,
                }
            )
        seen.add(key)
    eligible = [r for r in rows if r["rank_eligible"]]
    yb = [r for r in rows if not r["rank_eligible"]]
    picked = eligible[:max_n]
    if len(picked) < max_n and yb:
        picked.append(yb[0])
    return picked[:max_n]


def upload_cif(api: str, cif_path: Path) -> dict:
    text = cif_path.read_text(encoding="utf-8", errors="replace")
    code, data = http_json(
        "POST",
        f"{api}/api/session/upload-cif",
        {"cif_content": text},
        timeout=120,
    )
    if code != 200:
        raise SystemExit(f"upload-cif failed HTTP {code}: {data}")
    return data


def chat_async_poll(api: str, session_id: str, question: str, rag: bool, interval: float, max_wait: float) -> dict:
    code, data = http_json(
        "POST",
        f"{api}/api/chat/async",
        {"session_id": session_id, "question": question, "zh": True, "use_rag": rag},
        timeout=30,
    )
    if code != 200:
        raise SystemExit(f"chat-async failed HTTP {code}: {data}")
    job_id = data["job_id"]
    deadline = time.time() + max_wait
    while True:
        c2, st = http_json("GET", f"{api}/api/chat/jobs/{job_id}", timeout=30)
        status = st.get("status")
        print(f"  job {job_id[:8]}… {status} elapsed={st.get('elapsed_sec')}")
        if status == "done":
            return st
        if status in ("error", "cancelled"):
            raise SystemExit(f"MatterChat job {status}: {st}")
        if time.time() > deadline:
            raise SystemExit(f"timeout waiting for job {job_id}")
        time.sleep(interval)


def main() -> None:
    args = parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    start = greedy_from_empty(args.library, args.data, args.cn)
    print("Track B from empty (reward = REF-SD if pass_gate else 0):")
    print("  greedy:", " → ".join(start["greedy_sd"]))
    print(f"  n_F={start['greedy_n_F']}  V(∅)={start['V_empty']:.4f}")

    queue = build_queue(start["greedy_metals"], args.max_n, args.skip_yb_rank)
    print(f"CIF queue ({len(queue)}):")
    for q in queue:
        print(f"  {q['role']:28} {q['metals']:22} {Path(q['cif']).name}")

    (out / "from_empty.json").write_text(
        json.dumps(start, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    pd.DataFrame(queue).to_csv(out / "cif_queue.csv", index=False)

    if args.dry_run:
        print("Dry run: no MatterChat calls.")
        print(f"Wrote {out}")
        return

    h = health(args.api)
    print("MatterChat health:", json.dumps({k: h.get(k) for k in ("status", "model_loaded", "device")}, ensure_ascii=False))

    results = []
    for i, item in enumerate(queue, start=1):
        print(f"\n[{i}/{len(queue)}] upload {item['metals']}")
        session = upload_cif(args.api, Path(item["cif"]))
        sid = session["session_id"]
        print(f"  session={sid} formula={session.get('formula')} sg={session.get('space_group')}")
        job = chat_async_poll(
            args.api, sid, QUESTION, args.rag, args.poll_interval, args.max_wait
        )
        result = job.get("result") or {}
        neighbors = result.get("rag_neighbors") or []
        prox = proximity(neighbors, item["has_Yb"], result.get("answer") or "")
        rec = {
            **item,
            "session_id": sid,
            "mc_formula": result.get("formula") or session.get("formula"),
            "space_group": session.get("space_group"),
            "answer": result.get("answer"),
            "rag_used": result.get("rag_used"),
            "rag_neighbors": neighbors,
            "gibbs_per_atom": result.get("gibbs_per_atom"),
            "melting_point_c": result.get("melting_point_c"),
            "cache_hit": result.get("cache_hit"),
            **prox,
        }
        results.append(rec)
        print(f"  proximity={prox['proximity']} AO2={prox['n_AO2']} RE2O3={prox['n_RE2O3']} usable={prox['usable_for_rank']}")

    data = load_data(args.data)
    props = data["elements"]
    pair_scores = data["structure_pair_scores"]
    desc_cn = 8
    df_all = attach_descriptors(
        pd.DataFrame(results),
        props,
        pair_scores,
        desc_cn,
        experimental=data.get("experimental", {}),
    )
    ranked_df = df_all[df_all["usable_for_rank"] == True].copy()  # noqa: E712
    if not ranked_df.empty:
        ranked_df = ranked_df.sort_values("proximity", ascending=False).reset_index(drop=True)
        ranked_df.insert(0, "rank_proximity", list(range(1, len(ranked_df) + 1)))
        ranked_df = layout_rank_columns(
            ranked_df,
            (
                "rank_proximity",
                "proximity",
                "role",
                "formula",
                "metals",
                "space_group",
            ),
        )
        ranked_df.drop(columns=["answer"], errors="ignore").to_csv(
            out / "ranked_proximity.csv", index=False
        )
        corr = spearman_vs(ranked_df, "proximity")
        if not corr.empty:
            corr.to_csv(out / "corr_proximity_vs_descriptors.csv", index=False)
    ranked = ranked_df.to_dict(orient="records") if not ranked_df.empty else []
    results = df_all.to_dict(orient="records")
    next_target = ranked[0]["metals"] if ranked else None
    summary = {
        "track": "B_from_empty_matterchat",
        "start": "empty",
        "composition_reward": "REF-SD if pass_gate else 0 (no n_F; smaller SD ranks first after the gate)",
        "structure": "existing fluorite SQS relaxed CIF",
        "feedback": "RAG neighbor family vs fluorite AO2 target",
        "not_in_reward": ["gibbs_per_atom", "melting_point", "CHGNet_E", "XRD_labels"],
        "from_empty": start,
        "n_uploaded": len(results),
        "ranked_metals": [r["metals"] for r in ranked],
        "closest_to_fluorite_target": next_target,
        "note": (
            "CIF geometry is already fluorite SQS, so space group is not discovery. "
            "RAG neighbors are the only non-tautological check. "
            "Do not write Gibbs/E_mix into the composition MDP."
        ),
    }
    (out / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False, default=_json_default),
        encoding="utf-8",
    )
    slim = [{k: v for k, v in r.items() if k != "answer"} for r in results]
    pd.DataFrame(slim).to_csv(out / "feedback.csv", index=False)
    (out / "answers.json").write_text(
        json.dumps(results, indent=2, ensure_ascii=False, default=_json_default),
        encoding="utf-8",
    )
    print("\nClosest to fluorite target (RAG, Yb-free):", next_target)
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
