"""贪心加元素：顺序可换（可先锁 Y），重加权 Score₀ 的六项，使路径含 Zr–Hf–Ce–Y。

阅读顺序
--------
1. ``score_with``：只用已有 S_* 列做线性组合，不改 JSON、不写 n_F。
2. ``greedy_from``：每步选使「含当前前缀∪{e} 的五元」最高分的 e。平手按元素池顺序（实验标签不参与）。
3. ``search_weights``：在单纯形上随机抽权重，看从空集 / 从 Y 出发能否盖住 TARGET。

口径
----
- n=5 时 S_config≡1；无 Nb 时盆地与纯稀土 S_valence≡1。真正在调的是 δᵣ、结构族、Tm、氧化物焓。
- 调到锁住目标 = 把目标写进权重，不是从默认 Score₀ 发现骨架。
- 默认 WEIGHTS 不含 n_F（见 he_ceramic_screen.py）；``--allow-nF`` 才把 n_F/3 加进对照搜索。

    python scripts/he_ceramic_greedy_retune.py
    python scripts/he_ceramic_greedy_retune.py --allow-nF
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from he_ceramic_lock_ladder import enumerate_n5  # noqa: E402
from he_ceramic_screen import DEFAULT_DATA, load_data  # noqa: E402

SCORE_KEYS = (
    "S_config",
    "S_delta_r",
    "S_valence",
    "S_structure",
    "S_Tm",
    "S_oxide",
)
TARGET = ("Zr", "Hf", "Ce", "Y")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=DEFAULT_DATA)
    p.add_argument(
        "--out",
        type=Path,
        default=ROOT / "outputs" / "he_ceramic_screen" / "greedy_retune",
    )
    p.add_argument("--cn", type=int, default=8, choices=(6, 8))
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--n-draw", type=int, default=800)
    p.add_argument("--start", type=str, default="Y", help="Comma list, or empty for from-scratch.")
    p.add_argument(
        "--allow-nF",
        action="store_true",
        help="Also search with n_F/3 in the linear score (needed to keep Ce after Y).",
    )
    return p.parse_args()


def score_with(df: pd.DataFrame, w: dict[str, float]) -> np.ndarray:
    s = np.zeros(len(df), dtype=float)
    for k in SCORE_KEYS:
        s += float(w.get(k, 0.0)) * df[k].to_numpy(dtype=float)
    if w.get("n_F", 0.0) or w.get("S_nF", 0.0):
        coef = float(w.get("n_F", 0.0) or w.get("S_nF", 0.0))
        s += coef * (df["n_F"].to_numpy(dtype=float) / 3.0)
    return s


def membership(df: pd.DataFrame, pool: list[str]) -> np.ndarray:
    mat = np.zeros((len(df), len(pool)), dtype=bool)
    idx = {e: i for i, e in enumerate(pool)}
    for r, els in enumerate(df["els"]):
        for e in els:
            mat[r, idx[e]] = True
    return mat


def greedy_from(
    start: tuple[str, ...],
    scores: np.ndarray,
    member: np.ndarray,
    pool: list[str],
    n_final: int = 5,
) -> dict:
    idx = {e: i for i, e in enumerate(pool)}
    prefix: list[str] = list(start)
    steps = []
    for e in prefix:
        if e not in idx:
            raise SystemExit(f"Start element {e} not in CN pool.")

    def mask_for(els: list[str]) -> np.ndarray:
        m = np.ones(len(scores), dtype=bool)
        for el in els:
            m &= member[:, idx[el]]
        return m

    while len(prefix) < n_final:
        m0 = mask_for(prefix)
        best_e = None
        best_q = -np.inf
        best_row = -1
        for e in pool:
            if e in prefix:
                continue
            m = m0 & member[:, idx[e]]
            if not m.any():
                continue
            rows = np.flatnonzero(m)
            j = int(np.argmax(scores[rows]))
            q = float(scores[rows[j]])
            if q > best_q + 1e-12:
                best_q = q
                best_e = e
                best_row = int(rows[j])
        if best_e is None:
            break
        prefix.append(best_e)
        steps.append(
            {
                "add": best_e,
                "best_score": best_q,
                "best_formula": FORMULAS[best_row],
            }
        )
    return {"path": prefix, "steps": steps}


# filled in main after df exists
FORMULAS: list[str] = []


def named_weight_grid(allow_nf: bool = False) -> list[dict[str, float]]:
    """Hand recipes + default. Keys are SCORE_KEYS."""
    recipes = [
        dict(WEIGHTS),
        {  # drop the two terms that reward RE-only
            "S_config": 0.08,
            "S_delta_r": 0.0,
            "S_valence": 0.17,
            "S_structure": 0.0,
            "S_Tm": 0.50,
            "S_oxide": 0.25,
        },
        {
            "S_config": 0.0,
            "S_delta_r": 0.0,
            "S_valence": 0.0,
            "S_structure": 0.0,
            "S_Tm": 1.0,
            "S_oxide": 0.0,
        },
        {
            "S_config": 0.0,
            "S_delta_r": 0.0,
            "S_valence": 0.0,
            "S_structure": 0.0,
            "S_Tm": 0.6,
            "S_oxide": 0.4,
        },
        {
            "S_config": 0.08,
            "S_delta_r": 0.05,
            "S_valence": 0.17,
            "S_structure": 0.05,
            "S_Tm": 0.45,
            "S_oxide": 0.20,
        },
        {
            "S_config": 0.0,
            "S_delta_r": 0.0,
            "S_valence": 0.0,
            "S_structure": 0.25,
            "S_Tm": 0.75,
            "S_oxide": 0.0,
        },
    ]
    if allow_nf:
        recipes.append(
            {
                "S_config": 0.08,
                "S_delta_r": 0.05,
                "S_valence": 0.17,
                "S_structure": 0.05,
                "S_Tm": 0.25,
                "S_oxide": 0.10,
                "n_F": 1.5,
            }
        )
        recipes.append({**dict(WEIGHTS), "n_F": 1.2})
    return recipes


def normalize(w: dict[str, float]) -> dict[str, float]:
    tot = sum(max(0.0, float(w.get(k, 0.0))) for k in SCORE_KEYS)
    if tot <= 0:
        out = {k: 1.0 / len(SCORE_KEYS) for k in SCORE_KEYS}
    else:
        out = {k: max(0.0, float(w.get(k, 0.0))) / tot for k in SCORE_KEYS}
    if float(w.get("n_F", 0.0)) > 0:
        out["n_F"] = float(w["n_F"])
    return out


def hits_target(path: list[str]) -> bool:
    return set(TARGET) <= set(path)


def evaluate_weights(
    w: dict[str, float],
    df: pd.DataFrame,
    member: np.ndarray,
    pool: list[str],
    starts: list[tuple[str, ...]],
) -> dict:
    w = normalize(w)
    scores = score_with(df, w)
    start_rows = []
    all_hit = True
    for start in starts:
        g = greedy_from(start, scores, member, pool)
        hit = hits_target(g["path"])
        all_hit = all_hit and hit
        n_t = sum(e in TARGET for e in g["path"])
        start_rows.append(
            {
                "start": "-".join(start) if start else "(empty)",
                "path": " -> ".join(g["path"]),
                "hit_ZrHfCeY": hit,
                "n_target": n_t,
                "steps": g["steps"],
            }
        )
    top_i = int(np.argmax(scores))
    return {
        "weights": w,
        "all_starts_hit": all_hit,
        "mean_n_target": float(np.mean([r["n_target"] for r in start_rows])),
        "top1": FORMULAS[top_i],
        "top1_score": float(scores[top_i]),
        "starts": start_rows,
    }


def search_weights(
    df: pd.DataFrame,
    member: np.ndarray,
    pool: list[str],
    starts: list[tuple[str, ...]],
    n_draw: int,
    seed: int,
    allow_nf: bool = False,
) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    recs = []
    for w in named_weight_grid(allow_nf):
        recs.append(evaluate_weights(w, df, member, pool, starts))
    for _ in range(n_draw):
        raw = rng.dirichlet(np.ones(len(SCORE_KEYS)))
        w = {k: float(raw[i]) for i, k in enumerate(SCORE_KEYS)}
        if allow_nf:
            w["n_F"] = float(rng.uniform(0.4, 2.0))
        recs.append(evaluate_weights(w, df, member, pool, starts))
    # extra: concentrate mass on Tm vs oxide vs delta
    for tm in np.linspace(0.2, 0.95, 8):
        for ox in (0.0, 0.1, 0.2, 0.3):
            rest = max(0.0, 1.0 - tm - ox)
            w = {
                "S_config": 0.0,
                "S_delta_r": rest * 0.2,
                "S_valence": 0.0,
                "S_structure": rest * 0.2,
                "S_Tm": tm,
                "S_oxide": ox + rest * 0.6,
            }
            recs.append(evaluate_weights(w, df, member, pool, starts))
    rows = []
    for rec in recs:
        rows.append(
            {
                "all_starts_hit": rec["all_starts_hit"],
                "mean_n_target": rec["mean_n_target"],
                "top1": rec["top1"],
                **{k: rec["weights"].get(k, 0.0) for k in SCORE_KEYS},
                "n_F": rec["weights"].get("n_F", 0.0),
                "starts_json": json.dumps(rec["starts"], ensure_ascii=False),
            }
        )
    out = pd.DataFrame(rows).drop_duplicates(
        subset=list(SCORE_KEYS) + ["mean_n_target"], keep="first"
    )
    return out.sort_values(
        ["all_starts_hit", "mean_n_target"], ascending=[False, False]
    ).reset_index(drop=True), recs


def parse_start(s: str) -> tuple[str, ...]:
    s = s.strip()
    if not s or s in {"empty", "none", "-"}:
        return ()
    return tuple(x.strip() for x in s.split(",") if x.strip())


def main() -> None:
    raise SystemExit(
        "Score0 weight search was retired. Screening is a VEC/no-rutile/SD-floor gate "
        "plus radius_SD_A rank (see he_ceramic_screen.py / he_ceramic_basin.py)."
    )
    data = load_data(args.data)
    df, pool = enumerate_n5(
        data["elements"], data["structure_pair_scores"], data.get("experimental", {}), args.cn
    )
    FORMULAS = df["formula"].astype(str).tolist()
    member = membership(df, pool)

    xor_rows = []
    for metals, note in (
        ("Zr-Hf-Ce-Y-Lu", "Ce+Y (target pentad + Lu)"),
        ("Zr-Hf-Y-Yb-Lu", "Y but drop Ce"),
        ("Zr-Hf-Ce-Yb-Lu", "Ce but drop Y"),
    ):
        row = df[df["metals"] == metals]
        if row.empty:
            continue
        r = row.iloc[0]
        xor_rows.append(
            {
                "metals": metals,
                "note": note,
                **{k: float(r[k]) for k in SCORE_KEYS},
                "Score0": float(r["Score0"]),
            }
        )
    xor = pd.DataFrame(xor_rows)

    user_start = parse_start(args.start)
    starts = [(), ("Y",), user_start]
    # unique while preserving order
    seen: set[tuple[str, ...]] = set()
    uniq = []
    for st in starts:
        if st not in seen:
            seen.add(st)
            uniq.append(st)
    starts = uniq

    table, recs = search_weights(
        df, member, pool, starts, args.n_draw, args.seed, args.allow_nF
    )
    out = Path(args.out) / (f"cn{args.cn}_nF" if args.allow_nF else f"cn{args.cn}")
    out.mkdir(parents=True, exist_ok=True)
    table.drop(columns=["starts_json"]).to_csv(out / "weight_search.csv", index=False)
    xor.to_csv(out / "ce_xor_y.csv", index=False)

    hits = [r for r in recs if r["all_starts_hit"]]
    best = max(recs, key=lambda r: (r["all_starts_hit"], r["mean_n_target"], -abs(r["weights"]["S_delta_r"] - WEIGHTS["S_delta_r"])))
    (out / "best.json").write_text(json.dumps(best, indent=2, ensure_ascii=False), encoding="utf-8")
    (out / "hits.json").write_text(
        json.dumps(hits[:20], indent=2, ensure_ascii=False), encoding="utf-8"
    )

    print(f"Starts: {[('-'.join(s) if s else 'empty') for s in starts]}")
    print(f"Draws recorded: {len(table)}  full hits: {len(hits)}")
    print("Best (hit, n_target):")
    print(json.dumps(best["weights"], indent=2))
    for st in best["starts"]:
        print(f"  {st['start']}: {st['path']}  hit={st['hit_ZrHfCeY']} n_target={st['n_target']}")
    print(f"top1 under these weights: {best['top1']}")
    print(f"\nWrote {out}")


if __name__ == "__main__":
    main()
