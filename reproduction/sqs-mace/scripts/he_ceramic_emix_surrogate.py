"""用少量 MACE E_mix 拟合 Ê_mix，再以 −Ê_mix 当奖励做不锁 n_F 的 DP。

阅读顺序
--------
1. ``MIXED_QUEUE``：混合族短队列；实验单相 holdout，不进拟合。
2. 岭回归特征含描述符；n_F 与 VEC 共线，−Ê_mix greedy 会乱走（La/W 等）。
3. 门控：Yb 端元偏置过大 **或** holdout MAE 差 → 不开可微政策。
4. 结论：Ê_mix 不能当发现引擎；日常仍用盆地硬门 + radius_SD_A。

    python scripts/he_ceramic_emix_surrogate.py --skip-mace
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from he_ceramic_backbone_rl import (  # noqa: E402
    enumerate_library,
    greedy_path,
    rollout,
    solve_mdp,
)
from he_ceramic_screen import (  # noqa: E402
    DEFAULT_DATA,
    attach_descriptors,
    layout_rank_columns,
    load_data,
    spearman_vs,
)

FLUORITE = ("Zr", "Hf", "Ce")
RUTILE = ("Nb", "Mo", "W")
DEFAULT_INDEX = ROOT / "data" / "he_ceramic" / "mp_endmembers" / "index.json"
DEFAULT_OUT = ROOT / "outputs" / "he_ceramic_screen" / "emix_surrogate"
DEFAULT_LIB = ROOT / "outputs" / "he_ceramic_screen" / "backbone_rl" / "all_n5_reward.csv"
_LEGACY_LIB = ROOT / "outputs" / "he_ceramic_screen" / "backbone_rl" / "all_n5n6_reward.csv"


def load_n56_library(path: Path) -> pd.DataFrame:
    """Load the equimolar library; drop any leftover n=4 rows."""
    src = path if path.is_file() else (_LEGACY_LIB if _LEGACY_LIB.is_file() else None)
    if src is None:
        raise FileNotFoundError(path)
    df = pd.read_csv(src)
    if "n" in df.columns:
        df = df[df["n"] == 5].reset_index(drop=True)
    return df

# train：拟合用；holdout：算了 MACE 但不拟合（实验单相）。
MIXED_QUEUE = [
    ("Zr-Hf-Ce-Yb-Lu", "greedy_lock", "train"),
    ("Zr-Hf-Ce-Tm-Lu", "basin_no_Yb", "train"),
    ("Y-Ho-Er-Tm-Yb", "RE_only", "train"),
    ("Y-Dy-Ho-Er-Tm", "RE_only", "train"),
    ("Y-Ho-Er-Tm-Lu", "RE_only_no_Yb", "train"),
    ("Zr-Hf-Tm-Yb-Lu", "no_Ce", "train"),
    ("Zr-Hf-Y-Tm-Lu", "no_Ce", "train"),
    ("Zr-Hf-Ce-Y-Nb", "contains_Nb", "train"),
    ("Zr-Hf-Ce-Lu-Nb", "contains_Nb", "train"),
    ("Zr-Hf-Ce-Y-Sm", "aimd_single_phase", "holdout"),
    ("Zr-Hf-Ce-Y-Yb", "aimd_single_phase", "holdout"),
]

FEAT_COLS = [
    "n",
    "n_F",
    "n_rutile",
    "has_Y",
    "has_Yb",
    "delta_r_pct",
    "delta_M_pct",
    "delta_O",
    "sigma_chi",
    "S_Tm",
    "S_oxide",
    "radius_SD_A",
    "VEC",
]


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=DEFAULT_DATA)
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument("--endmember-index", type=Path, default=DEFAULT_INDEX)
    p.add_argument("--library", type=Path, default=DEFAULT_LIB)
    p.add_argument("--skip-mace", action="store_true")
    p.add_argument(
        "--refresh-endmembers",
        action="store_true",
        help="Recompute ε_M with the current MP index and rewrite E_mix "
        "from stored SQS total energies (no SQS re-relax).",
    )
    p.add_argument("--cn", type=int, default=8, choices=(6, 8))
    p.add_argument("--ridge-alpha", type=float, default=8.0)
    p.add_argument("--holdout-mae-max", type=float, default=80.0)
    p.add_argument("--yb-bias-max", type=float, default=1.5)
    p.add_argument("--temperature", type=float, default=0.08)
    p.add_argument("--n-rollouts", type=int, default=5000)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument(
        "--emix-csv",
        type=Path,
        default=None,
        help="Path to ranked_emix.csv (default: <out>/sqs_mace/ranked_emix.csv).",
    )
    p.add_argument(
        "--drop-yb",
        action="store_true",
        help="Ablation: drop Yb-containing MACE labels and the has_Yb feature.",
    )
    p.add_argument(
        "--drop-rutile",
        action="store_true",
        help="Ablation: drop Nb/Mo/W-containing MACE labels and the n_rutile feature.",
    )
    return p.parse_args()


def write_queue(out: Path) -> Path:
    rows = []
    for i, (metals, role, split) in enumerate(MIXED_QUEUE, start=1):
        els = metals.split("-")
        rows.append(
            {
                "queue_rank": i,
                "role": role,
                "split": split,
                "n": len(els),
                "formula": "(" + "".join(els) + ")O2-d",
                "metals": metals,
                "n_F": sum(e in FLUORITE for e in els),
                "n_rutile": sum(e in RUTILE for e in els),
                "has_Yb": int("Yb" in els),
                "exp_label": "holdout_exp" if split == "holdout" else "untested",
            }
        )
    path = out / "mixed_family_queue.csv"
    pd.DataFrame(rows).to_csv(path, index=False)
    return path


def metals_key(s: str) -> str:
    return "-".join(sorted(s.split("-")))


def attach_features(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if "has_Yb" not in out.columns:
        out["has_Yb"] = out["metals"].str.split("-").apply(lambda xs: int("Yb" in xs))
    return out


def design_matrix(df: pd.DataFrame, feat_cols: list[str] | None = None):
    cols = [c for c in (feat_cols or FEAT_COLS) if c in df.columns]
    x = df[cols].to_numpy(dtype=float)
    mu = x.mean(axis=0)
    sd = x.std(axis=0)
    sd = np.where(sd < 1e-12, 1.0, sd)
    z = (x - mu) / sd
    intercept = np.ones((len(df), 1))
    return np.hstack([intercept, z]), cols, mu, sd


def ridge_fit(x: np.ndarray, y: np.ndarray, alpha: float) -> np.ndarray:
    d = x.shape[1]
    a = x.T @ x + alpha * np.eye(d)
    a[0, 0] -= alpha  # do not shrink intercept
    return np.linalg.solve(a, x.T @ y)


def ridge_predict(df: pd.DataFrame, cols: list[str], mu, sd, coef: np.ndarray) -> np.ndarray:
    x = df[cols].to_numpy(dtype=float)
    z = (x - mu) / np.where(sd < 1e-12, 1.0, sd)
    intercept = np.ones((len(df), 1))
    return np.hstack([intercept, z]) @ coef


def loo_mae(x: np.ndarray, y: np.ndarray, alpha: float) -> float:
    errs = []
    n = len(y)
    for i in range(n):
        mask = np.ones(n, dtype=bool)
        mask[i] = False
        coef = ridge_fit(x[mask], y[mask], alpha)
        pred = float((x[i] @ coef))
        errs.append(abs(pred - y[i]))
    return float(np.mean(errs))


def refresh_emix_with_new_endmembers(sqs_out: Path, index_path: Path, cn: int) -> None:
    """Reuse relaxed SQS energies; only re-relax binary end-members."""
    import ast

    from pymatgen.io.cif import CifWriter

    from he_ceramic_fluorite_sqs import (
        get_mace,
        load_endmember_index,
        resolve_device,
        resolve_endmember,
        structure_energy,
    )

    emix_path = sqs_out / "ranked_emix.csv"
    df = pd.read_csv(emix_path)
    props = load_data(DEFAULT_DATA)["elements"]
    index = load_endmember_index(index_path)
    em_source = "mp_ctype"
    calc = get_mace(resolve_device("auto"), dtype="float64")
    cif_root = sqs_out / "cifs"
    cif_root.mkdir(exist_ok=True)
    needed = set()
    for raw in df["cation_counts"]:
        counts = ast.literal_eval(raw) if isinstance(raw, str) else raw
        needed.update(counts)
    cache = {}
    cache_path = sqs_out / "endmember_energies.json"
    for metal in sorted(needed):
        st, src = resolve_endmember(metal, props, cn, index, index_path)
        e, st_r = structure_energy(st, calc, True, 0.05, 80)
        n_cat = sum(1 for s in st_r if s.specie.symbol != "O")
        cache[f"{metal}_{em_source}"] = {
            "energy_eV": e,
            "n_cations": n_cat,
            "n_atoms": len(st_r),
            "e_per_cation_eV": e / n_cat,
            "relaxed": True,
            "valence": int(props[metal]["valence"]),
            "source": src,
        }
        CifWriter(st_r).write_file(str(cif_root / f"endmember_{metal}.cif"))
        print(f"  endmember {metal}: {e / n_cat:.4f} eV/cation ({src}, {len(st_r)} atoms)")
    cache_path.write_text(json.dumps(cache, indent=2), encoding="utf-8")

    rows = []
    for rec in df.to_dict(orient="records"):
        counts = ast.literal_eval(rec["cation_counts"]) if isinstance(rec["cation_counts"], str) else rec["cation_counts"]
        e_ref = sum(
            n_m * cache[f"{m}_{em_source}"]["e_per_cation_eV"] for m, n_m in counts.items()
        )
        e = float(rec["energy_eV"])
        n_at = int(rec["n_atoms_relaxed"])
        n_cat = int(rec["n_cations"])
        e_mix = e - e_ref
        rec["e_ref_eV"] = e_ref
        rec["E_mix_eV"] = e_mix
        rec["E_mix_meV_per_atom"] = 1000.0 * e_mix / n_at
        rec["E_mix_meV_per_cation"] = 1000.0 * e_mix / n_cat
        rows.append(rec)
    out_df = pd.DataFrame(rows).sort_values("E_mix_meV_per_atom").reset_index(drop=True)
    if "rank_Emix" in out_df.columns:
        out_df["rank_Emix"] = np.arange(1, len(out_df) + 1)
    data = load_data(DEFAULT_DATA)
    out_df = attach_descriptors(
        out_df,
        data["elements"],
        data["structure_pair_scores"],
        8,
        experimental=data.get("experimental", {}),
    )
    out_df = layout_rank_columns(
        out_df,
        (
            "rank_Emix",
            "role",
            "exp_label",
            "formula",
            "metals",
            "E_mix_meV_per_atom",
            "E_mix_meV_per_cation",
        ),
    )
    out_df.to_csv(emix_path, index=False)
    work = out_df[out_df["has_Yb"] != 1] if "has_Yb" in out_df.columns else out_df
    corr = spearman_vs(work, "E_mix_meV_per_atom")
    if not corr.empty:
        corr.to_csv(emix_path.parent / "corr_emix_vs_descriptors.csv", index=False)
    print(f"Rewrote {emix_path}")
    print(
        out_df[["rank_Emix", "formula", "role", "E_mix_meV_per_atom"]]
        .to_string(index=False)
        if "rank_Emix" in out_df.columns
        else out_df[["formula", "E_mix_meV_per_atom"]].to_string(index=False)
    )


def yb_bias_from_cache(cache: dict, source: str) -> tuple[float | None, str | None]:
    re_e = [
        v["e_per_cation_eV"]
        for k, v in cache.items()
        if v.get("valence") == 3 and k.endswith(source)
    ]
    key = f"Yb_{source}"
    if key not in cache or not re_e:
        return None, None
    yb = cache[key]["e_per_cation_eV"]
    med = float(np.median(re_e))
    return yb - med, cache[key].get("source")


def contains_yb(metals: str) -> bool:
    return "Yb" in metals.split("-")


def contains_rutile(metals: str) -> bool:
    return any(e in RUTILE for e in metals.split("-"))


def mdp_stats(lib: pd.DataFrame, pool: list[str], temperature: float, n_rollouts: int, seed: int) -> dict:
    lib = lib[lib["metals"].apply(lambda s: all(e in pool for e in s.split("-")))].copy()
    lib["mask"] = lib["metals"].apply(
        lambda s: sum(1 << pool.index(e) for e in s.split("-"))
    )
    w = {
        "w_F": 0.0,
        "w_T": 0.0,
        "w_O": 0.0,
        "w_delta": 0.0,
        "w_S": 0.0,
        "w_R": 0.0,
        "w_seq": 0.0,
    }
    r_of = {int(m): float(r) for m, r in zip(lib["mask"], lib["reward"])}
    V, policy, r_add, _ = solve_mdp(lib, pool, w, gamma=1.0)
    greedy = greedy_path(pool, policy)
    rng = np.random.default_rng(seed)
    rolls = [
        rollout(pool, V, r_of, r_add, 1.0, temperature, rng) for _ in range(n_rollouts)
    ]
    roll_df = pd.DataFrame(rolls)
    greedy_els = [e for e in greedy if e != "STOP"]
    return {
        "greedy_path": greedy,
        "greedy_n_F": sum(e in FLUORITE for e in greedy_els),
        "greedy_has_Yb": "Yb" in greedy_els,
        "greedy_has_rutile": any(e in RUTILE for e in greedy_els),
        "P_n_F_eq_3": float((roll_df["n_F"] == 3).mean()),
        "P_RE_only": float(((roll_df["n_F"] == 0) & (roll_df["n_rutile"] == 0)).mean()),
        "P_NbMoW": float((roll_df["n_rutile"] > 0).mean()),
        "P_has_Yb": float(roll_df["metals"].map(contains_yb).mean()),
        "n_library": int(len(lib)),
        "n_pool": int(len(pool)),
        "family_mean_E_mix_hat": lib.groupby("family")["E_mix_hat"].mean().sort_values().to_dict(),
        "roll_df": roll_df,
        "lib": lib,
    }


def main() -> None:
    args = parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    sqs_out = out / "sqs_mace"
    queue_path = write_queue(out)
    print(f"Mixed-family queue ({len(MIXED_QUEUE)}): {queue_path}")

    if not args.skip_mace:
        if not args.endmember_index.is_file():
            raise SystemExit(
                f"Missing {args.endmember_index}. Run scripts/he_ceramic_mp_endmembers.py first."
            )
        cmd = [
            sys.executable,
            str(ROOT / "scripts" / "he_ceramic_fluorite_sqs.py"),
            "--queue",
            str(queue_path),
            "--out",
            str(sqs_out),
            "--cn",
            str(args.cn),
            "--endmember-index",
            str(args.endmember_index),
        ]
        print("Running", " ".join(cmd))
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        subprocess.check_call(cmd, env=env)

    if args.refresh_endmembers:
        if not args.endmember_index.is_file():
            raise SystemExit(
                f"Missing {args.endmember_index}. Run scripts/he_ceramic_mp_endmembers.py first."
            )
        print("Refreshing ε_M / E_mix from current MP end-member index (SQS energies reused).")
        refresh_emix_with_new_endmembers(sqs_out, args.endmember_index, args.cn)

    if args.emix_csv is not None:
        emix_path = args.emix_csv
        sqs_out = emix_path.parent
    elif (args.drop_yb or args.drop_rutile) and not (sqs_out / "ranked_emix.csv").is_file():
        emix_path = DEFAULT_OUT / "sqs_mace" / "ranked_emix.csv"
        sqs_out = emix_path.parent
    else:
        emix_path = sqs_out / "ranked_emix.csv"
    if not emix_path.is_file():
        raise SystemExit(f"No MACE table at {emix_path}. Run without --skip-mace.")
    emix = attach_features(pd.read_csv(emix_path))
    if args.library.is_file() or _LEGACY_LIB.is_file():
        lib0 = load_n56_library(args.library)
        lookup = lib0.drop_duplicates("metals").set_index("metals")
        for col in FEAT_COLS + ["family", "S_structure", "exp_label"]:
            if col == "has_Yb":
                continue
            if col not in emix.columns or emix[col].isna().all():
                emix[col] = emix["metals"].map(
                    lambda m, c=col: lookup.loc[m, c] if m in lookup.index else np.nan
                )
    split_map = {m: s for m, _, s in MIXED_QUEUE}
    emix["split"] = emix["metals"].map(split_map).fillna("train")
    train_all = emix[emix["split"] == "train"].copy()
    hold = emix[emix["split"] == "holdout"].copy()
    dropped = pd.DataFrame()
    feat_cols = list(FEAT_COLS)
    keep = pd.Series(True, index=train_all.index)
    if args.drop_yb:
        keep &= ~train_all["metals"].map(contains_yb)
        feat_cols = [c for c in feat_cols if c != "has_Yb"]
    if args.drop_rutile:
        keep &= ~train_all["metals"].map(contains_rutile)
        feat_cols = [c for c in feat_cols if c != "n_rutile"]
    if args.drop_yb or args.drop_rutile:
        dropped = train_all.loc[~keep].copy()
        drop_reasons = []
        for metals in dropped["metals"]:
            tags = []
            if args.drop_yb and contains_yb(metals):
                tags.append("Yb")
            if args.drop_rutile and contains_rutile(metals):
                tags.append("rutile")
            drop_reasons.append("+".join(tags) if tags else "other")
        dropped["drop_reason"] = drop_reasons
        train = train_all.loc[keep].copy()
        print(
            f"Ablation: kept {len(train)}/{len(train_all)} train labels "
            f"(drop_yb={args.drop_yb}, drop_rutile={args.drop_rutile})."
        )
        if not dropped.empty:
            print("  dropped:", ", ".join(f"{f}[{r}]" for f, r in zip(dropped["formula"], dropped["drop_reason"])))
        print("  features:", ", ".join(feat_cols))
    else:
        train = train_all
    if train.empty:
        raise SystemExit("No training E_mix rows.")
    if "E_mix_meV_per_atom" not in train.columns:
        raise SystemExit("ranked_emix.csv has no E_mix_meV_per_atom")

    x_train, cols, mu, sd = design_matrix(train, feat_cols)
    y_train = train["E_mix_meV_per_atom"].to_numpy(dtype=float)
    coef = ridge_fit(x_train, y_train, args.ridge_alpha)
    train = train.copy()
    train["E_mix_hat"] = ridge_predict(train, cols, mu, sd, coef)
    train_mae = float(np.mean(np.abs(train["E_mix_hat"] - y_train)))
    train_loo = loo_mae(x_train, y_train, args.ridge_alpha)

    hold_mae = None
    hold_spearman = None
    if not hold.empty and "E_mix_meV_per_atom" in hold.columns:
        hold = hold.copy()
        hold["E_mix_hat"] = ridge_predict(hold, cols, mu, sd, coef)
        y_h = hold["E_mix_meV_per_atom"].to_numpy(dtype=float)
        hold_mae = float(np.mean(np.abs(hold["E_mix_hat"] - y_h)))
        if len(hold) >= 2:
            hold_spearman = float(
                pd.Series(y_h).corr(
                    pd.Series(hold["E_mix_hat"].to_numpy(dtype=float)),
                    method="spearman",
                )
            )

    if not dropped.empty:
        dropped = dropped.copy()
        dropped["E_mix_hat"] = ridge_predict(dropped, cols, mu, sd, coef)
        dropped["residual_actual_minus_hat"] = (
            dropped["E_mix_meV_per_atom"] - dropped["E_mix_hat"]
        )

    data = load_data(args.data)
    if args.library.is_file() or _LEGACY_LIB.is_file():
        lib = load_n56_library(args.library)
    else:
        class _A:
            cn = 6

        lib, _ = enumerate_library(
            _A(), data["elements"], data["structure_pair_scores"], data.get("experimental", {})
        )
    lib = attach_features(lib)
    lib["E_mix_hat"] = ridge_predict(lib, cols, mu, sd, coef)
    lib["reward"] = -lib["E_mix_hat"] / 100.0

    from he_ceramic_screen import radius_of

    props = data["elements"]
    pool = [name for name in props if radius_of(props[name], 6) is not None]
    full = mdp_stats(lib, pool, args.temperature, args.n_rollouts, args.seed)
    extra_mdps = {}
    if args.drop_yb:
        extra_mdps["no_yb_pool"] = mdp_stats(
            lib, [e for e in pool if e != "Yb"], args.temperature, args.n_rollouts, args.seed
        )
    if args.drop_rutile:
        extra_mdps["no_rutile_pool"] = mdp_stats(
            lib,
            [e for e in pool if e not in RUTILE],
            args.temperature,
            args.n_rollouts,
            args.seed,
        )
    if args.drop_yb and args.drop_rutile:
        extra_mdps["no_yb_no_rutile_pool"] = mdp_stats(
            lib,
            [e for e in pool if e != "Yb" and e not in RUTILE],
            args.temperature,
            args.n_rollouts,
            args.seed,
        )

    cache = {}
    cache_path = sqs_out / "endmember_energies.json"
    if cache_path.is_file():
        cache = json.loads(cache_path.read_text(encoding="utf-8"))
    yb_delta, yb_src = yb_bias_from_cache(cache, "mp_ctype")
    yb_ok = yb_delta is not None and abs(yb_delta) <= args.yb_bias_max
    hold_ok = hold_mae is not None and hold_mae <= args.holdout_mae_max
    allow_diff_policy = bool(yb_ok and hold_ok)

    labels = emix.copy()
    labels.to_csv(out / "mace_labels.csv", index=False)
    train.to_csv(out / "surrogate_train.csv", index=False)
    if not hold.empty:
        hold.to_csv(out / "surrogate_holdout.csv", index=False)
    if not dropped.empty:
        dropped.to_csv(out / "dropped_train_labels.csv", index=False)
    full["lib"].drop(columns=["mask"]).to_csv(out / "library_with_emix_hat.csv", index=False)
    full["roll_df"].to_csv(out / "policy_rollouts.csv", index=False)
    for name, stats in extra_mdps.items():
        stats["roll_df"].to_csv(out / f"policy_rollouts_{name}.csv", index=False)
        stats["lib"].drop(columns=["mask"]).to_csv(
            out / f"library_with_emix_hat_{name}.csv", index=False
        )

    def mdp_json(stats: dict) -> dict:
        return {k: v for k, v in stats.items() if k not in ("roll_df", "lib")}

    def residual_block(sub: pd.DataFrame) -> dict | None:
        if sub.empty:
            return None
        return {
            "n": int(len(sub)),
            "formulas": sub["formula"].tolist(),
            "mean_actual_meV_atom": float(sub["E_mix_meV_per_atom"].mean()),
            "mean_hat_meV_atom": float(sub["E_mix_hat"].mean()),
            "mean_residual_actual_minus_hat": float(sub["residual_actual_minus_hat"].mean()),
        }

    coef_named = {"intercept": float(coef[0])}
    coef_named.update({c: float(v) for c, v in zip(cols, coef[1:])})
    dropped_yb = (
        dropped[dropped["drop_reason"].str.contains("Yb")] if not dropped.empty else dropped
    )
    dropped_ru = (
        dropped[dropped["drop_reason"].str.contains("rutile")] if not dropped.empty else dropped
    )

    summary = {
        "drop_yb": bool(args.drop_yb),
        "drop_rutile": bool(args.drop_rutile),
        "n_mace_labels": int(len(emix)),
        "n_train": int(len(train)),
        "n_train_dropped": int(len(dropped)),
        "dropped_formulas": dropped["formula"].tolist() if not dropped.empty else [],
        "n_holdout": int(len(hold)),
        "features": cols,
        "ridge_alpha": args.ridge_alpha,
        "ridge_coef_standardized": coef_named,
        "train_mae_meV_atom": train_mae,
        "train_loo_mae_meV_atom": train_loo,
        "holdout_mae_meV_atom": hold_mae,
        "holdout_spearman": hold_spearman,
        "dropped_yb": residual_block(dropped_yb),
        "dropped_rutile": residual_block(dropped_ru),
        "yb_endmember_delta_eV_per_cation": yb_delta,
        "yb_endmember_source": yb_src,
        "yb_bias_ok": yb_ok,
        "holdout_ok": hold_ok,
        "allow_differentiable_policy": allow_diff_policy,
        "differentiable_policy_trained": False,
        "gate_note": (
            "Differentiable policy stays gated: label ablations do not fix "
            f"MACE ε_Yb (|Δε|≤{args.yb_bias_max} eV/cation still required)."
        ),
        "mdp": mdp_json(full),
        "family_mean_E_mix_hat": full["family_mean_E_mix_hat"],
    }
    for name, stats in extra_mdps.items():
        summary[f"mdp_{name}"] = mdp_json(stats)
    vs = {}
    for tag, path in (
        ("full_labels", DEFAULT_OUT / "summary.json"),
        ("drop_yb", DEFAULT_OUT / "drop_yb" / "summary.json"),
    ):
        if path.is_file():
            base = json.loads(path.read_text(encoding="utf-8"))
            vs[tag] = {
                "n_train": base.get("n_train"),
                "holdout_mae": base.get("holdout_mae_meV_atom"),
                "greedy": (base.get("mdp") or {}).get("greedy_path"),
                "P_n_F_eq_3": (base.get("mdp") or {}).get("P_n_F_eq_3"),
                "P_NbMoW": (base.get("mdp") or {}).get("P_NbMoW"),
            }
    if vs:
        summary["vs_previous"] = vs
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print("\nSurrogate:")
    print(f"  train MAE={train_mae:.1f}  LOO MAE={train_loo:.1f} meV/atom  n={len(train)}")
    print(f"  holdout MAE={hold_mae}  Spearman={hold_spearman}  n={len(hold)}")
    if not dropped.empty:
        for reason, sub in dropped.groupby("drop_reason"):
            print(
                f"  dropped [{reason}]: actual {sub['E_mix_meV_per_atom'].mean():.1f} vs hat "
                f"{sub['E_mix_hat'].mean():.1f} meV/atom "
                f"(mean actual−hat={sub['residual_actual_minus_hat'].mean():.1f})"
            )
    print(f"  Yb Δε={yb_delta} eV/cation ({yb_src})  yb_ok={yb_ok}  hold_ok={hold_ok}")
    print(f"  allow differentiable policy: {allow_diff_policy} (not trained)")
    print("\nMDP with r=-E_mix_hat (no n_F, no seq shaping), full pool:")
    print("  greedy:", " → ".join(full["greedy_path"]))
    print(
        f"  P(n_F=3)={full['P_n_F_eq_3']:.3f}  P(RE-only)={full['P_RE_only']:.3f}  "
        f"P(NbMoW)={full['P_NbMoW']:.3f}  P(has_Yb)={full['P_has_Yb']:.3f}"
    )
    labels_print = {
        "no_yb_pool": "Yb removed from element pool",
        "no_rutile_pool": "Nb/Mo/W removed from element pool",
        "no_yb_no_rutile_pool": "Yb and Nb/Mo/W removed from element pool",
    }
    for name, stats in extra_mdps.items():
        print(f"\nMDP, {labels_print.get(name, name)}:")
        print("  greedy:", " → ".join(stats["greedy_path"]))
        print(
            f"  P(n_F=3)={stats['P_n_F_eq_3']:.3f}  P(RE-only)={stats['P_RE_only']:.3f}  "
            f"P(NbMoW)={stats['P_NbMoW']:.3f}"
        )
    print("  mean E_mix_hat by family (full library):")
    print(full["lib"].groupby("family")["E_mix_hat"].mean().sort_values().to_string())
    print(f"\nWrote {out}")


if __name__ == "__main__":
    main()
