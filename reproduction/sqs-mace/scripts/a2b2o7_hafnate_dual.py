"""铪酸盐双相：大 RE 焦绿石 + 小 RE 萤石混合物 vs 同一总成分单相。

无新实验。不铺 Fan 盒，不用 1773 K，不把 C 型 + HfO₂ 当双相。
复用 outputs/a2b2o7_hafnate/energies.json。不杀 ComfyUI。

    python scripts/a2b2o7_hafnate_dual.py --cifs-only
    python scripts/a2b2o7_hafnate_dual.py --device cuda
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from pymatgen.io.cif import CifWriter

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from a2b2o7_hafnate import (  # noqa: E402
    DEFAULT_DATA,
    DEFAULT_OUT,
    DELTA,
    cache_key,
    decorate_fluorite_a2b2o7,
    decorate_pyrochlore,
    load_element_props,
    resolve_out,
    vegard_a_counts,
)
from a2b2o7_hafnate_screen import A_POOL, B_ION, combo_name, describe  # noqa: E402
from he_ceramic_compete_sqs import stable_seed  # noqa: E402
from he_ceramic_fluorite_sqs import get_mace, resolve_device, structure_energy  # noqa: E402

PARENTS: tuple[tuple[str, ...], ...] = (
    ("Y", "Ho", "Er", "Yb", "Lu"),
    ("La", "Sm", "Gd", "Y", "Lu"),
    ("Y", "La", "Ho", "Yb", "Lu"),
    ("Y", "La", "Sm", "Er", "Yb"),
    ("La", "Sm", "Gd", "Ho", "Er"),
    ("Y", "Dy", "Ho", "Er", "Tm"),
    ("Dy", "Ho", "Er", "Tm", "Lu"),
    ("Sm", "Dy", "Ho", "Er", "Yb"),
    ("La", "Sm", "Tm", "Yb", "Lu"),
)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=DEFAULT_DATA)
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument("--sqs-trials", type=int, default=400)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--cifs-only", action="store_true")
    p.add_argument("--no-relax", action="store_true")
    p.add_argument("--fmax", type=float, default=0.05)
    p.add_argument("--max-steps", type=int, default=80)
    p.add_argument("--device", type=str, default="auto", choices=("auto", "cuda", "cpu"))
    p.add_argument("--model-path", type=Path, default=None)
    return p.parse_args()


def pool_order(metals: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(m for m in A_POOL if m in metals)


def frag_name(metals: tuple[str, ...]) -> str:
    return "frag" + "".join(pool_order(metals))


def radius_desc(metals: tuple[str, ...], props: dict) -> tuple[str, ...]:
    return tuple(sorted(metals, key=lambda m: -float(props[m]["radius_cn8_A"])))


def vegard_ab(a_metals: tuple[str, ...], b_ion: str, props: dict) -> float:
    counts = {m: 1 for m in a_metals}
    counts[b_ion] = len(a_metals)
    return vegard_a_counts(counts, props, cn=8)


def parent_splits(a_metals: tuple[str, ...], props: dict) -> list[dict]:
    ordered = radius_desc(a_metals, props)
    return [
        {
            "split": "2+3",
            "large": pool_order(ordered[:2]),
            "small": pool_order(ordered[2:]),
            "x_large": 0.4,
        },
        {
            "split": "3+2",
            "large": pool_order(ordered[:3]),
            "small": pool_order(ordered[3:]),
            "x_large": 0.6,
        },
    ]


def needed_cells(props: dict) -> tuple[list[dict], list[dict], list[dict]]:
    parents = []
    splits = []
    frags: dict[tuple[str, str], dict] = {}
    for combo in PARENTS:
        meta = combo_name(combo)
        desc = describe(meta["A"], props)
        parents.append({**meta, **desc, "A": tuple(meta["A"])})
        for sp in parent_splits(tuple(meta["A"]), props):
            large, small = sp["large"], sp["small"]
            splits.append(
                {
                    "parent": meta["name"],
                    "formula": meta["formula"],
                    "split": sp["split"],
                    "large": large,
                    "small": small,
                    "x_large": sp["x_large"],
                    "large_name": frag_name(large),
                    "small_name": frag_name(small),
                }
            )
            frags[(frag_name(large), "pyrochlore")] = {
                "name": frag_name(large),
                "formula": f"({''.join(large)})2Hf2O7",
                "A": large,
                "B": B_ION,
                "kind": "pyrochlore",
                "role": "large_P",
            }
            frags[(frag_name(small), "fluorite")] = {
                "name": frag_name(small),
                "formula": f"({''.join(small)})2Hf2O7",
                "A": small,
                "B": B_ION,
                "kind": "fluorite",
                "role": "small_F",
            }
    return parents, splits, list(frags.values())


def decorate_one(job: dict, props: dict, seed: int, n_trials: int):
    a_metals = job["A"]
    b_ion = job["B"]
    a_f = vegard_ab(a_metals, b_ion, props)
    a_p = 2.0 * a_f
    rng = np.random.default_rng(stable_seed(seed, job["name"], job["kind"]))
    if job["kind"] == "pyrochlore":
        return decorate_pyrochlore(a_metals, b_ion, a_p, rng, n_trials)
    return decorate_fluorite_a2b2o7(a_metals, b_ion, a_f, rng, n_trials)


def main() -> None:
    try:
        sys.stdout.reconfigure(line_buffering=True)
        sys.stderr.reconfigure(line_buffering=True)
    except Exception:  # noqa: BLE001
        pass
    args = parse_args()
    os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
    props = load_element_props(args.data)
    out = resolve_out(args.out)
    out.mkdir(parents=True, exist_ok=True)
    cif_root = out / "cifs"
    cif_root.mkdir(exist_ok=True)
    cache_path = out / "energies.json"
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.is_file() else {}

    parents, splits, frags = needed_cells(props)
    pd.DataFrame(
        [{**{k: v for k, v in p.items() if k != "A"}, "A": "-".join(p["A"])} for p in parents]
    ).to_csv(out / "queue_dual_parents.csv", index=False)
    pd.DataFrame(
        [
            {
                **{k: v for k, v in s.items() if k not in {"large", "small"}},
                "large": "-".join(s["large"]),
                "small": "-".join(s["small"]),
            }
            for s in splits
        ]
    ).to_csv(out / "queue_dual_splits.csv", index=False)
    pd.DataFrame(
        [{**{k: v for k, v in f.items() if k != "A"}, "A": "-".join(f["A"])} for f in frags]
    ).to_csv(out / "queue_dual_frags.csv", index=False)

    jobs: list[dict] = []
    for p in parents:
        for kind in ("fluorite", "pyrochlore"):
            jobs.append(
                {
                    "name": p["name"],
                    "formula": p["formula"],
                    "A": p["A"],
                    "B": B_ION,
                    "kind": kind,
                    "role": "parent",
                }
            )
    jobs.extend(frags)
    seen: set[tuple[str, str]] = set()
    uniq = []
    for j in jobs:
        key = (j["name"], j["kind"])
        if key in seen:
            continue
        seen.add(key)
        uniq.append(j)
    jobs = uniq

    built = []
    for job in jobs:
        st, inf = decorate_one(job, props, args.seed, args.sqs_trials)
        cell = f"{job['name']}_{job['kind']}"
        cif_path = cif_root / f"{cell}_init.cif"
        CifWriter(st).write_file(str(cif_path))
        row = {
            **job,
            "A_join": "-".join(job["A"]),
            "cell_name": cell,
            "cif_init": str(cif_path.relative_to(ROOT)).replace("\\", "/"),
            **{k: v for k, v in inf.items() if k != "cation_counts"},
            "cation_counts": json.dumps(inf["cation_counts"], sort_keys=True),
            "_structure": st,
        }
        built.append(row)
        print(
            f"{cell}: {row['n_cations']} cat + {row['n_oxygen']} O "
            f"({row['n_atoms']} atoms, {row['decoration']})",
            flush=True,
        )

    pd.DataFrame([{k: v for k, v in r.items() if k != "_structure"} for r in built]).to_csv(
        out / "sqs_dual_structures.csv", index=False
    )
    if args.cifs_only:
        print(f"Wrote {out / 'sqs_dual_structures.csv'} ({len(built)} cells)", flush=True)
        return

    device = resolve_device(args.device)
    print(f"Loading MACE medium-mpa-0 on {device} ...", flush=True)
    dtype = "float32" if args.no_relax else "float64"
    calc = get_mace(device, args.model_path, dtype=dtype)
    relax = not args.no_relax
    scored = []
    for row in built:
        key = cache_key(row["name"], row["kind"], relax)
        hit = cache.get(key)
        if hit and hit.get("relaxed") == relax and "e_per_cation_eV" in hit:
            row.update(hit)
            scored.append(row)
            print(
                f"  cache {row['cell_name']}: {1000.0 * row['e_per_cation_eV']:.1f} meV/cation",
                flush=True,
            )
            continue
        try:
            e, st_r = structure_energy(row["_structure"], calc, relax, args.fmax, args.max_steps)
        except Exception as exc:  # noqa: BLE001
            row["error"] = str(exc)
            scored.append(row)
            print(f"FAILED {row['cell_name']}: {exc}", flush=True)
            continue
        n_cat = int(row["n_cations"])
        payload = {
            "energy_eV": e,
            "e_per_cation_eV": e / n_cat,
            "relaxed": relax,
            "n_steps_max": args.max_steps,
        }
        cif_r = cif_root / f"{row['cell_name']}_relaxed.cif"
        CifWriter(st_r).write_file(str(cif_r))
        payload["cif_relaxed"] = str(cif_r.relative_to(ROOT)).replace("\\", "/")
        cache[key] = payload
        cache_path.write_text(json.dumps(cache, indent=2), encoding="utf-8")
        row.update(payload)
        scored.append(row)
        print(
            f"  {row['cell_name']}: {1000.0 * payload['e_per_cation_eV']:.1f} meV/cation",
            flush=True,
        )

    by = {(r["name"], r["kind"]): r for r in scored}
    parent_rows = []
    for p in parents:
        frow = by.get((p["name"], "fluorite"), {})
        prow = by.get((p["name"], "pyrochlore"), {})
        e_f = frow.get("e_per_cation_eV")
        e_p = prow.get("e_per_cation_eV")
        dE = None if e_f is None or e_p is None else 1000.0 * (e_f - e_p)
        parent_rows.append(
            {
                "fiber": p["name"],
                "formula": p["formula"],
                "has_Yb": int("Yb" in p["A"]),
                "holdout": p.get("holdout"),
                "r_A_over_r_Hf": p.get("r_A_over_r_Hf"),
                "delta_r_pct": p.get("delta_r_pct"),
                "gamma_M": p.get("gamma_M"),
                "in_fan_box": p.get("in_fan_box"),
                "subramanian_P": p.get("subramanian_P"),
                "n_cations": prow.get("n_cations") or frow.get("n_cations"),
                "n_oxygen": prow.get("n_oxygen") or frow.get("n_oxygen"),
                "o_per_cation": 1.75,
                "delta_O": DELTA,
                "e_fluorite_eV_per_cation": e_f,
                "e_pyrochlore_eV_per_cation": e_p,
                "dE_F_minus_P_meV": dE,
                "pyrochlore_lower": None if dE is None else bool(dE > 0),
                "error_fluorite": frow.get("error"),
                "error_pyrochlore": prow.get("error"),
            }
        )
    ladder_path = out / "ranked_pyro_vs_fluorite.csv"
    if ladder_path.is_file():
        old = pd.read_csv(ladder_path)
        have = set(old["fiber"].astype(str))
        add = pd.DataFrame([r for r in parent_rows if r["fiber"] not in have])
        if not add.empty:
            pd.concat([old, add], ignore_index=True).to_csv(ladder_path, index=False)

    rows_out = []
    for s in splits:
        parent = s["parent"]
        frow = by.get((parent, "fluorite"), {})
        prow = by.get((parent, "pyrochlore"), {})
        grow = by.get((s["large_name"], "pyrochlore"), {})
        srow = by.get((s["small_name"], "fluorite"), {})
        e_f = frow.get("e_per_cation_eV")
        e_p = prow.get("e_per_cation_eV")
        e_lp = grow.get("e_per_cation_eV")
        e_sf = srow.get("e_per_cation_eV")
        x = float(s["x_large"])
        e_mix = None
        if e_lp is not None and e_sf is not None:
            e_mix = x * e_lp + (1.0 - x) * e_sf
        e_single = None
        if e_f is not None and e_p is not None:
            e_single = min(e_f, e_p)
        dE_pf = None if e_single is None or e_mix is None else 1000.0 * (e_single - e_mix)
        desc = next(p for p in parents if p["name"] == parent)
        rows_out.append(
            {
                "parent": parent,
                "formula": s["formula"],
                "split": s["split"],
                "large": "-".join(s["large"]),
                "small": "-".join(s["small"]),
                "x_large": x,
                "has_La": int("La" in desc["A"]),
                "holdout": desc.get("holdout"),
                "r_A_over_r_Hf": desc.get("r_A_over_r_Hf"),
                "delta_r_pct": desc.get("delta_r_pct"),
                "in_fan_box": desc.get("in_fan_box"),
                "e_parent_F_eV": e_f,
                "e_parent_P_eV": e_p,
                "e_large_P_eV": e_lp,
                "e_small_F_eV": e_sf,
                "e_mix_PF_eV": e_mix,
                "e_single_min_eV": e_single,
                "dE_PF_meV": dE_pf,
                "split_favored": None if dE_pf is None else bool(dE_pf > 0),
                "error": grow.get("error") or srow.get("error") or frow.get("error") or prow.get("error"),
            }
        )
        if dE_pf is not None:
            print(
                f"{s['formula']} {s['split']}: ΔE_PF={dE_pf:+.1f} meV/cation "
                f"P({'-'.join(s['large'])})+F({'-'.join(s['small'])})",
                flush=True,
            )

    out_df = pd.DataFrame(rows_out)
    out_df.to_csv(out / "ranked_dual_phase.csv", index=False)
    best = (
        out_df.dropna(subset=["dE_PF_meV"])
        .sort_values("dE_PF_meV", ascending=False)
        .drop_duplicates("parent")
    )
    done = out_df.dropna(subset=["dE_PF_meV"])
    summary = {
        "pipeline": "a2b2o7_hafnate_dual",
        "n_parents": len(parents),
        "n_splits": len(splits),
        "n_unique_cells": len(jobs),
        "n_done_splits": int(len(done)),
        "n_split_favored": int((done["dE_PF_meV"] > 0).sum()) if len(done) else 0,
        "best_per_parent": best[["parent", "split", "dE_PF_meV"]].to_dict(orient="records"),
        "note": "ΔE_PF = min(E_F,E_P) − [x E_P(large)+ (1−x) E_F(small)]. "
        "Positive = enthalpy drive to P+F. Not an XRD classifier. No kT gate.",
    }
    (out / "dual_phase_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Wrote {out / 'ranked_dual_phase.csv'}", flush=True)


if __name__ == "__main__":
    main()
