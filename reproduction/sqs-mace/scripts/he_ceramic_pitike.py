"""Pitike 成对焓门：目标萤石格子上的二元混合+转焓，再合成 μ、σ。

阅读顺序
--------
1. 池子默认 CN=8 可评价的 13 个阳离子（骨架 ZrHfCe + Y + 9 RE）。每个金属：萤石 AO₂ 端元（不按 JSON 价抽氧）+ MP GS。
   Nb 不进枚举池；Mo/W 无 CN=8 半径，不进本表。已有 ``energies.json`` 命中则跳过，新对写进同一份 ``pair_dH.json``。
2. 每一对：等摩尔二元萤石 SQS，默认 δ=0（满氧 AO₂）。
3. ``dH_mix`` = Φ_二元 − ½Φ_i^萤石 − ½Φ_j^萤石（氧含量相同，μ_O 消掉）。
4. ``dH_pair`` = Φ_二元 − ½Φ_i^GS − ½Φ_j^GS（混合+转焓；RE 的 AO₂ vs A₂O₃ 用氧库）。
5. 默认 μ_O = ½ E(O₂)（MACE，0 K 分子，不是 pO₂）。可用 ``--mu-O`` 覆盖。
6. ``he_ceramic_screen.py`` 记录 ``dH_mix`` 的 μ，不拿它做经验阈值；XRD 单相不定盒。

口径
----
- 不是 G(T)、不是凸包。含 Yb 的对会算，但 MACE 偏置使那些点不能当定量焓。
- 成分名次仍是 ``radius_SD_A``。

    python scripts/he_ceramic_pitike.py --cifs-only
    python scripts/he_ceramic_pitike.py
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
from pymatgen.core import Lattice, Structure
from pymatgen.io.cif import CifWriter

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from he_ceramic_compete_sqs import (  # noqa: E402
    apply_delta_fluorite,
    build_fluorite_host,
    stable_seed,
)
from he_ceramic_fluorite_sqs import (  # noqa: E402
    get_mace,
    load_endmember_index,
    resolve_device,
    resolve_endmember,
    slug,
    structure_energy,
)
from he_ceramic_screen import (  # noqa: E402
    DEFAULT_DATA,
    DEFAULT_PITIKE,
    FLUORITE_FORMERS,
    PITIKE_KEY,
    T_SINTER_K,
    calibrated_pitike_box,
    load_data,
    pair_key,
    pitike_kT_box,
)

DEFAULT_OUT = ROOT / "outputs" / "he_ceramic_screen" / "pitike"
DEFAULT_INDEX = ROOT / "data" / "he_ceramic" / "mp_endmembers" / "index.json"
DEFAULT_POOL = FLUORITE_FORMERS + (
    "Y",
    "La",
    "Sm",
    "Gd",
    "Dy",
    "Ho",
    "Er",
    "Tm",
    "Yb",
    "Lu",
)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=DEFAULT_DATA)
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument("--json-out", type=Path, default=DEFAULT_PITIKE)
    p.add_argument(
        "--pool",
        type=str,
        default=",".join(DEFAULT_POOL),
        help="Comma-separated cations.",
    )
    p.add_argument("--cn", type=int, default=8, choices=(6, 8))
    p.add_argument("--delta", type=float, default=0.0, help="Vacancy fraction vs AO2.")
    p.add_argument("--sqs-trials", type=int, default=400)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--cifs-only", action="store_true")
    p.add_argument("--no-relax", action="store_true")
    p.add_argument("--fmax", type=float, default=0.05)
    p.add_argument("--max-steps", type=int, default=80)
    p.add_argument("--device", type=str, default="auto", choices=("auto", "cuda", "cpu"))
    p.add_argument("--model-path", type=Path, default=None)
    p.add_argument(
        "--endmember-index",
        type=Path,
        default=DEFAULT_INDEX if DEFAULT_INDEX.is_file() else None,
    )
    p.add_argument(
        "--mu-O",
        type=float,
        default=None,
        dest="mu_O",
        help="Oxygen chemical potential eV/atom. Default: 0.5 E(O2) from MACE.",
    )
    return p.parse_args()


def resolve_out(path: Path) -> Path:
    p = Path(path)
    return p.resolve() if p.is_absolute() else (ROOT / p).resolve()


def o2_molecule(box: float = 12.0, bond: float = 1.21) -> Structure:
    a = box
    return Structure(
        Lattice.cubic(a),
        ["O", "O"],
        [[0.25, 0.25, 0.25], [0.25 + bond / a, 0.25, 0.25]],
    )


def counts_and_o(structure: Structure) -> tuple[int, int, float]:
    n_cat = sum(1 for s in structure if s.specie.symbol != "O")
    n_ox = sum(1 for s in structure if s.specie.symbol == "O")
    o_per = n_ox / n_cat if n_cat else 0.0
    return n_cat, n_ox, o_per


def phi_per_cation(energy_eV: float, n_cat: int, o_per: float, mu_O: float) -> float:
    return energy_eV / n_cat - o_per * mu_O


def build_binary(
    metals: tuple[str, str],
    props: dict,
    cn: int,
    delta: float,
    seed: int,
    n_trials: int,
) -> tuple[Structure, dict]:
    rng = np.random.default_rng(stable_seed(seed, *metals, "pitike-sqs"))
    host, info = build_fluorite_host(metals, props, cn, rng, n_trials)
    rng_d = np.random.default_rng(stable_seed(seed, *metals, f"d{delta:.4f}"))
    return apply_delta_fluorite(host, info, delta, rng_d)


def build_fluorite_endmember(
    metal: str,
    props: dict,
    cn: int,
    delta: float,
    seed: int,
    n_trials: int,
) -> tuple[Structure, dict]:
    rng = np.random.default_rng(stable_seed(seed, metal, "pitike-end-sqs"))
    host, info = build_fluorite_host((metal,), props, cn, rng, n_trials)
    rng_d = np.random.default_rng(stable_seed(seed, metal, f"d{delta:.4f}"))
    return apply_delta_fluorite(host, info, delta, rng_d)


def main() -> None:
    try:
        sys.stdout.reconfigure(line_buffering=True)
        sys.stderr.reconfigure(line_buffering=True)
    except Exception:  # noqa: BLE001
        pass
    os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
    args = parse_args()
    data = load_data(args.data)
    props = data["elements"]
    experimental = data.get("experimental", {})
    pool = [e.strip() for e in args.pool.split(",") if e.strip()]
    missing = [e for e in pool if e not in props]
    if missing:
        raise SystemExit(f"Unknown elements: {missing}")

    out = resolve_out(args.out)
    json_out = resolve_out(args.json_out)
    out.mkdir(parents=True, exist_ok=True)
    cif_root = out / "cifs"
    cif_root.mkdir(exist_ok=True)
    em_index = load_endmember_index(args.endmember_index)

    jobs: list[dict] = []

    for metal in pool:
        st_f, info_f = build_fluorite_endmember(
            metal, props, args.cn, args.delta, args.seed, args.sqs_trials
        )
        path_f = cif_root / f"endmember_{metal}_fluorite.cif"
        CifWriter(st_f).write_file(str(path_f))
        n_cat, n_ox, o_per = counts_and_o(st_f)
        jobs.append(
            {
                "kind": "endmember_fluorite",
                "metal": metal,
                "metals": metal,
                "structure": st_f,
                "n_cations": n_cat,
                "n_oxygen": n_ox,
                "o_per_cation": o_per,
                "cif": str(path_f.relative_to(ROOT)).replace("\\", "/"),
                "has_Yb": int(metal == "Yb"),
            }
        )
        st_gs, src = resolve_endmember(
            metal, props, args.cn, em_index, args.endmember_index
        )
        path_g = cif_root / f"endmember_{metal}_gs.cif"
        CifWriter(st_gs).write_file(str(path_g))
        n_cat_g, n_ox_g, o_per_g = counts_and_o(st_gs)
        jobs.append(
            {
                "kind": "endmember_gs",
                "metal": metal,
                "metals": metal,
                "structure": st_gs,
                "n_cations": n_cat_g,
                "n_oxygen": n_ox_g,
                "o_per_cation": o_per_g,
                "gs_source": src,
                "cif": str(path_g.relative_to(ROOT)).replace("\\", "/"),
                "has_Yb": int(metal == "Yb"),
            }
        )
        print(
            f"endmember {metal}: fluorite {n_cat} cat / {o_per:.2f} O; "
            f"GS {n_cat_g} cat / {o_per_g:.2f} O ({src})"
        )

    pair_jobs = []
    for a, b in combinations(pool, 2):
        metals = (a, b)
        st, info = build_binary(
            metals, props, args.cn, args.delta, args.seed, args.sqs_trials
        )
        name = f"{slug(metals)}_fluorite_pair"
        path = cif_root / f"{name}_init.cif"
        CifWriter(st).write_file(str(path))
        n_cat, n_ox, o_per = counts_and_o(st)
        rec = {
            "kind": "pair",
            "metals": "-".join(metals),
            "pair": pair_key(a, b),
            "a": a,
            "b": b,
            "structure": st,
            "n_cations": n_cat,
            "n_oxygen": n_ox,
            "o_per_cation": o_per,
            "delta_O": float(info["delta_O"]),
            "sqs_pair_mismatch": info["sqs_pair_mismatch"],
            "cif": str(path.relative_to(ROOT)).replace("\\", "/"),
            "has_Yb": int("Yb" in metals),
        }
        pair_jobs.append(rec)
        jobs.append(rec)
        print(
            f"pair {a}-{b}: {n_cat} cat + {n_ox} O "
            f"(delta={info['delta_O']:.2f}, mismatch={info['sqs_pair_mismatch']:.2f})"
        )

    o2 = o2_molecule()
    o2_path = cif_root / "O2_molecule.cif"
    CifWriter(o2).write_file(str(o2_path))
    jobs.append(
        {
            "kind": "O2",
            "metals": "O2",
            "structure": o2,
            "n_cations": 0,
            "n_oxygen": 2,
            "o_per_cation": float("nan"),
            "cif": str(o2_path.relative_to(ROOT)).replace("\\", "/"),
            "has_Yb": 0,
        }
    )

    import pandas as pd

    slim = [{k: v for k, v in r.items() if k != "structure"} for r in jobs]
    struct_path = out / "sqs_structures.csv"
    pd.DataFrame(slim).to_csv(struct_path, index=False)
    print(f"Wrote {struct_path} ({len(slim)} cells)")

    if args.cifs_only:
        summary = {
            "n_metals": len(pool),
            "n_pairs": len(pair_jobs),
            "delta_O": args.delta,
            "note": "CIF-only. Run without --cifs-only for MACE pair enthalpies.",
        }
        (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        return

    device = resolve_device(args.device)
    print(f"Loading MACE medium-mpa-0 on {device} ...")
    dtype = "float32" if args.no_relax else "float64"
    calc = get_mace(device, args.model_path, dtype=dtype)
    relax = not args.no_relax

    cache_path = out / "energies.json"
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.is_file() else {}

    def cache_key(row: dict) -> str:
        if row["kind"] == "pair":
            return f"pair|{row['pair']}|d{args.delta:.4f}"
        if row["kind"] == "O2":
            return "O2"
        return f"{row['kind']}|{row['metal']}|d{args.delta:.4f}"

    scored = []
    for row in jobs:
        key = cache_key(row)
        hit = cache.get(key)
        if hit and hit.get("relaxed") == relax:
            row.update(hit)
            scored.append(row)
            continue
        try:
            e, st_r = structure_energy(
                row["structure"], calc, relax, args.fmax, args.max_steps
            )
        except Exception as exc:  # noqa: BLE001
            row["error"] = str(exc)
            scored.append(row)
            print(f"FAILED {key}: {exc}")
            continue
        rel = cif_root / f"{Path(row['cif']).stem}_relaxed.cif"
        CifWriter(st_r).write_file(str(rel))
        payload = {
            "energy_eV": e,
            "relaxed": relax,
            "n_atoms_relaxed": len(st_r),
            "cif_relaxed": str(rel.relative_to(ROOT)).replace("\\", "/"),
        }
        if row["n_cations"]:
            payload["e_per_cation_eV"] = e / row["n_cations"]
        cache[key] = payload
        row.update(payload)
        scored.append(row)
        extra = (
            f"{payload.get('e_per_cation_eV', e):.4f} eV/cat"
            if row["n_cations"]
            else f"{e:.4f} eV"
        )
        print(f"  {key}: {extra}")
        cache_path.write_text(json.dumps(cache, indent=2), encoding="utf-8")

    mu_O = args.mu_O
    mu_src = "cli"
    o2_row = next((r for r in scored if r["kind"] == "O2" and "energy_eV" in r), None)
    if mu_O is None:
        if o2_row is None:
            raise SystemExit("Need --mu-O or a successful O2 MACE energy.")
        mu_O = 0.5 * float(o2_row["energy_eV"])
        mu_src = "0.5 E(O2) MACE 0K"
    print(f"mu_O = {mu_O:.4f} eV/atom ({mu_src})")

    em_phi: dict[str, dict[str, float]] = {}
    for row in scored:
        if row["kind"] not in {"endmember_fluorite", "endmember_gs"}:
            continue
        if "energy_eV" not in row:
            continue
        metal = row["metal"]
        em_phi.setdefault(metal, {})
        tag = "fluorite" if row["kind"] == "endmember_fluorite" else "gs"
        em_phi[metal][tag] = phi_per_cation(
            row["energy_eV"], row["n_cations"], row["o_per_cation"], mu_O
        )
        em_phi[metal][f"o_{tag}"] = row["o_per_cation"]
        em_phi[metal][f"e_{tag}_eV_per_cation"] = row["energy_eV"] / row["n_cations"]

    pairs_out: dict[str, dict] = {}
    pair_rows = []
    for row in scored:
        if row["kind"] != "pair" or "energy_eV" not in row:
            continue
        a, b = row["a"], row["b"]
        if a not in em_phi or b not in em_phi:
            continue
        if "fluorite" not in em_phi[a] or "fluorite" not in em_phi[b]:
            continue
        if "gs" not in em_phi[a] or "gs" not in em_phi[b]:
            continue
        phi_bin = phi_per_cation(
            row["energy_eV"], row["n_cations"], row["o_per_cation"], mu_O
        )
        d_mix = phi_bin - 0.5 * em_phi[a]["fluorite"] - 0.5 * em_phi[b]["fluorite"]
        d_pair = phi_bin - 0.5 * em_phi[a]["gs"] - 0.5 * em_phi[b]["gs"]
        d_tr_a = em_phi[a]["fluorite"] - em_phi[a]["gs"]
        d_tr_b = em_phi[b]["fluorite"] - em_phi[b]["gs"]
        rec = {
            "a": a,
            "b": b,
            "dH_mix_meV_per_cation": 1000.0 * d_mix,
            "dH_pair_meV_per_cation": 1000.0 * d_pair,
            "dH_trans_a_meV_per_cation": 1000.0 * d_tr_a,
            "dH_trans_b_meV_per_cation": 1000.0 * d_tr_b,
            "has_Yb": row["has_Yb"],
            "rank_eligible": bool(row["has_Yb"] == 0),
            "delta_O": row.get("delta_O", args.delta),
            "cif": row.get("cif"),
        }
        pairs_out[row["pair"]] = rec
        pair_rows.append({"pair": row["pair"], **rec})
        print(
            f"  {a}-{b}: mix {rec['dH_mix_meV_per_cation']:.1f}  "
            f"pair {rec['dH_pair_meV_per_cation']:.1f} meV/cat"
        )

    if json_out.is_file():
        old = json.loads(json_out.read_text(encoding="utf-8"))
        old_em = dict(old.get("endmembers") or {})
        old_pairs = dict(old.get("pairs") or {})
        old_em.update(em_phi)
        old_pairs.update(pairs_out)
        em_phi, pairs_out = old_em, old_pairs
        old_pool = [str(x) for x in (old.get("meta") or {}).get("pool") or []]
        pool = list(dict.fromkeys(old_pool + pool))

    box = calibrated_pitike_box(experimental, pairs_out, PITIKE_KEY)
    kt_mu, _kt_sig = pitike_kT_box(T_SINTER_K)
    payload = {
        "meta": {
            "delta_O": args.delta,
            "mu_O_eV": mu_O,
            "mu_O_source": mu_src,
            "key": PITIKE_KEY,
            "pool": pool,
            "relaxed": relax,
            "gate_T_K": T_SINTER_K,
            "gate_mu_hi_meV": kt_mu,
            "diagnostic_xrd_mu_hi_meV": None if box is None else box[0],
            "diagnostic_xrd_sigma_hi_meV": None if box is None else box[1],
            "box_mu_hi_meV": kt_mu,
            "box_sigma_hi_meV": None,
            "note": (
                "dH_mix = Phi(binary fluorite) - 0.5 Phi(i fluorite) - 0.5 Phi(j fluorite). "
                "mu_mix is recorded and is not a screen. XRD singles do not set the box. "
                "dH_pair includes GS to fluorite transformation and is diagnostic."
            ),
        },
        "endmembers": em_phi,
        "pairs": pairs_out,
    }
    json_out.parent.mkdir(parents=True, exist_ok=True)
    json_out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Wrote {json_out} ({len(pairs_out)} pairs)")
    print(f"Mix gate: mu_mix<={kt_mu:.1f} meV/cat (kT at {T_SINTER_K:.0f} K)")
    if box is not None:
        print(
            f"XRD-single diagnostic (not used in gate): "
            f"mu<={box[0]:.1f}  sigma<={box[1]:.1f} meV/cat"
        )

    if pair_rows:
        pd.DataFrame(pair_rows).sort_values("dH_pair_meV_per_cation").to_csv(
            out / "pairs.csv", index=False
        )
    (out / "summary.json").write_text(
        json.dumps(payload["meta"], indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
