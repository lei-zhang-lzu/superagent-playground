"""从不锁到逐步 must-contain：Zr → Hf → Ce → Y。

阅读顺序
--------
1. ``STAGES``：五级前缀。每一级只保留「必须含这些元素」的五元配方。
2. ``next_element_table``：在前缀之外，用「含 prefix∪{e} 的过门最优 radius_SD_A」（过门后小的更好）给候选元素排序。
3. 实验标签只作旁注，永不进硬门或排序量。

口径
----
- 无 Score₀。全库先结构族非金红石主导 /（有表时）Pitike μ_mix≤kT 硬门，再按阳离子半径 SD 从小到大。VEC 不进门。SD 下沿不定门。
- 不锁时高 SD 仍推不出实验骨架；锁 Zr–Hf–Ce 后下一个是大半径 RE（La/Sm），不是 Y。
- 默认 CN=8（萤石）。Mo、W 无 CN=8 半径，与 Nb 一样不进枚举池。Lu、Tm 有 CN=8 半径，按池定义移出。

    python scripts/he_ceramic_lock_ladder.py
    python scripts/he_ceramic_lock_ladder.py --cn 6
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
    RANK_SD_ASCENDING,
    calibrated_radius_sd_floor_A,
    evaluate_combo,
    experimental_label,
    h_per_oxygen,
    load_data,
    radius_of,
    rank_frame,
    resolve_pitike,
)

STAGES = (
    ("unlocked", ()),
    ("lock_Zr", ("Zr",)),
    ("lock_Zr_Hf", ("Zr", "Hf")),
    ("lock_Zr_Hf_Ce", ("Zr", "Hf", "Ce")),
    ("lock_Zr_Hf_Ce_Y", ("Zr", "Hf", "Ce", "Y")),
)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=DEFAULT_DATA)
    p.add_argument(
        "--out",
        type=Path,
        default=ROOT / "outputs" / "he_ceramic_screen" / "lock_ladder",
    )
    p.add_argument("--pitike", type=Path, default=DEFAULT_PITIKE)
    p.add_argument("--cn", type=int, default=8, choices=(6, 8))
    p.add_argument("--top", type=int, default=8)
    return p.parse_args()


def enumerate_n5(props, pair_scores, experimental, cn: int, pitike=None):
    pool = [e for e, rec in props.items() if radius_of(rec, cn) is not None]
    h_abs = np.array([abs(h_per_oxygen(props[e])) for e in props], dtype=float)
    h_min, h_max = float(h_abs.min()), float(h_abs.max())
    sd_floor = calibrated_radius_sd_floor_A(props, experimental, cn)
    pitike_pairs, pitike_box = resolve_pitike(experimental, pitike)
    order = {e: i for i, e in enumerate(props)}
    rows = []
    for combo in combinations(sorted(pool, key=lambda x: order[x]), N_CATIONS):
        rec = evaluate_combo(
            combo,
            props,
            pair_scores,
            h_min,
            h_max,
            cn,
            sd_floor=sd_floor,
            experimental=experimental,
            pitike_pairs=pitike_pairs,
            pitike_box=pitike_box,
        )
        if rec is None:
            continue
        rec["exp_label"] = experimental_label(combo, experimental)
        rows.append(rec)
    df = pd.DataFrame(rows)
    df["els"] = df["metals"].str.split("-")
    print(f"Pool CN={cn} ({len(pool)}): {', '.join(pool)}")
    print(f"Enumerated C({len(pool)},{N_CATIONS}) = {len(df)}")
    return df, pool


def contains_prefix(els: list[str], prefix: tuple[str, ...]) -> bool:
    s = set(els)
    return all(e in s for e in prefix)


def next_element_table(
    sub: pd.DataFrame, prefix: tuple[str, ...], pool: list[str]
) -> pd.DataFrame:
    locked = set(prefix)
    rows = []
    for e in pool:
        if e in locked:
            continue
        hit = sub[sub["els"].apply(lambda xs, el=e: el in xs)]
        if hit.empty:
            continue
        if "pass_gate" in hit.columns:
            pool_hit = hit[hit["pass_gate"]]
            if pool_hit.empty:
                continue
        else:
            pool_hit = hit
        best = pool_hit.loc[
            pool_hit[RANK_COL].idxmin() if RANK_SD_ASCENDING else pool_hit[RANK_COL].idxmax()
        ]
        n_exp = int((hit["exp_label"] != "untested").sum())
        n_sp = int((hit["exp_label"] == "single_phase").sum())
        rows.append(
            {
                "next": e,
                f"best_{RANK_COL}": float(best[RANK_COL]),
                "best_delta_r_pct": float(best["delta_r_pct"]),
                "best_formula": best["formula"],
                "n_formulas": int(len(hit)),
                "n_labeled": n_exp,
                "n_single_phase": n_sp,
            }
        )
    out = pd.DataFrame(rows)
    if out.empty:
        return out
    out = out.sort_values(
        [f"best_{RANK_COL}", "n_single_phase"],
        ascending=[RANK_SD_ASCENDING, False],
    ).reset_index(drop=True)
    out.insert(0, "rank_next", np.arange(1, len(out) + 1))
    return out


def main() -> None:
    args = parse_args()
    data = load_data(args.data)
    props, pair_scores = data["elements"], data["structure_pair_scores"]
    experimental = data.get("experimental", {})
    df, pool = enumerate_n5(props, pair_scores, experimental, args.cn, args.pitike)

    out = Path(args.out) / f"cn{args.cn}"
    out.mkdir(parents=True, exist_ok=True)

    summary_rows = []
    for name, prefix in STAGES:
        if prefix:
            sub = df[df["els"].apply(lambda xs, p=prefix: contains_prefix(xs, p))].copy()
        else:
            sub = df.copy()
        sub = rank_frame(sub)
        sub.drop(columns=["els"]).to_csv(out / f"{name}_ranked.csv", index=False)

        nxt = next_element_table(sub, prefix, pool)
        if not nxt.empty:
            nxt.to_csv(out / f"{name}_next.csv", index=False)

        top = sub.iloc[0]
        extras = [e for e in top["els"] if e not in prefix]
        next1 = nxt.iloc[0]["next"] if len(nxt) else ""
        summary_rows.append(
            {
                "stage": name,
                "must_contain": "-".join(prefix) if prefix else "(none)",
                "n_formulas": int(len(sub)),
                "top1": top["formula"],
                "top1_radius_SD_A": float(top[RANK_COL]),
                "top1_delta_r_pct": float(top["delta_r_pct"]),
                "top1_exp": top["exp_label"],
                "top1_extras": "-".join(extras),
                "next_by_radius_SD": next1,
                "next_is_Y": int(next1 == "Y"),
            }
        )
        print(f"\n=== {name}  must={prefix or 'none'}  n={len(sub)} ===")
        print(f"  top1 {RANK_COL}: {top['formula']}  ({top[RANK_COL]:.4f} Å, δr={top['delta_r_pct']:.2f}%)")
        if len(nxt):
            show_cols = [c for c in ["rank_next", "next", f"best_{RANK_COL}", "best_formula", "n_single_phase"] if c in nxt.columns]
            head = nxt.head(args.top)[show_cols]
            print(head.to_string(index=False))

    summary = pd.DataFrame(summary_rows)
    summary.to_csv(out / "ladder_summary.csv", index=False)
    (out / "ladder_summary.json").write_text(
        json.dumps(summary.to_dict(orient="records"), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print("\nLadder:")
    print(summary.to_string(index=False))
    print(f"\nWrote {out}")


if __name__ == "__main__":
    main()
