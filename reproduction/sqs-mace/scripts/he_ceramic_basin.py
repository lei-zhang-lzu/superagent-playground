"""实验盆地内的成分排序（硬门 + radius_SD_A；无 Score₀）。

阅读顺序
--------
1. 模块常数：盆地 = 必须 {Zr,Hf,Ce} + 从 10 个 RE 再取 2 个，**只枚举五元** C(10,2)=45。
2. ``enumerate_basin``：调用 ``evaluate_combo``（CN 默认 8，萤石阳离子配位）。
3. ``build_sqs_queue``：过门后 SD 最低、未测头部、AIMD 锚，以及 JSON 里 **五元**
   ``experimental.single_phase``。不再把六元播进队列。
4. 输出给 ``he_ceramic_fluorite_sqs.py`` 的 ``sqs_queue.csv``。

科学设定
--------
盆地由 22 条 XRD **定义搜索空间**，不是硬门的一层。硬门 = 结构族混合不过金红石主导、
且（若已跑 ``he_ceramic_pitike.py``）μ_mix ≤ k_B T。半径 SD 不定下沿；过门后小的在前。

    python scripts/he_ceramic_basin.py
    python scripts/he_ceramic_basin.py --include-contrast
"""

from __future__ import annotations

import argparse
import json
import math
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
    DESCRIPTOR_COLS,
    N_CATIONS,
    RANK_COL,
    RANK_SD_ASCENDING,
    calibrated_radius_sd_floor_A,
    evaluate_combo,
    experimental_label,
    h_per_oxygen,
    layout_rank_columns,
    load_data,
    rank_frame,
    resolve_pitike,
    select_dft_batch,
    spearman_vs,
)

FLUORITE = ("Zr", "Hf", "Ce")
RE_SET = ("Y", "La", "Sm", "Gd", "Dy", "Ho", "Er", "Tm", "Yb", "Lu")
RUTILE = ("Nb", "Mo", "W")  # 盆地搜索空间切 ZrHfCe+RE，不是全库禁元素；对照配方见 CONTRAST
AIMD_ANCHORS = (
    ("Zr", "Hf", "Ce", "Y", "Sm"),
    ("Zr", "Hf", "Ce", "Y", "Yb"),
)
CONTRAST = (
    ("Y", "Ho", "Er", "Tm", "Yb"),
    ("Zr", "Hf", "Tm", "Yb", "Lu"),
)
N_MIN, N_MAX = N_CATIONS, N_CATIONS
DEFAULT_OUT = ROOT / "outputs" / "he_ceramic_screen" / "exp_basin_score0"
DEFAULT_AIMD = ROOT / "data" / "he_ceramic" / "aimd_msd.json"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=DEFAULT_DATA)
    p.add_argument("--aimd", type=Path, default=DEFAULT_AIMD)
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument("--pitike", type=Path, default=DEFAULT_PITIKE)
    p.add_argument("--cn", type=int, default=8, choices=(6, 8))
    p.add_argument("--include-contrast", action="store_true")
    p.add_argument("--sqs-top-untested", type=int, default=5)
    p.add_argument(
        "--sqs-n-single-phase",
        type=int,
        default=2,
        help="Unused when --seed-all-singles (default). Kept for --no-seed-all-singles.",
    )
    p.add_argument(
        "--seed-all-singles",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Queue every pentanary experimental.single_phase. Hexanaries are ignored.",
    )
    return p.parse_args()


def metals_key(metals: tuple[str, ...] | list[str]) -> str:
    return "-".join(metals)


def load_aimd(path: Path) -> dict[str, float]:
    if not path.is_file():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    out = {}
    for name, rec in raw.get("records", {}).items():
        out[name] = float(rec["dft_msd_cations_a2"])
    return out


def aimd_of(metals: tuple[str, ...], table: dict[str, float]) -> float:
    compact = "".join(metals)
    return table.get(compact, float("nan"))


def enumerate_basin(args, props, pair_scores, experimental) -> pd.DataFrame:
    """C(10, n-3) 个 RE 组合接到 ZrHfCe 上。n_F 写死为 3，不是搜出来的。"""
    extras = [e for e in RE_SET if e in props]
    missing = [e for e in FLUORITE if e not in props]
    if missing:
        raise SystemExit(f"Basin host missing from properties: {missing}")
    h_abs = np.array([abs(h_per_oxygen(props[e])) for e in props], dtype=float)
    h_min, h_max = float(h_abs.min()), float(h_abs.max())
    sd_floor = calibrated_radius_sd_floor_A(props, experimental, args.cn)
    pitike_pairs, pitike_box = resolve_pitike(experimental, args.pitike)
    if pitike_pairs and pitike_box is not None:
        sig = pitike_box[1]
        sig_txt = "no sigma cut" if not math.isfinite(sig) else f"sigma<={sig:.1f} meV/cat"
        print(
            f"Pitike mix gate: mu_mix<={pitike_box[0]:.1f} meV/cat ({sig_txt}; "
            f"{len(pitike_pairs)} pairs; XRD singles not used)"
        )
    elif not pitike_pairs:
        print("Pitike table missing; gate has no mix term.")
    else:
        print("Pitike pair table present but mix cut not set; not used in gate.")
    print(
        f"radius_SD_A ranks passers; no SD floor in pass_gate "
        f"(single_phase min {sd_floor:.6f} A is diagnostic only)"
    )
    rows = []
    for n in range(N_MIN, N_MAX + 1):
        n_extra = n - len(FLUORITE)
        if n_extra < 0:
            continue
        for extra in combinations(extras, n_extra):
            combo = FLUORITE + extra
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
            rec["n_F"] = 3
            rec["n_rutile"] = 0
            rec["family"] = "ZrHfCe+RE"
            rec["has_Y"] = int("Y" in combo)
            rec["in_experimental_RE"] = int(set(extra) <= (set(RE_SET) - {"La"}))  # La 不在 22 条名单里
            rec["exp_label"] = experimental_label(combo, experimental)
            rec["metals_tuple"] = combo
            rows.append(rec)
    if not rows:
        raise SystemExit("Basin is empty — check CN radii for Zr/Hf/Ce/RE.")
    return pd.DataFrame(rows)


def build_sqs_queue(
    df: pd.DataFrame,
    args: argparse.Namespace,
    experimental: dict | None = None,
) -> pd.DataFrame:
    """短队列：给 SQS+MACE 用，不是再枚举 165 条。角色字段解释这条为什么进队。"""
    picked: list[tuple[str, ...]] = []
    roles: dict[str, str] = {}
    experimental = experimental or {}

    def add(metals: tuple[str, ...], role: str) -> None:
        key = metals_key(metals)
        if key in roles:
            return
        picked.append(metals)
        roles[key] = role

    add(tuple(str(df.iloc[0]["metals"]).split("-")), "top_radius_SD")
    untested = df[(df["exp_label"] == "untested") & (df["n"] >= 5)]
    if "pass_gate" in untested.columns:
        untested = untested[untested["pass_gate"]]
    untested = untested.sort_values(RANK_COL, ascending=RANK_SD_ASCENDING)
    for _, row in untested.head(args.sqs_top_untested).iterrows():
        add(tuple(row["metals"].split("-")), "top_sd_untested")
    for metals in AIMD_ANCHORS:
        add(metals, "aimd_anchor")
    if args.seed_all_singles:
        for combo in experimental.get("single_phase", []):
            metals = tuple(str(x) for x in combo)
            if len(metals) != N_CATIONS:
                continue
            add(metals, "single_phase_seed")
    else:
        hits = df[df["exp_label"] == "single_phase"].sort_values(
            RANK_COL, ascending=RANK_SD_ASCENDING
        )
        for _, row in hits.head(args.sqs_n_single_phase).iterrows():
            add(tuple(row["metals"].split("-")), "single_phase_control")
    if args.include_contrast:
        add(CONTRAST[0], "contrast_RE_only")
        add(CONTRAST[1], "contrast_no_Ce")

    lookup = {row["metals"]: row for _, row in df.iterrows()}
    rows = []
    for i, metals in enumerate(picked, start=1):
        key = metals_key(metals)
        src = lookup.get(key)
        rec = {
            "queue_rank": i,
            "role": roles[key],
            "n": len(metals),
            "formula": "(" + "".join(metals) + ")O2-d",
            "metals": key,
            "in_basin": int(src is not None),
        }
        if src is not None:
            rec["exp_label"] = src["exp_label"]
            rec["aimd_msd_cations_a2"] = src["aimd_msd_cations_a2"]
            rec["rank"] = src["rank"]
            for col in DESCRIPTOR_COLS:
                if col in src.index:
                    rec[col] = src[col]
        else:
            rec.update(
                {
                    "radius_SD_A": float("nan"),
                    "delta_r_pct": float("nan"),
                    "Tm_oxide_C": float("nan"),
                    "exp_label": (
                        "single_phase"
                        if roles[key] == "single_phase_seed"
                        else "out_of_basin"
                    ),
                    "has_Y": int("Y" in metals),
                    "aimd_msd_cations_a2": float("nan"),
                    "rank": pd.NA,
                }
            )
        rows.append(rec)
    return pd.DataFrame(rows)


def main() -> None:
    args = parse_args()
    data = load_data(args.data)
    props = data["elements"]
    pair_scores = data["structure_pair_scores"]
    experimental = data.get("experimental", {})
    aimd = load_aimd(args.aimd)

    df = enumerate_basin(args, props, pair_scores, experimental)
    df["aimd_msd_cations_a2"] = [
        aimd_of(tuple(m.split("-")) if isinstance(m, str) else m, aimd)
        for m in df["metals"]
    ]
    df = rank_frame(df)
    df["is_top_rank"] = (df["rank"] == 1).astype(int)
    df = df.drop(columns=["metals_tuple"], errors="ignore")

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    lead = (
        "rank",
        "formula",
        "metals",
        "exp_label",
        "family",
        "in_experimental_RE",
        "is_top_rank",
        "pass_gate",
        "aimd_msd_cations_a2",
    )
    df = layout_rank_columns(df, lead)
    joint_path = out / f"ranked_joint_cn{args.cn}.csv"
    df.to_csv(joint_path, index=False)
    for n in range(N_MIN, N_MAX + 1):
        sub = df[df["n"] == n].copy()
        sub.to_csv(out / f"ranked_n{n}_cn{args.cn}.csv", index=False)
    n56 = df[df["n"].isin((5, 6))].copy()
    n56_path = out / f"ranked_n5n6_cn{args.cn}.csv"
    n56.to_csv(n56_path, index=False)
    corr = spearman_vs(n56, RANK_COL)
    if not corr.empty:
        corr_path = out / f"corr_{RANK_COL}_vs_descriptors_cn{args.cn}.csv"
        corr.to_csv(corr_path, index=False)

    batch = select_dft_batch(df)
    batch_path = out / f"dft_batch1_joint_cn{args.cn}.csv"
    batch.to_csv(batch_path, index=False)

    queue = layout_rank_columns(
        build_sqs_queue(df, args, experimental),
        ("queue_rank", "role", "formula", "metals", "exp_label", "in_basin"),
    )
    queue_path = out / "sqs_queue.csv"
    queue.to_csv(queue_path, index=False)

    n_exp = int((df["exp_label"] != "untested").sum())
    n_pos = int((df["exp_label"] == "single_phase").sum())
    summary = {
        "basin": "ZrHfCe+RE",
        "n": list(range(N_MIN, N_MAX + 1)),
        "cn": args.cn,
        "n_formulas": int(len(df)),
        "counts_by_n": {str(n): int((df["n"] == n).sum()) for n in range(N_MIN, N_MAX + 1)},
        "n_experimental": n_exp,
        "n_single_phase": n_pos,
        "rank_col": RANK_COL,
        "n_pass_gate": int(df["pass_gate"].sum()) if "pass_gate" in df.columns else None,
        "n_pass_pitike": int(df["pass_pitike"].sum()) if "pass_pitike" in df.columns else None,
        "n_pass_radius_sd": int(df["pass_radius_sd"].sum()) if "pass_radius_sd" in df.columns else None,
        "pitike_mu_hi_meV": (
            float(df["pitike_mu_hi_meV"].dropna().iloc[0])
            if "pitike_mu_hi_meV" in df.columns and df["pitike_mu_hi_meV"].notna().any()
            else None
        ),
        "pitike_sigma_hi_meV": (
            float(df["pitike_sigma_hi_meV"].dropna().iloc[0])
            if "pitike_sigma_hi_meV" in df.columns and df["pitike_sigma_hi_meV"].notna().any()
            else None
        ),
        "radius_sd_floor_A": (
            float(df["radius_sd_floor_A"].iloc[0])
            if "radius_sd_floor_A" in df.columns and len(df)
            else None
        ),
        "top_formula": df.iloc[0]["formula"],
        "top_radius_SD_A": float(df.iloc[0][RANK_COL]),
        "note": (
            "Basin is defined by experiments (Zr+Hf+Ce, RE extras). "
            "No Score0. Search space is XRD ZrHfCe+RE; not a gate layer. "
            "Gate is no rutile, SD floor, and Pitike mu-sigma "
            "when pair_dH.json exists. VEC is diagnostic only. "
            "Rank is radius_SD_A ascending after the gate (cubic fluorite window). "
            "sqs_queue.csv is the default input for he_ceramic_order_unmix.py "
            "(and the older fluorite_sqs / compete_sqs diagnostics)."
        ),
        "sqs_queue": queue["metals"].tolist(),
    }
    summary_path = out / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print(
        f"Basin ZrHfCe+RE, n={N_MIN}..{N_MAX}, CN={args.cn}: "
        f"{len(df)} formulas "
        f"({', '.join(f'n={n}:{int((df.n==n).sum())}' for n in range(N_MIN, N_MAX+1))})"
    )
    print(f"Experimental labels in basin: {n_exp} ({n_pos} single_phase)")
    cols = [
        c
        for c in (
            "rank",
            "n",
            "formula",
            "delta_r_pct",
            "radius_SD_A",
            "pitike_mu_meV",
            "pitike_sigma_meV",
            "pass_gate",
            "pass_pitike",
            "exp_label",
        )
        if c in df.columns
    ]
    if "pass_gate" in df.columns:
        n_pass = int(df["pass_gate"].sum())
        print(f"Passed gate: {n_pass} / {len(df)}")
        if "pass_radius_sd" in df.columns:
            print(f"Fail SD floor: {int((~df['pass_radius_sd']).sum())}")
        if "pass_pitike" in df.columns:
            print(f"Fail Pitike mu-sigma: {int((~df['pass_pitike']).sum())}")
        dropped = df[~df["pass_gate"]].sort_values(RANK_COL, ascending=RANK_SD_ASCENDING)
        if not dropped.empty:
            print("Out of gate:")
            print(dropped[cols].to_string(index=False))
        single = df[df["exp_label"] == "single_phase"]
        if not single.empty:
            print("Labeled single_phase:")
            print(single[cols].to_string(index=False))
    print(f"Top 10 by {RANK_COL}:")
    print(df[cols].head(10).to_string(index=False))
    print(f"\nSQS/MACE queue ({len(queue)}):")
    qcols = [c for c in ["queue_rank", "role", "n", "formula", "radius_SD_A", "exp_label"] if c in queue.columns]
    print(queue[qcols].to_string(index=False))
    print(f"Wrote {joint_path}")
    print(f"Wrote {queue_path}")
    print(f"Wrote {summary_path}")
    print(f"Wrote {batch_path} ({len(batch)} descriptor DFT-batch rows)")


if __name__ == "__main__":
    main()
