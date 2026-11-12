"""铪酸盐 A₂Hf₂O₇：A 位五元描述符全表 + δ_r 能量梯子。

B=Hf。A 池 {Y,La,Sm,Gd,Dy,Ho,Er,Tm,Yb,Lu}，C(10,5)=252。
r = r̄_A(CN8) / r_Hf(CN6)。δ_r、Γ_M 只在 A 位等摩尔上算。
Fan 盒（r∈[1.4,1.5] 且 δ_r>5%）只作标签，不定切。两根纤维强制进梯子。
不进萤石 HEO 的 pass_gate，不用 1773 K。

    python scripts/a2b2o7_hafnate_screen.py
"""

from __future__ import annotations

import json
import math
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

DEFAULT_DATA = ROOT / "data" / "he_ceramic" / "element_properties.json"
DEFAULT_OUT = ROOT / "outputs" / "a2b2o7_hafnate"
A_POOL = ("Y", "La", "Sm", "Gd", "Dy", "Ho", "Er", "Tm", "Yb", "Lu")
B_ION = "Hf"
N_LADDER = 20
FAN_R_LO, FAN_R_HI = 1.40, 1.50
FAN_DR = 5.0
SUBRAMANIAN_R = 1.46

HOLD = {
    frozenset(("Y", "Ho", "Er", "Yb", "Lu")): {
        "name": "YHoErYbLu",
        "formula": "(YHoErYbLu)2Hf2O7",
        "A": ("Y", "Ho", "Er", "Yb", "Lu"),
        "holdout": 1,
    },
    frozenset(("La", "Sm", "Gd", "Y", "Lu")): {
        "name": "LaSmGdYLu",
        "formula": "(LaSmGdYLu)2Hf2O7",
        "A": ("La", "Sm", "Gd", "Y", "Lu"),
        "holdout": 1,
    },
}


def rms_rel_pct(values: np.ndarray, xs: np.ndarray) -> float:
    bar = float(np.dot(xs, values))
    if abs(bar) < 1e-18:
        return 0.0
    return 100.0 * math.sqrt(float(np.dot(xs, (1.0 - values / bar) ** 2)))


def load_props(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))["elements"]


def combo_name(combo: tuple[str, ...]) -> dict:
    key = frozenset(combo)
    if key in HOLD:
        return dict(HOLD[key])
    return {
        "name": "".join(combo),
        "formula": f"({''.join(combo)})2Hf2O7",
        "A": combo,
        "holdout": 0,
    }


def describe(combo: tuple[str, ...], props: dict) -> dict:
    meta = combo_name(combo)
    a = meta["A"]
    n = len(a)
    xs = np.full(n, 1.0 / n)
    radii = np.array([float(props[m]["radius_cn8_A"]) for m in a], dtype=float)
    masses = np.array([float(props[m]["atomic_mass_u"]) for m in a], dtype=float)
    r_hf6 = float(props[B_ION]["radius_cn6_A"])
    r_mean = float(np.mean(radii))
    d_r = float(rms_rel_pct(radii, xs))
    d_m = float(rms_rel_pct(masses, xs))
    r_ratio = r_mean / r_hf6
    sd = float(np.sqrt(np.sum((radii - r_mean) ** 2) / (n - 1)))
    return {
        "name": meta["name"],
        "formula": meta["formula"],
        "A": "-".join(a),
        "B": B_ION,
        "holdout": int(meta["holdout"]),
        "has_Yb": int("Yb" in a),
        "has_La": int("La" in a),
        "r_A_mean_cn8_A": r_mean,
        "r_Hf_cn6_A": r_hf6,
        "r_A_over_r_Hf": r_ratio,
        "radius_SD_A": sd,
        "delta_r_pct": d_r,
        "gamma_r": (d_r / 100.0) ** 2,
        "delta_M_pct": d_m,
        "gamma_M": (d_m / 100.0) ** 2,
        "subramanian_P": int(r_ratio >= SUBRAMANIAN_R),
        "in_fan_box": int((FAN_R_LO <= r_ratio <= FAN_R_HI) and d_r > FAN_DR),
    }


def pick_ladder(df: pd.DataFrame, n: int = N_LADDER) -> pd.DataFrame:
    hold = df[df["holdout"] == 1].copy()
    rest = df[df["holdout"] == 0].sort_values("delta_r_pct").reset_index(drop=True)
    n_extra = max(0, n - len(hold))
    if n_extra == 0 or rest.empty:
        out = hold
    else:
        idx = np.unique(np.round(np.linspace(0, len(rest) - 1, n_extra)).astype(int))
        out = pd.concat([hold, rest.iloc[idx]], ignore_index=True)
    out = out.drop_duplicates(subset=["name"]).copy()
    out = out.sort_values(["holdout", "delta_r_pct"], ascending=[False, True]).reset_index(drop=True)
    out["queue_rank"] = range(1, len(out) + 1)
    return out


def main() -> None:
    props = load_props(DEFAULT_DATA)
    rows = [describe(c, props) for c in combinations(A_POOL, 5)]
    df = pd.DataFrame(rows)
    df = df.sort_values(["delta_r_pct", "r_A_over_r_Hf"]).reset_index(drop=True)
    df["rank_delta_r"] = range(1, len(df) + 1)
    out = DEFAULT_OUT
    out.mkdir(parents=True, exist_ok=True)
    desc_path = out / "ranked_descriptors.csv"
    df.to_csv(desc_path, index=False)
    ladder = pick_ladder(df)
    q_path = out / "queue_ladder.csv"
    ladder.to_csv(q_path, index=False)
    summary = {
        "pipeline": "a2b2o7_hafnate",
        "n_pool": len(A_POOL),
        "n_formulas": len(df),
        "n_ladder": len(ladder),
        "r_min": float(df["r_A_over_r_Hf"].min()),
        "r_max": float(df["r_A_over_r_Hf"].max()),
        "delta_r_min": float(df["delta_r_pct"].min()),
        "delta_r_max": float(df["delta_r_pct"].max()),
        "n_subramanian_P": int(df["subramanian_P"].sum()),
        "n_fan_box": int(df["in_fan_box"].sum()),
        "n_holdout": int(df["holdout"].sum()),
        "note": "Descriptors only. Energy is the δ_r ladder, not 1773 K gate.",
    }
    (out / "descriptor_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(
        f"252 descriptors -> {desc_path}  "
        f"r={summary['r_min']:.3f}–{summary['r_max']:.3f}  "
        f"δr={summary['delta_r_min']:.2f}–{summary['delta_r_max']:.2f}%  "
        f"Fan box {summary['n_fan_box']}  P-window {summary['n_subramanian_P']}",
        flush=True,
    )
    print(f"Ladder {len(ladder)} -> {q_path}", flush=True)
    for rec in ladder.to_dict(orient="records"):
        tag = "holdout" if rec["holdout"] else ("Fan" if rec["in_fan_box"] else "")
        print(
            f"  {rec['queue_rank']:2d} {rec['name']:16s}  "
            f"r={rec['r_A_over_r_Hf']:.3f}  δr={rec['delta_r_pct']:.2f}%  "
            f"Γ_M={rec['gamma_M']:.4f}  {tag}",
            flush=True,
        )


if __name__ == "__main__":
    main()
