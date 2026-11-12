"""成分 MDP：默认奖励**不含** n_F / 序列塑形。

阅读顺序
--------
1. ``recipe_reward``：默认 Tm、氧化物、δᵣ、熵、金红石惩罚；**不写 n_F**。
2. ``LOCK_WEIGHTS`` + ``calibrate_w_f``：仅消融/对照用，用来证明点名萤石才能锁骨架。
3. ``solve_mdp``：子集 DAG 反向归纳，γ=1，**仅 n=5 可 STOP**。
4. ``greedy_path`` / ``rollout``：确定性贪心 vs softmax 采样。

警告
----
无 n_F 时 greedy 通常走进纯稀土或偏 Zr/Hf，**不会**稳定锁 Zr–Hf–Ce（见 ``he_ceramic_backbone_proof.py``）。
默认 **CN=6**，与盆地 CN=8 的 radius_SD_A 不要跨表比绝对值。

    python scripts/he_ceramic_backbone_rl.py
"""

from __future__ import annotations

import argparse
import json
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from he_ceramic_screen import (  # noqa: E402
    DEFAULT_DATA,
    DEFAULT_PITIKE,
    N_CATIONS,
    RANK_COL,
    calibrated_radius_sd_floor_A,
    evaluate_combo,
    experimental_label,
    h_per_oxygen,
    load_data,
    radius_of,
    resolve_pitike,
)

FLUORITE = ("Zr", "Hf", "Ce")
RUTILE = ("Nb", "Mo", "W")
RE_SET = ("Y", "La", "Sm", "Gd", "Dy", "Ho", "Er", "Tm", "Yb", "Lu")

# 默认日常奖励：不含 n_F、不含「先加 Zr/Hf/Ce」序列分。
DEFAULT_WEIGHTS = {
    "w_T": 0.25,
    "w_O": 0.20,
    "w_delta": 0.15,
    "w_S": 0.20,
    "w_R": 0.50,
}
# 对照：点名萤石才能锁骨架（proof 的 full 模式）。
LOCK_WEIGHTS = {
    "w_F": 1.0,
    "w_T": 0.25,
    "w_O": 0.20,
    "w_delta": 0.15,
    "w_S": 0.20,
    "w_R": 0.50,
    "w_seq": 0.80,
}
GAMMA = 1.0
N_MIN, N_MAX = N_CATIONS, N_CATIONS


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=DEFAULT_DATA)
    p.add_argument(
        "--out",
        type=Path,
        default=ROOT / "outputs" / "he_ceramic_screen" / "backbone_rl",
    )
    p.add_argument("--pitike", type=Path, default=DEFAULT_PITIKE)
    p.add_argument("--cn", type=int, default=6, choices=(6, 8))
    p.add_argument("--gamma", type=float, default=GAMMA)
    p.add_argument("--temperature", type=float, default=0.08)
    p.add_argument("--n-rollouts", type=int, default=5000)
    p.add_argument("--seed", type=int, default=0)
    return p.parse_args()


def usable_elements(props: dict, cn: int) -> list[str]:
    out = []
    skipped = []
    for name, rec in props.items():
        if radius_of(rec, cn) is None:
            skipped.append(name)
        else:
            out.append(name)
    if skipped:
        print(f"Dropped {skipped} (no Shannon radius for CN={cn}).")
    return out


def family_of(metals: set[str]) -> str:
    n_f = len(metals & set(FLUORITE))
    n_rut = len(metals & set(RUTILE))
    if n_rut:
        return "contains_NbMoW"
    if n_f == 0:
        return "RE_only"
    if n_f == 3:
        return "ZrHfCe+RE" if "Y" in metals or metals <= set(FLUORITE) | set(RE_SET) else "ZrHfCe+other"
    return f"partial_fluorite_{n_f}"


def recipe_reward(row: pd.Series, w: dict) -> float:
    """终点奖励。w_F / w_seq 默认不出现；消融可再打开。熵项用 ΔS/R / 1.5。"""
    n_f = float(row["n_F"])
    n_rut = float(row["n_rutile"])
    s_ent = float(np.clip(float(row["delta_S_config_over_R"]) / 1.5, 0.0, 1.0))
    return (
        w.get("w_F", 0.0) * (n_f / 3.0)
        + w.get("w_T", 0.0) * float(row["S_Tm"])
        + w.get("w_O", 0.0) * float(row["S_oxide"])
        + w.get("w_delta", 0.0) * float(row["S_delta_r"])
        + w.get("w_S", 0.0) * s_ent
        + w.get("w_struct", 0.0) * float(row["S_structure"])
        + w.get("w_sd", 0.0) * float(row["radius_SD_A"])
        - w.get("w_R", 0.0) * n_rut
    )


def enumerate_library(args, props, pair_scores, experimental) -> pd.DataFrame:
    pool = usable_elements(props, args.cn)
    h_abs = np.array([abs(h_per_oxygen(props[e])) for e in props], dtype=float)
    h_min, h_max = float(h_abs.min()), float(h_abs.max())
    sd_floor = calibrated_radius_sd_floor_A(props, experimental, args.cn)
    pitike_pairs, pitike_box = resolve_pitike(experimental, args.pitike)
    order = {e: i for i, e in enumerate(props)}
    rows = []
    for n in range(N_MIN, N_MAX + 1):
        for combo in combinations(sorted(pool, key=lambda x: order[x]), n):
            rec = evaluate_combo(
                combo,
                props,
                pair_scores,
                h_min,
                h_max,
                args.cn,
                sd_floor=sd_floor,
                experimental=experimental,
                pitike_pairs=pitike_pairs,
                pitike_box=pitike_box,
            )
            if rec is None:
                continue
            metals = set(combo)
            rec["n_F"] = len(metals & set(FLUORITE))
            rec["n_rutile"] = len(metals & set(RUTILE))
            rec["family"] = family_of(metals)
            rec["has_Y"] = int("Y" in metals)
            rec["exp_label"] = experimental_label(combo, experimental)
            rec["mask"] = sum(1 << pool.index(e) for e in combo)
            rows.append(rec)
    df = pd.DataFrame(rows)
    print(f"Enumerated n={N_CATIONS} only: {len(df)} recipes "
          f"(expected C(16,5)=4368 if CN covers all 16).")
    return df, pool


def calibrate_w_f(df: pd.DataFrame, w: dict) -> dict:
    """Raise w_F until every ZrHfCe+RE (no rutile) beats every RE-only recipe."""
    w = dict(w)
    backbone = df[(df["n_F"] == 3) & (df["n_rutile"] == 0)]
    re_only = df[(df["n_F"] == 0) & (df["n_rutile"] == 0)]
    if backbone.empty or re_only.empty:
        raise SystemExit("Need both backbone and RE-only recipes to calibrate w_F.")

    def gap(weights):
        rb = backbone.apply(lambda r: recipe_reward(r, weights), axis=1)
        rr = re_only.apply(lambda r: recipe_reward(r, weights), axis=1)
        return float(rb.min() - rr.max()), float(rb.min()), float(rr.max())

    g, bmin, rmax = gap(w)
    while g <= 0:
        w["w_F"] += 0.25
        g, bmin, rmax = gap(w)
        if w["w_F"] > 20:
            raise SystemExit("w_F calibration failed; check descriptors.")
    print(
        f"Calibrated w_F={w['w_F']:.2f}: min r(backbone)={bmin:.3f} "
        f"> max r(RE-only)={rmax:.3f} (gap={g:.3f})"
    )
    return w


def attach_reward(df: pd.DataFrame, w: dict) -> pd.DataFrame:
    out = df.copy()
    out["reward"] = out.apply(lambda r: recipe_reward(r, w), axis=1)
    out["rank_reward"] = out["reward"].rank(ascending=False, method="min").astype(int)
    out["rank_sd"] = out[RANK_COL].rank(ascending=False, method="min").astype(int)
    return out.sort_values("reward", ascending=False).reset_index(drop=True)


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
                "reward_min": float(sub["reward"].min()),
                "reward_mean": float(sub["reward"].mean()),
                "reward_max": float(sub["reward"].max()),
                "sd_max": float(sub[RANK_COL].max()),
                "n_exp": int((sub["exp_label"] != "untested").sum()),
            }
        )
    return pd.DataFrame(rows)


def solve_mdp(df: pd.DataFrame, pool: list[str], w: dict, gamma: float):
    """精确反向归纳。状态=元素子集 bitmask，|s|≤6。不能删元素 → 非空起点=硬约束。"""
    n_el = len(pool)
    flu_bits = [i for i, e in enumerate(pool) if e in FLUORITE]
    r_of = {int(m): float(r) for m, r in zip(df["mask"], df["reward"])}

    # All masks with popcount 0..N_MAX
    masks_by_k = [[] for _ in range(N_MAX + 1)]
    for k in range(N_MAX + 1):
        for comb in combinations(range(n_el), k):
            m = 0
            for i in comb:
                m |= 1 << i
            masks_by_k[k].append(m)

    V = {}
    policy = {}  # mask -> ("stop", None) or ("add", elem_idx)

    def r_add(elem_idx: int, k: int) -> float:
        # Earlier fluorite additions get a larger bonus (γ=1 still prefers n=5/6).
        if elem_idx not in flu_bits:
            return 0.0
        return float(w.get("w_seq", 0.0)) * (N_MAX - k) / float(N_MAX)

    for k in range(N_MAX, -1, -1):
        for m in masks_by_k[k]:
            qs = []
            if k < N_MAX:
                for i in range(n_el):
                    if (m >> i) & 1:
                        continue
                    m2 = m | (1 << i)
                    qs.append((r_add(i, k) + gamma * V[m2], "add", i))
            if N_MIN <= k <= N_MAX:
                qs.append((r_of[m], "stop", None))
            if not qs:
                V[m] = 0.0
                policy[m] = ("stop", None)
                continue
            best = max(qs, key=lambda t: t[0])
            V[m] = float(best[0])
            policy[m] = (best[1], best[2])
            # store all Qs on the empty-state later via helper
    return V, policy, r_add, flu_bits


def q_values(mask: int, pool: list[str], V: dict, r_of: dict, r_add, gamma: float):
    n_el = len(pool)
    k = int(mask.bit_count())
    actions = []
    qs = []
    if k < N_MAX:
        for i in range(n_el):
            if (mask >> i) & 1:
                continue
            actions.append(("add", i))
            qs.append(r_add(i, k) + gamma * V[mask | (1 << i)])
    if N_MIN <= k <= N_MAX:
        actions.append(("stop", None))
        qs.append(r_of[mask])
    return actions, np.asarray(qs, dtype=float)


def softmax(qs: np.ndarray, temperature: float) -> np.ndarray:
    z = (qs - qs.max()) / max(temperature, 1e-6)
    e = np.exp(z)
    return e / e.sum()


def rollout(
    pool, V, r_of, r_add, gamma, temperature, rng
) -> dict:
    mask = 0
    first3 = []
    added = []
    for _ in range(N_MAX + 1):
        actions, qs = q_values(mask, pool, V, r_of, r_add, gamma)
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
        if len(first3) < 3:
            first3.append(pool[idx])
        if mask.bit_count() == N_MAX:
            break
    metals = [pool[i] for i in range(len(pool)) if (mask >> i) & 1]
    s = set(metals)
    return {
        "n": len(metals),
        "n_F": len(s & set(FLUORITE)),
        "n_rutile": len(s & set(RUTILE)),
        "family": family_of(s),
        "formula": "(" + "".join(metals) + ")O2-d",
        "metals": "-".join(metals),
        "first3": "-".join(first3),
        "n_F_first3": sum(e in FLUORITE for e in first3),
        "order": "-".join(added),
        "reward": r_of.get(mask, float("nan")),
    }


def greedy_path(pool, policy) -> list[str]:
    """从空集沿 policy 走到 STOP。返回元素顺序 + 'STOP'。"""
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


def validate_experiments(df: pd.DataFrame) -> dict:
    exp = df[df["exp_label"] != "untested"]
    return {
        "n_experimental": int(len(exp)),
        "all_n_F_eq_3": bool((exp["n_F"] == 3).all()) if len(exp) else False,
        "all_no_rutile": bool((exp["n_rutile"] == 0).all()) if len(exp) else False,
        "reward_used_labels": False,
        "best_experiment_rank": int(exp["rank_reward"].min()) if len(exp) else None,
        "worst_experiment_rank": int(exp["rank_reward"].max()) if len(exp) else None,
        "n_in_reward_top10pct": int(
            (exp["rank_reward"] <= max(1, int(0.10 * len(df)))).sum()
        ),
        "formulas": exp[["n", "formula", "exp_label", "reward", "rank_reward", "rank_sd"]]
        .sort_values("rank_reward")
        .to_dict(orient="records"),
    }


def necessary_checklist(
    df: pd.DataFrame,
    gaps: pd.DataFrame,
    val: dict,
    roll: pd.DataFrame,
    greedy: list[str],
) -> dict:
    bb = gaps.loc[gaps["group"] == "n_F=3 backbone"].iloc[0]
    re = gaps.loc[gaps["group"] == "n_F=0 RE_only"].iloc[0]
    n_f_counts = roll["n_F"].value_counts(normalize=True).to_dict()
    p_bb = float((roll["n_F"] == 3).mean())
    p_re = float(((roll["n_F"] == 0) & (roll["n_rutile"] == 0)).mean())
    p_rut = float((roll["n_rutile"] > 0).mean())
    p_early = float((roll["n_F_first3"] == 3).mean())
    greedy_els = [e for e in greedy if e != "STOP"]
    greedy_first3 = greedy_els[:3]
    greedy_nf = sum(e in FLUORITE for e in greedy_els)
    greedy_early = set(greedy_first3) == set(FLUORITE)
    checks = {
        "reward_is_not_Score0": True,
        "backbone_beats_RE_only": bool(bb["reward_min"] > re["reward_max"]),
        "n_covers_5_6": set(df["n"].unique()) >= {5, 6},
        "full_library_scored": int(len(df)),
        "labels_not_in_reward": val["reward_used_labels"] is False,
        "experiments_all_on_backbone": val["all_n_F_eq_3"] and val["all_no_rutile"],
        "greedy_path": greedy,
        "greedy_first3_are_ZrHfCe": bool(greedy_early),
        "greedy_n_F_eq_3": greedy_nf == 3,
        "policy_P_n_F_eq_3": p_bb,
        "policy_P_RE_only": p_re,
        "policy_P_NbMoW": p_rut,
        "policy_P_first3_are_ZrHfCe": p_early,
        "policy_locks_backbone": bool(
            greedy_early
            and greedy_nf == 3
            and p_bb >= 0.80
            and p_re <= 0.05
            and p_rut <= 0.05
        ),
        "n_F_distribution": {str(k): float(v) for k, v in n_f_counts.items()},
    }
    return checks


def main() -> None:
    args = parse_args()
    rng = np.random.default_rng(args.seed)
    data = load_data(args.data)
    props, pair_scores = data["elements"], data["structure_pair_scores"]
    experimental = data.get("experimental", {})

    df, pool = enumerate_library(args, props, pair_scores, experimental)
    w = dict(DEFAULT_WEIGHTS)
    df = attach_reward(df, w)
    gaps = gap_table(df)

    r_of = {int(m): float(r) for m, r in zip(df["mask"], df["reward"])}
    V, policy, r_add, _ = solve_mdp(df, pool, w, args.gamma)
    greedy = greedy_path(pool, policy)

    rolls = [
        rollout(pool, V, r_of, r_add, args.gamma, args.temperature, rng)
        for _ in range(args.n_rollouts)
    ]
    roll_df = pd.DataFrame(rolls)
    val = validate_experiments(df)
    checks = necessary_checklist(df, gaps, val, roll_df, greedy)

    actions0, qs0 = q_values(0, pool, V, r_of, r_add, args.gamma)
    q_empty = []
    for (kind, idx), q in zip(actions0, qs0):
        q_empty.append(
            {"action": f"add {pool[idx]}" if kind == "add" else "stop", "Q": float(q)}
        )
    q_empty.sort(key=lambda d: d["Q"], reverse=True)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    df.drop(columns=["mask"]).to_csv(out / "all_n5_reward.csv", index=False)
    gaps.to_csv(out / "reward_gap_by_family.csv", index=False)
    roll_df.to_csv(out / "policy_rollouts.csv", index=False)
    pd.DataFrame(val["formulas"]).to_csv(out / "experiment_validation.csv", index=False)
    summary = {
        "weights": w,
        "gamma": args.gamma,
        "temperature": args.temperature,
        "n_rollouts": args.n_rollouts,
        "n_elements": pool,
        "greedy_path": greedy,
        "Q_empty": q_empty[:8],
        "V_empty": float(V[0]),
        "necessary_conditions": checks,
        "experiment_validation": {
            k: v for k, v in val.items() if k != "formulas"
        },
        "top10_by_reward": df.head(10)[
            ["n", "formula", "family", "n_F", "reward", RANK_COL, "exp_label"]
        ].to_dict(orient="records"),
        "top10_by_radius_SD": df.sort_values(RANK_COL, ascending=False)
        .head(10)[["n", "formula", "family", "n_F", "reward", RANK_COL]]
        .to_dict(orient="records"),
    }
    (out / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    print("\nReward gap by family:")
    print(gaps.to_string(index=False))
    print("\nGreedy path from empty:", " → ".join(greedy))
    print(
        f"Softmax rollouts (τ={args.temperature}, N={args.n_rollouts}): "
        f"P(n_F=3)={checks['policy_P_n_F_eq_3']:.3f}  "
        f"P(RE-only)={checks['policy_P_RE_only']:.3f}  "
        f"P(NbMoW)={checks['policy_P_NbMoW']:.3f}  "
        f"P(first3=ZrHfCe)={checks['policy_P_first3_are_ZrHfCe']:.3f}"
    )
    print("\nNecessary-condition checklist:")
    for k, v in checks.items():
        if k == "n_F_distribution":
            continue
        print(f"  {k}: {v}")
    print(f"\nWrote {out}")


if __name__ == "__main__":
    main()
