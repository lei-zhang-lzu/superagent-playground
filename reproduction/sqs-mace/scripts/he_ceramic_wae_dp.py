"""在 WAE 配方库上做从空集的精确 DP（不锁 n_F）。

与 ``he_ceramic_backbone_rl.py`` 独立：终点奖励是本仓库的门控 ``REF−radius_SD_A``
（未过 VEC/无金红石/SD 下限门则为 0），不是 WAE 里旧的 Score₀。

    python scripts/he_ceramic_wae_dp.py
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
WAE_ROOT = Path(
    os.environ.get("SQS_MACE_WAE_ROOT") or (ROOT.parent / "WAE-GAD-TERM-new")
)
DEFAULT_DB = WAE_ROOT / "data" / "data_base.csv"
DEFAULT_OUT = ROOT / "outputs" / "he_ceramic_screen" / "wae_dp"

FLUORITE = ("Zr", "Hf", "Ce")
RUTILE = ("Nb", "Mo", "W")
GAMMA = 1.0
N_MIN, N_MAX = 5, 5
KEEP_COLS = (
    "n",
    "formula",
    "metals",
    "family",
    "n_F",
    "n_rutile",
    "radius_SD_A",
    "reward",
    "rank_sd",
    "delta_r_pct",
    "S_valence",
    "S_structure",
    "S_oxide",
    "S_Tm",
    "S_config",
    "strict_pass",
    "source",
    "exp_label",
    "label_source",
    "score0_origin",
)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db", type=Path, default=DEFAULT_DB)
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument("--gamma", type=float, default=GAMMA)
    p.add_argument("--temperature", type=float, default=0.08)
    p.add_argument("--n-rollouts", type=int, default=5000)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument(
        "--strict-only",
        action="store_true",
        help="Restrict terminals to WAE strict_pass=1 (not the default).",
    )
    return p.parse_args()


def _import_wae():
    if not WAE_ROOT.is_dir():
        raise SystemExit(f"WAE project not found: {WAE_ROOT}")
    sys.path.insert(0, str(WAE_ROOT))
    from src.config import ELEMENTS  # noqa: WPS433
    from src.utils.descriptors import apply_strict_screening, compute_descriptors  # noqa: WPS433

    return list(ELEMENTS), compute_descriptors, apply_strict_screening


def family_of(metals: set[str]) -> str:
    n_f = len(metals & set(FLUORITE))
    n_rut = len(metals & set(RUTILE))
    if n_rut:
        return "contains_NbMoW"
    if n_f == 0:
        return "RE_only"
    if n_f == 3:
        return "ZrHfCe+RE"
    return f"partial_fluorite_{n_f}"


def exp_label(row: pd.Series) -> str:
    if str(row.get("source", "")) != "experiment":
        return "untested"
    if float(row.get("single_phase", 0.0)) > 0.5:
        return "single_phase"
    return "completed_not_listed"


def _annotate(df: pd.DataFrame, pool: list[str]) -> pd.DataFrame:
    out = df.copy()
    out["n"] = out[pool].sum(axis=1).astype(int)
    out["metals"] = out.apply(
        lambda r: "-".join(e for e in pool if float(r[e]) > 0.5), axis=1
    )
    out["mask"] = out.apply(
        lambda r: sum(1 << pool.index(e) for e in r["metals"].split("-")),
        axis=1,
    )
    out["n_F"] = out[list(FLUORITE)].sum(axis=1).astype(int)
    out["n_rutile"] = out[list(RUTILE)].sum(axis=1).astype(int)
    out["family"] = [family_of(set(m.split("-"))) for m in out["metals"]]
    out["exp_label"] = out.apply(exp_label, axis=1)
    return out


def _overlay_gate_sd_reward(lib: pd.DataFrame) -> pd.DataFrame:
    """Replace WAE Score0 reward with this repo's gate + radius_SD_A."""
    scripts = str(ROOT / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    from he_ceramic_screen import (  # noqa: WPS433
        DEFAULT_DATA,
        attach_descriptors,
        gate_reward,
        load_data,
        rank_frame,
    )

    data = load_data(DEFAULT_DATA)
    out = attach_descriptors(
        lib,
        data["elements"],
        data["structure_pair_scores"],
        8,
        experimental=data.get("experimental", {}),
    )
    out["reward"] = out.apply(gate_reward, axis=1)
    out = rank_frame(out)
    out["rank_reward"] = out["reward"].rank(ascending=False, method="min").astype(int)
    out["rank_sd"] = out["rank"]
    return out.sort_values("reward", ascending=False).reset_index(drop=True)


def score_n6(pool: list[str], compute_descriptors, apply_strict_screening) -> pd.DataFrame:
    n_el = len(pool)
    combos = list(combinations(range(n_el), 6))
    sel = np.zeros((len(combos), n_el), dtype=np.float64)
    for i, comb in enumerate(combos):
        sel[i, list(comb)] = 1.0
    desc = compute_descriptors(sel)
    strict = apply_strict_screening(desc)
    rows = []
    for i, comb in enumerate(combos):
        metals = [pool[j] for j in comb]
        rec = {e: float(e in metals) for e in pool}
        rec.update(
            {
                "formula": "".join(metals),
                "source": "computed_n6",
                "single_phase": 0.0,
                "label_source": "unlabeled",
                "score0_origin": "retired",
                "delta_r_pct": float(desc["delta_r_pct"][i]),
                "S_valence": float(desc["S_valence"][i]),
                "S_structure": float(desc["S_structure"][i]),
                "S_oxide": float(desc["S_oxide"][i]),
                "S_Tm": float(desc["S_Tm"][i]),
                "S_config": float(desc["S_config"][i]),
                "strict_pass": float(strict[i]),
            }
        )
        rows.append(rec)
    return pd.DataFrame(rows)


def load_wae_library(path: Path, strict_only: bool) -> tuple[pd.DataFrame, list[str]]:
    if not path.is_file():
        raise SystemExit(f"WAE database not found: {path}")
    pool, _, _ = _import_wae()
    raw = pd.read_csv(path)
    missing = [e for e in pool if e not in raw.columns]
    if missing:
        raise SystemExit(f"WAE CSV missing element columns: {missing}")
    raw = _annotate(raw, pool)
    n5 = raw[raw["n"] == 5].copy()
    if n5["mask"].nunique() != len(n5):
        n5 = n5.drop_duplicates("mask", keep="first")
    n5["score0_origin"] = "data_base.csv"
    lib = n5
    if lib["mask"].nunique() != len(lib):
        lib = lib.drop_duplicates("mask", keep="first")
    if strict_only:
        lib = lib[lib["strict_pass"].astype(float) > 0.5].copy()
        if lib.empty:
            raise SystemExit("No strict_pass=1 terminals.")
    expected = 4368
    if not strict_only and len(lib) != expected:
        print(f"Warning: expected {expected} n=5 recipes, got {len(lib)}")
    lib = _overlay_gate_sd_reward(lib)
    return lib, pool


def gap_table(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for key, mask in (
        ("n_F=0 RE_only", (df["n_F"] == 0) & (df["n_rutile"] == 0)),
        ("n_F=1 no rutile", (df["n_F"] == 1) & (df["n_rutile"] == 0)),
        ("n_F=2 no rutile", (df["n_F"] == 2) & (df["n_rutile"] == 0)),
        ("n_F=3 backbone", (df["n_F"] == 3) & (df["n_rutile"] == 0)),
        ("contains_NbMoW", df["n_rutile"] > 0),
    ):
        sub = df[mask]
        if sub.empty:
            continue
        rows.append(
            {
                "group": key,
                "count": int(len(sub)),
                "n5": int((sub["n"] == 5).sum()),
                "n6": int((sub["n"] == 6).sum()),
                "reward_min": float(sub["reward"].min()),
                "reward_mean": float(sub["reward"].mean()),
                "reward_max": float(sub["reward"].max()),
                "sd_max": float(sub["radius_SD_A"].max()) if "radius_SD_A" in sub.columns else float("nan"),
                "n_exp": int((sub["exp_label"] != "untested").sum()),
            }
        )
    return pd.DataFrame(rows)


def solve_mdp(df: pd.DataFrame, pool: list[str], gamma: float):
    n_el = len(pool)
    r_of = {int(m): float(r) for m, r in zip(df["mask"], df["reward"])}
    masks_by_k = [[] for _ in range(N_MAX + 1)]
    for k in range(N_MAX + 1):
        for comb in combinations(range(n_el), k):
            m = 0
            for i in comb:
                m |= 1 << i
            masks_by_k[k].append(m)
    V: dict[int, float] = {}
    policy: dict[int, tuple[str, int | None]] = {}
    for k in range(N_MAX, -1, -1):
        for m in masks_by_k[k]:
            qs = []
            if k < N_MAX:
                for i in range(n_el):
                    if (m >> i) & 1:
                        continue
                    qs.append((gamma * V[m | (1 << i)], "add", i))
            if N_MIN <= k <= N_MAX:
                qs.append((r_of.get(m, -1e18), "stop", None))
            if not qs:
                V[m] = -1e18
                policy[m] = ("stop", None)
                continue
            best = max(qs, key=lambda t: t[0])
            V[m] = float(best[0])
            policy[m] = (best[1], best[2])
    return V, policy, r_of


def q_values(mask: int, pool: list[str], V: dict, r_of: dict, gamma: float):
    n_el = len(pool)
    k = int(mask.bit_count())
    actions = []
    qs = []
    if k < N_MAX:
        for i in range(n_el):
            if (mask >> i) & 1:
                continue
            actions.append(("add", i))
            qs.append(gamma * V[mask | (1 << i)])
    if N_MIN <= k <= N_MAX and mask in r_of:
        actions.append(("stop", None))
        qs.append(r_of[mask])
    return actions, np.asarray(qs, dtype=float)


def softmax(qs: np.ndarray, temperature: float) -> np.ndarray:
    z = (qs - qs.max()) / max(temperature, 1e-6)
    e = np.exp(z)
    return e / e.sum()


def rollout(pool, V, r_of, gamma, temperature, rng) -> dict:
    mask = 0
    added = []
    for _ in range(N_MAX + 1):
        actions, qs = q_values(mask, pool, V, r_of, gamma)
        if not actions:
            break
        if temperature <= 0:
            j = int(np.argmax(qs))
        else:
            p = softmax(qs, temperature)
            j = int(rng.choice(len(actions), p=p))
        kind, idx = actions[j]
        if kind == "stop":
            break
        mask |= 1 << idx
        added.append(pool[idx])
        if mask.bit_count() == N_MAX:
            break
    metals = [pool[i] for i in range(len(pool)) if (mask >> i) & 1]
    s = set(metals)
    return {
        "n": len(metals),
        "n_F": len(s & set(FLUORITE)),
        "n_rutile": len(s & set(RUTILE)),
        "family": family_of(s),
        "formula": "".join(metals),
        "metals": "-".join(metals),
        "order": "-".join(added),
        "reward": r_of.get(mask, float("nan")),
    }


def greedy_path(pool, policy) -> list[str]:
    mask = 0
    steps = []
    for _ in range(N_MAX + 1):
        kind, idx = policy[mask]
        if kind == "stop":
            steps.append("STOP")
            break
        steps.append(pool[idx])
        mask |= 1 << idx
    return steps


def q_from_empty(pool, V, r_of, gamma: float) -> pd.DataFrame:
    """First-step Q at s=∅. This is the 'start from 0' ranking."""
    actions, qs = q_values(0, pool, V, r_of, gamma)
    rows = []
    for (kind, idx), q in zip(actions, qs):
        name = pool[idx] if kind == "add" else "STOP"
        rows.append({"step": 0, "state": "empty", "action": name, "kind": kind, "Q": float(q)})
    return pd.DataFrame(rows).sort_values("Q", ascending=False).reset_index(drop=True)


def greedy_trace(pool, policy, V, r_of, gamma: float) -> pd.DataFrame:
    mask = 0
    rows = []
    for t in range(N_MAX + 1):
        kind, idx = policy[mask]
        actions, qs = q_values(mask, pool, V, r_of, gamma)
        chosen = pool[idx] if kind == "add" else "STOP"
        q_star = float(V[mask])
        state = "-".join(pool[i] for i in range(len(pool)) if (mask >> i) & 1) or "empty"
        rows.append(
            {
                "t": t,
                "n": int(mask.bit_count()),
                "state": state,
                "chosen": chosen,
                "V": q_star,
                "n_actions": int(len(actions)),
                "best_Q": float(np.max(qs)) if len(qs) else float("nan"),
            }
        )
        if kind == "stop":
            break
        mask |= 1 << idx
    return pd.DataFrame(rows)


def main() -> None:
    args = parse_args()
    rng = np.random.default_rng(args.seed)
    lib, pool = load_wae_library(args.db, args.strict_only)
    n5 = int((lib["n"] == 5).sum())
    n6 = 0
    print(f"Loaded {args.db}")
    print(f"Pool ({len(pool)}): {' '.join(pool)}")
    print(f"DP library from empty: n=5 {n5} (hexanary off)")
    print("Terminal reward = REF-SD if pass_gate else 0; labels and n_F not in reward.")

    gaps = gap_table(lib)
    print("\nReward by family (n=5 only):")
    print(gaps.to_string(index=False))

    V, policy, r_of = solve_mdp(lib, pool, args.gamma)
    greedy = greedy_path(pool, policy)
    q0 = q_from_empty(pool, V, r_of, args.gamma)
    trace = greedy_trace(pool, policy, V, r_of, args.gamma)
    print("\nQ(s=∅) first add (top 8):")
    print(q0.head(8).to_string(index=False))
    print("\nGreedy path from empty:", " → ".join(greedy))
    print(trace.to_string(index=False))

    rolls = [
        rollout(pool, V, r_of, args.gamma, args.temperature, rng)
        for _ in range(args.n_rollouts)
    ]
    roll_df = pd.DataFrame(rolls)
    p_bb = float((roll_df["n_F"] == 3).mean())
    p_re = float(((roll_df["n_F"] == 0) & (roll_df["n_rutile"] == 0)).mean())
    p_rut = float((roll_df["n_rutile"] > 0).mean())
    p_n5 = float((roll_df["n"] == 5).mean())
    p_n6 = float((roll_df["n"] == 6).mean())
    print(
        f"Softmax rollouts (τ={args.temperature}, N={args.n_rollouts}): "
        f"P(n=5)={p_n5:.3f}  P(n=6)={p_n6:.3f}  "
        f"P(n_F=3)={p_bb:.3f}  P(RE-only)={p_re:.3f}  P(NbMoW)={p_rut:.3f}"
    )

    exp = lib[lib["exp_label"] != "untested"].copy()
    top = lib.head(10)
    print("\nTop 10 by radius_SD_A (gate first):")
    cols = [c for c in ("rank", "n", "formula", "family", "n_F", "radius_SD_A", "reward", "exp_label", "strict_pass") if c in top.columns]
    print(top[cols].to_string(index=False))

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    keep = [c for c in KEEP_COLS if c in lib.columns]
    lib[keep].to_csv(out / "all_n5_score0.csv", index=False)
    lib[lib["n"] == 5][keep].to_csv(out / "wae_n5_score0.csv", index=False)
    gaps.to_csv(out / "score0_gap_by_family.csv", index=False)
    roll_df.to_csv(out / "policy_rollouts.csv", index=False)
    lib.head(20)[keep].to_csv(out / "top20.csv", index=False)
    q0.to_csv(out / "q_from_empty.csv", index=False)
    trace.to_csv(out / "greedy_trace.csv", index=False)
    if not exp.empty:
        exp[keep].to_csv(out / "experiment_validation.csv", index=False)
    for stale in ("experiment_n5_validation.csv", "experiment_n6_holdout.csv"):
        old = out / stale
        if old.is_file():
            old.unlink()

    greedy_els = [e for e in greedy if e != "STOP"]
    summary = {
        "track": "wae_dp",
        "start": "empty",
        "db": str(args.db.resolve()),
        "pool": pool,
        "n_library": int(len(lib)),
        "n5": n5,
        "n6": n6,
        "n_min": N_MIN,
        "n_max": N_MAX,
        "reward": "REF-SD if pass_gate else 0 (n=5 only)",
        "labels_in_reward": False,
        "n_F_in_reward": False,
        "strict_only": bool(args.strict_only),
        "greedy_path": greedy,
        "greedy_n": len(greedy_els),
        "greedy_n_F": sum(e in FLUORITE for e in greedy_els),
        "greedy_family": family_of(set(greedy_els)),
        "V_empty": float(V[0]),
        "q_empty_top3": q0.head(3)[["action", "Q"]].to_dict("records"),
        "policy_P_n5": p_n5,
        "policy_P_n6": p_n6,
        "policy_P_n_F_eq_3": p_bb,
        "policy_P_RE_only": p_re,
        "policy_P_NbMoW": p_rut,
        "n_experiments": int(len(exp)),
        "top1": lib.iloc[0]["formula"] if len(lib) else None,
        "note": (
            "New track from empty set. STOP only at n=5 or 6. "
            "No n_F lock. Reward is radius_SD_A after the VEC/no-rutile/SD-floor gate."
        ),
    }
    (out / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"\nWrote {out}")
    print(
        json.dumps(
            {k: summary[k] for k in (
                "greedy_path", "greedy_family", "greedy_n", "greedy_n_F",
                "policy_P_n5", "policy_P_n6", "policy_P_n_F_eq_3",
                "policy_P_RE_only", "V_empty", "top1",
            )},
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
