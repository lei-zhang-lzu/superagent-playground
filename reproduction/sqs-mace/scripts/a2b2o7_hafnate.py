"""高熵稀土铪酸盐 A₂B₂O₇：Fd-3m 焦绿石对同计量无序萤石（SQS + MACE）。

独立于萤石 HEO 筛选（Ce 锁、pass_gate、μ_mix、补偿 δ、1773 K 过关）。
不写回 outputs/he_ceramic_screen，不用 k_B T 当门。

默认两根 Fan 等 JMST 2023 纤维
  (YHoErYbLu)₂Hf₂O₇
  (LaSmGdYLu)₂Hf₂O₇
O/M = 1.75。ΔE = E(萤石) − E(焦绿石)；正值 = 焦绿石更低。

只复用 SQS/MACE 原语（建胞、弛豫），不走 he_ceramic_screen。不杀 ComfyUI。

    python scripts/a2b2o7_hafnate.py --cifs-only
    python scripts/a2b2o7_hafnate.py --device cuda
    python scripts/a2b2o7_hafnate.py --queue outputs/a2b2o7_hafnate/queue_ladder.csv --device cuda
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
from pathlib import Path

import numpy as np
from pymatgen.core import Lattice, Structure
from pymatgen.io.cif import CifWriter

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from he_ceramic_compete_sqs import drop_sites, n_vac_for_delta, stable_seed  # noqa: E402
from he_ceramic_fluorite_sqs import (  # noqa: E402
    R_OXYGEN_CN4,
    cation_bonds_from_structure,
    farthest_vacancies,
    fluorite_conventional,
    get_mace,
    pair_mismatch,
    resolve_device,
    structure_energy,
)

DEFAULT_DATA = ROOT / "data" / "he_ceramic" / "element_properties.json"
DEFAULT_OUT = ROOT / "outputs" / "a2b2o7_hafnate"
DELTA = 0.25
# pymatgen Fd-3m origin 1: A 16c (1/8,1/8,1/8), B 16d (5/8,5/8,5/8),
# O 48f (x,0,0) x≈0.33, O' 8b (1/2,1/2,1/2). x≈0.42 overlaps on this origin.
X_48F = 0.330
PYRO_SC = [[2, 1, 0], [-1, 2, 0], [0, 0, 1]]  # det = 5 on primitive → 20 A + 20 B
PYRO_SC_3 = [[2, 1, 0], [-1, 1, 0], [0, 0, 1]]  # det = 3 → 12 A + 12 B
FLUORITE_SC = (5, 2, 1)  # 10 conventional cells → 40 cations
FLUORITE_SC_3 = (2, 3, 1)  # 6 conventional cells → 24 cations
A_PLACEHOLDER = "Zr"


def pyro_sc_for(n_a_metals: int) -> list:
    if n_a_metals == 3:
        return PYRO_SC_3
    if n_a_metals in (1, 2, 4, 5):
        return PYRO_SC
    raise ValueError(f"no pyrochlore supercell for {n_a_metals} A metals")


def fluorite_sc_for(n_a_metals: int) -> tuple[int, int, int]:
    if n_a_metals == 3:
        return FLUORITE_SC_3
    if n_a_metals in (1, 2, 4, 5):
        return FLUORITE_SC
    raise ValueError(f"no fluorite supercell for {n_a_metals} A metals")

FIBERS = (
    {
        "name": "YHoErYbLu",
        "formula": "(YHoErYbLu)2Hf2O7",
        "A": ("Y", "Ho", "Er", "Yb", "Lu"),
        "B": "Hf",
    },
    {
        "name": "LaSmGdYLu",
        "formula": "(LaSmGdYLu)2Hf2O7",
        "A": ("La", "Sm", "Gd", "Y", "Lu"),
        "B": "Hf",
    },
)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=DEFAULT_DATA)
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument(
        "--queue",
        type=Path,
        default=None,
        help="CSV from a2b2o7_hafnate_screen.py (name, formula, A, B). "
        "Default: the two Fan holdout fibers.",
    )
    p.add_argument("--sqs-trials", type=int, default=400)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--cifs-only", action="store_true")
    p.add_argument("--no-relax", action="store_true")
    p.add_argument("--fmax", type=float, default=0.05)
    p.add_argument("--max-steps", type=int, default=80)
    p.add_argument("--device", type=str, default="auto", choices=("auto", "cuda", "cpu"))
    p.add_argument("--model-path", type=Path, default=None)
    return p.parse_args()


def resolve_out(path: Path) -> Path:
    p = Path(path)
    return p.resolve() if p.is_absolute() else (ROOT / p).resolve()


def load_jobs(queue: Path | None) -> list[dict]:
    if queue is None:
        return [dict(x) for x in FIBERS]
    path = resolve_out(queue)
    import pandas as pd

    df = pd.read_csv(path)
    jobs = []
    for rec in df.to_dict(orient="records"):
        a = tuple(str(rec["A"]).split("-"))
        jobs.append(
            {
                "name": str(rec["name"]),
                "formula": str(rec["formula"]),
                "A": a,
                "B": str(rec.get("B") or "Hf"),
                "extra": {k: rec[k] for k in rec if k not in {"name", "formula", "A", "B"}},
            }
        )
    if not jobs:
        raise SystemExit(f"empty queue: {path}")
    return jobs


def load_element_props(path: Path) -> dict:
    blob = json.loads(Path(path).read_text(encoding="utf-8"))
    return blob["elements"]


def vegard_a_counts(counts: dict[str, int], props: dict, cn: int = 8) -> float:
    n = float(sum(counts.values()))
    r_bar = sum(float(props[m][f"radius_cn{cn}_A"]) * c for m, c in counts.items()) / n
    return (4.0 / math.sqrt(3.0)) * (r_bar + R_OXYGEN_CN4)


def sample_sqs_labels_counts(
    counts: dict[str, int],
    n_sites: int,
    pairs: list[tuple[int, int]],
    rng: np.random.Generator,
    n_trials: int,
    metals: tuple[str, ...],
) -> list[str]:
    base: list[str] = []
    for m in metals:
        base.extend([m] * int(counts[m]))
    if len(base) != n_sites:
        raise ValueError(f"counts sum {len(base)} != n_sites {n_sites}")
    best: list[str] | None = None
    best_s = float("inf")
    for _ in range(n_trials):
        labels = list(base)
        rng.shuffle(labels)
        s = pair_mismatch(labels, pairs, metals)
        if s < best_s:
            best_s = s
            best = labels
    assert best is not None
    return best


def pyrochlore_conventional(a: float, a_ion: str, b_ion: str) -> Structure:
    st = Structure.from_spacegroup(
        227,
        Lattice.cubic(a),
        [a_ion, b_ion, "O", "O"],
        [
            [0.125, 0.125, 0.125],
            [0.625, 0.625, 0.625],
            [X_48F, 0.0, 0.0],
            [0.5, 0.5, 0.5],
        ],
    )
    n_a = sum(1 for s in st if s.specie.symbol == a_ion)
    n_b = sum(1 for s in st if s.specie.symbol == b_ion)
    n_o = sum(1 for s in st if s.specie.symbol == "O")
    if (n_a, n_b, n_o) != (16, 16, 56):
        raise RuntimeError(f"Fd-3m A2B2O7 should be 16+16+56, got {n_a}+{n_b}+{n_o}")
    return st


def decorate_pyrochlore(
    a_metals: tuple[str, ...],
    b_ion: str,
    a_lat: float,
    rng: np.random.Generator,
    n_trials: int,
) -> tuple[Structure, dict]:
    proto = pyrochlore_conventional(a_lat, A_PLACEHOLDER, b_ion)
    prim = proto.get_primitive_structure()
    prim.make_supercell(pyro_sc_for(len(a_metals)))
    a_idx = [i for i, s in enumerate(prim) if s.specie.symbol == A_PLACEHOLDER]
    b_idx = [i for i, s in enumerate(prim) if s.specie.symbol == b_ion]
    n_a, n_b = len(a_idx), len(b_idx)
    n_o = sum(1 for s in prim if s.specie.symbol == "O")
    if n_a % len(a_metals) or n_a != n_b:
        raise RuntimeError(f"A/B counts {n_a}/{n_b} not usable for {a_metals}")
    k = n_a // len(a_metals)
    counts = {m: k for m in a_metals}
    pairs = cation_bonds_from_structure(prim, a_idx)
    labels = sample_sqs_labels_counts(counts, n_a, pairs, rng, n_trials, a_metals)
    species = [s.specie.symbol for s in prim]
    for i, lab in zip(a_idx, labels):
        species[i] = lab
    structure = Structure(prim.lattice, species, [s.frac_coords for s in prim])
    dmat = structure.distance_matrix.copy()
    np.fill_diagonal(dmat, np.inf)
    dmin = float(np.min(dmat))
    if dmin < 1.6:
        raise RuntimeError(f"pyrochlore dmin={dmin:.3f} Å; 48f x or supercell is overlapping")
    n_cat = n_a + n_b
    info = {
        "decoration": "pyrochlore_Fd-3m",
        "a_init_A": a_lat,
        "n_cations": n_cat,
        "n_oxygen": n_o,
        "n_vacancy": n_cat * 2 - n_o,
        "n_atoms": len(structure),
        "o_per_cation": n_o / n_cat,
        "delta_O": (n_cat * 2 - n_o) / n_cat,
        "sqs_pair_mismatch": pair_mismatch(labels, pairs, a_metals),
        "cation_counts": {**counts, b_ion: n_b},
        "n_A": n_a,
        "n_B": n_b,
        "pyro_sc": pyro_sc_for(len(a_metals)),
    }
    return structure, info


def decorate_fluorite_a2b2o7(
    a_metals: tuple[str, ...],
    b_ion: str,
    a_f: float,
    rng: np.random.Generator,
    n_trials: int,
) -> tuple[Structure, dict]:
    sc = fluorite_sc_for(len(a_metals))
    proto = fluorite_conventional(a_f, b_ion)
    proto.make_supercell(list(sc))
    cat_idx = [i for i, s in enumerate(proto) if s.specie.symbol != "O"]
    ox_idx = [i for i, s in enumerate(proto) if s.specie.symbol == "O"]
    n_cat = len(cat_idx)
    n_a_each = n_cat // (2 * len(a_metals))
    n_b = n_cat // 2
    if 2 * n_a_each * len(a_metals) != n_cat:
        raise RuntimeError(f"{n_cat} cations cannot split 1:1 A{len(a_metals)}:B")
    counts = {m: n_a_each for m in a_metals}
    counts[b_ion] = n_b
    metals = a_metals + (b_ion,)
    pairs = cation_bonds_from_structure(proto, cat_idx)
    labels = sample_sqs_labels_counts(counts, n_cat, pairs, rng, n_trials, metals)
    species = [s.specie.symbol for s in proto]
    for i, lab in zip(cat_idx, labels):
        species[i] = lab
    n_vac = n_vac_for_delta(n_cat, DELTA)
    ox_cart = np.array([proto[i].coords for i in ox_idx], dtype=float)
    vac_local = farthest_vacancies(ox_cart, n_vac, rng)
    drop = {ox_idx[i] for i in vac_local}
    labeled = Structure(proto.lattice, species, [s.frac_coords for s in proto])
    structure = drop_sites(labeled, drop)
    n_o = n_cat * 2 - n_vac
    info = {
        "decoration": "fluorite_sqs",
        "a_init_A": a_f,
        "supercell": list(sc),
        "n_cations": n_cat,
        "n_oxygen": n_o,
        "n_vacancy": n_vac,
        "n_atoms": len(structure),
        "o_per_cation": n_o / n_cat,
        "delta_O": n_vac / n_cat,
        "sqs_pair_mismatch": pair_mismatch(labels, pairs, metals),
        "cation_counts": counts,
    }
    return structure, info


def cache_key(name: str, kind: str, relax: bool) -> str:
    return f"{name}|{kind}|d{DELTA:.4f}|relax={int(relax)}"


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
    jobs = load_jobs(args.queue)

    built: list[dict] = []
    for fiber in jobs:
        a_metals = fiber["A"]
        b_ion = fiber["B"]
        n_a_each = 4
        n_b = 20
        counts = {m: n_a_each for m in a_metals}
        counts[b_ion] = n_b
        a_f = vegard_a_counts(counts, props, cn=8)
        a_p = 2.0 * a_f
        rng_p = np.random.default_rng(stable_seed(args.seed, fiber["name"], "pyrochlore"))
        st_p, inf_p = decorate_pyrochlore(a_metals, b_ion, a_p, rng_p, args.sqs_trials)
        rng_f = np.random.default_rng(stable_seed(args.seed, fiber["name"], "fluorite"))
        st_f, inf_f = decorate_fluorite_a2b2o7(a_metals, b_ion, a_f, rng_f, args.sqs_trials)
        if inf_p["n_cations"] != inf_f["n_cations"] or inf_p["n_oxygen"] != inf_f["n_oxygen"]:
            raise RuntimeError(
                f"{fiber['name']}: atom count mismatch pyro {inf_p['n_cations']}+{inf_p['n_oxygen']} "
                f"vs fluorite {inf_f['n_cations']}+{inf_f['n_oxygen']}"
            )
        for kind, st, inf in (("pyrochlore", st_p, inf_p), ("fluorite", st_f, inf_f)):
            name = f"{fiber['name']}_{kind}"
            cif_path = cif_root / f"{name}_init.cif"
            CifWriter(st).write_file(str(cif_path))
            extra = fiber.get("extra") or {}
            row = {
                "fiber": fiber["name"],
                "formula": fiber["formula"],
                "kind": kind,
                "has_Yb": int("Yb" in a_metals),
                "delta_r_pct": extra.get("delta_r_pct"),
                "r_A_over_r_Hf": extra.get("r_A_over_r_Hf"),
                "gamma_M": extra.get("gamma_M"),
                "in_fan_box": extra.get("in_fan_box"),
                "holdout": extra.get("holdout"),
                "queue_rank": extra.get("queue_rank"),
                "cell_name": name,
                "cif_init": str(cif_path.relative_to(ROOT)).replace("\\", "/"),
                **{k: v for k, v in inf.items() if k != "cation_counts"},
                "cation_counts": json.dumps(inf["cation_counts"], sort_keys=True),
            }
            row["_structure"] = st
            built.append(row)
            print(
                f"{name}: {row['n_cations']} cat + {row['n_oxygen']} O "
                f"({row['n_atoms']} atoms, {row['decoration']}, "
                f"O/M={row['o_per_cation']:.3f})",
                flush=True,
            )

    import pandas as pd

    struct_df = pd.DataFrame([{k: v for k, v in r.items() if k != "_structure"} for r in built])
    struct_df.to_csv(out / "sqs_structures.csv", index=False)

    if args.cifs_only:
        print(f"Wrote {out / 'sqs_structures.csv'} ({len(struct_df)} cells)")
        return

    device = resolve_device(args.device)
    print(f"Loading MACE medium-mpa-0 on {device} ...", flush=True)
    dtype = "float32" if args.no_relax else "float64"
    calc = get_mace(device, args.model_path, dtype=dtype)
    relax = not args.no_relax
    scored = []
    for row in built:
        key = cache_key(row["fiber"], row["kind"], relax)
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

    by = {(r["fiber"], r["kind"]): r for r in scored}
    rows_out = []
    for fiber in jobs:
        name = fiber["name"]
        extra = fiber.get("extra") or {}
        frow = by.get((name, "fluorite"), {})
        prow = by.get((name, "pyrochlore"), {})
        e_f = frow.get("e_per_cation_eV")
        e_p = prow.get("e_per_cation_eV")
        dE = None if e_f is None or e_p is None else 1000.0 * (e_f - e_p)
        rows_out.append(
            {
                "fiber": name,
                "formula": fiber["formula"],
                "has_Yb": int("Yb" in fiber["A"]),
                "queue_rank": extra.get("queue_rank"),
                "holdout": extra.get("holdout"),
                "r_A_over_r_Hf": extra.get("r_A_over_r_Hf"),
                "delta_r_pct": extra.get("delta_r_pct"),
                "gamma_M": extra.get("gamma_M"),
                "in_fan_box": extra.get("in_fan_box"),
                "subramanian_P": extra.get("subramanian_P"),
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
        if dE is not None:
            print(
                f"{fiber['formula']}: ΔE(F−P) = {dE:+.1f} meV/cation"
                + (
                    f"  δr={float(extra['delta_r_pct']):.2f}%"
                    if extra.get("delta_r_pct") is not None
                    and extra.get("delta_r_pct") == extra.get("delta_r_pct")
                    else ""
                ),
                flush=True,
            )

    pd.DataFrame(rows_out).to_csv(out / "ranked_pyro_vs_fluorite.csv", index=False)
    summary = {
        "pipeline": "a2b2o7_hafnate",
        "n_queue": len(jobs),
        "delta_O": DELTA,
        "o_per_cation": 1.75,
        "n_done": sum(1 for r in rows_out if r["dE_F_minus_P_meV"] is not None),
        "n_pyrochlore_lower": sum(1 for r in rows_out if r["pyrochlore_lower"]),
        "note": "Standalone A2B2O7 pyrochlore vs fluorite. Not the fluorite HEO Ce-lock screen.",
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Wrote {out / 'ranked_pyro_vs_fluorite.csv'}", flush=True)


if __name__ == "__main__":
    main()
