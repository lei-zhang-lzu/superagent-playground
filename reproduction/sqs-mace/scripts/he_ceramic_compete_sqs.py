"""同一阳离子配方上，萤石 vs C 型的 E(δ) 网格（氧诊断，不是成分门）。

目标是萤石。0 K 下「整胞变成 C 型」不是筛成分的问题；队首该问的是
δ=0.20 无序萤石会不会有序成烧绿石/δ 相、会不会拆成萤石固溶 + C 型 RE₂O₃，
见 ``he_ceramic_order_unmix.py``。

阅读顺序
--------
1. 阳离子由盆地队列锁定；**氧含量 δ 是网格变量**，不用 JSON 价态抽氧。
2. 每个原型只做一次阳离子 SQS，再按 δ 改氧：萤石从满 AO₂ 抽空位，C 型在
   Ia-3 的 16c 空位上补氧（δ=0.5 为标准 RE₂O₃ 氧，δ=0 为满氧）。
3. 比较量是同一 δ 下每阳离子总能量差，**不是**两边 E_mix 相减。
4. 含 Yb 的点照算，但 ``rank_eligible=False``（MACE ε_Yb 偏置）。

口径
----
- δ 相对 AO₂：空位数 / 阳离子数。O/M = 2−δ。不是半径 δᵣ。
- 不是 G(T)、不是凸包、**不进** ``pass_gate``。可选 ``--mu-O`` 才写 Φ = E − N_O μ_O。
- 成分表 ``RANK_COL`` 仍是 ``radius_SD_A``；本脚本只给队列出能量曲线。
- 纯稀土 RE₂O₃ 对照仍用 ``he_ceramic_ctype_sqs.py``。
- 这是氧网格诊断：同一 O/M 上萤石 vs C 型。有序装饰（烧绿石样 / δ 样）只在
  δ=0.20 定义得干净，不要把那些装饰从 δ=0 扫到 1。
- 弛豫走全胞（``hydrostatic_strain=False``）。旧静水压表不能和本表混比。

    python scripts/he_ceramic_compete_sqs.py --cifs-only
    python scripts/he_ceramic_compete_sqs.py
    python scripts/he_ceramic_compete_sqs.py --formulas Zr-Hf-Ce-Y-Sm --deltas 0.5,0.2,0.0
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from pymatgen.core import Lattice, Structure
from pymatgen.core.periodic_table import DummySpecies
from pymatgen.io.cif import CifWriter

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from he_ceramic_ctype_sqs import ctype_supercell  # noqa: E402
from he_ceramic_fluorite_sqs import (  # noqa: E402
    DEFAULT_QUEUE,
    cation_bonds_from_structure,
    farthest_vacancies,
    fluorite_conventional,
    get_mace,
    load_queue,
    pair_mismatch,
    parse_metals_token,
    resolve_device,
    sample_sqs_labels,
    slug,
    structure_energy,
    supercell_dims,
    vegard_a,
)
from he_ceramic_mp_endmembers import (  # noqa: E402
    A_Y2O3,
    R_O_CN6,
    R_Y_CN6,
    c_type_re2o3,
)
from he_ceramic_screen import DEFAULT_DATA, load_data  # noqa: E402

DEFAULT_OUT = ROOT / "outputs" / "he_ceramic_screen" / "compete_sqs"
DEFAULT_DELTAS = (0.50, 0.40, 0.30, 0.25, 0.20, 0.00)
CELL_RELAX_TAG = "fullcell"
X_SP = DummySpecies("X")


FLUORITE_HOST = ("Zr", "Hf", "Ce")


def n_fluorite_formers(metals: str | tuple[str, ...]) -> int:
    """Count Zr/Hf/Ce in a metals key. Not a composition gate."""
    parts = metals.split("-") if isinstance(metals, str) else metals
    return sum(1 for m in parts if m in FLUORITE_HOST)


def charge_compensating_delta(n: int, n_f: int | None = None) -> float:
    """δ = ½ x_{+3} = ½ (n − n_F)/n. Zr/Hf/Ce as +4, remaining RE as +3.

    n_F=3, n=5 → 0.20; n_F=2, n=5 → 0.30. Default n_F=3 keeps old ZrHfCe+RE calls.
    """
    if n < 1:
        raise ValueError(f"n={n} too small")
    nf = 3 if n_f is None else int(n_f)
    n_plus3 = n - nf
    if n_plus3 < 0:
        raise ValueError(f"n_F={nf} exceeds n={n}")
    return 0.5 * n_plus3 / float(n)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=DEFAULT_DATA)
    p.add_argument("--queue", type=Path, default=DEFAULT_QUEUE)
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument("--formulas", type=str, default="")
    p.add_argument(
        "--deltas",
        type=str,
        default=",".join(str(x) for x in DEFAULT_DELTAS),
        help="delta relative to AO2, comma-separated.",
    )
    p.add_argument(
        "--prototypes",
        type=str,
        default="fluorite,ctype",
        help="Comma-separated: fluorite, ctype.",
    )
    p.add_argument("--cn", type=int, default=8, choices=(6, 8))
    p.add_argument("--sqs-trials", type=int, default=400)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--cifs-only", action="store_true")
    p.add_argument("--no-relax", action="store_true")
    p.add_argument("--fmax", type=float, default=0.05)
    p.add_argument("--max-steps", type=int, default=80)
    p.add_argument("--device", type=str, default="auto", choices=("auto", "cuda", "cpu"))
    p.add_argument("--model-path", type=Path, default=None)
    p.add_argument(
        "--mu-O",
        type=float,
        default=None,
        dest="mu_O",
        help="Oxygen chemical potential in eV/atom. If set, also write Phi=E-N_O*mu_O.",
    )
    return p.parse_args()


def parse_floats(text: str) -> tuple[float, ...]:
    return tuple(float(x.strip()) for x in text.split(",") if x.strip())


def stable_seed(seed: int, *parts: str) -> int:
    raw = hashlib.sha256(f"{seed}|{'|'.join(parts)}".encode()).digest()
    return int.from_bytes(raw[:8], "little") % (2**32)


def vegard_a_ctype_hefo(metals: tuple[str, ...], props: dict) -> float:
    radii = []
    for m in metals:
        r = props[m].get("radius_cn6_A")
        if r is None:
            r = props[m].get("radius_cn8_A")
        if r is None:
            raise ValueError(f"{m} has no CN=6/8 radius for C-type Vegard")
        radii.append(float(r))
    r_bar = float(np.mean(radii))
    return A_Y2O3 * (r_bar + R_O_CN6) / (R_Y_CN6 + R_O_CN6)


def n_vac_for_delta(n_cat: int, delta: float) -> int:
    n_vac = int(round(n_cat * float(delta)))
    if n_vac < 0 or n_vac > 2 * n_cat:
        raise ValueError(f"delta={delta} gives n_vac={n_vac} for n_cat={n_cat}")
    return n_vac


def site_symbol(site) -> str:
    sp = site.specie
    if getattr(sp, "symbol", None) == "X" or isinstance(sp, DummySpecies):
        return "X"
    return sp.symbol


def drop_sites(structure: Structure, drop: set[int]) -> Structure:
    keep = [i for i in range(len(structure)) if i not in drop]
    return Structure(
        structure.lattice,
        [site_symbol(structure[i]) for i in keep],
        [structure[i].frac_coords for i in keep],
    )


def cart_of(structure: Structure, indices: list[int]) -> np.ndarray:
    return np.array([structure[i].coords for i in indices], dtype=float)


def ctype_with_16c_placeholders(a: float, cation: str) -> Structure:
    """Conventional Ia-3: 32 cations + 48 O + 16 dummy 16c sites (fluorite O vacancies)."""
    host = c_type_re2o3(cation, a)
    vac = Structure.from_spacegroup(
        206,
        Lattice.cubic(a),
        [X_SP],
        [[0.125, 0.125, 0.125]],
    )
    if len(vac) != 16:
        raise RuntimeError(f"Ia-3 16c should be 16 sites, got {len(vac)}")
    species = [site_symbol(s) for s in host] + ["X"] * len(vac)
    coords = [s.frac_coords for s in host] + [s.frac_coords for s in vac]
    return Structure(host.lattice, species, coords)


def build_fluorite_host(
    metals: tuple[str, ...],
    props: dict,
    cn: int,
    rng: np.random.Generator,
    n_trials: int,
) -> tuple[Structure, dict]:
    """Full AO2 SQS. Vacancies applied later; cation labels stay fixed across delta."""
    a = vegard_a(metals, props, cn)
    nx, ny, nz = supercell_dims(len(metals))
    proto = fluorite_conventional(a, metals[0])
    proto.make_supercell([nx, ny, nz])
    cat_idx = [i for i, site in enumerate(proto) if site.specie.symbol != "O"]
    ox_idx = [i for i, site in enumerate(proto) if site.specie.symbol == "O"]
    n_cat = len(cat_idx)
    pairs = cation_bonds_from_structure(proto, cat_idx)
    labels = sample_sqs_labels(metals, n_cat, pairs, rng, n_trials)
    species = [site.specie.symbol for site in proto]
    for i, lab in zip(cat_idx, labels):
        species[i] = lab
    structure = Structure(
        proto.lattice,
        species,
        [proto[i].frac_coords for i in range(len(proto))],
    )
    info = {
        "prototype": "fluorite",
        "a_init_A": a,
        "cell": "conventional",
        "supercell": [nx, ny, nz],
        "n_cations": n_cat,
        "n_oxygen_full": len(ox_idx),
        "sqs_pair_mismatch": pair_mismatch(labels, pairs, metals),
        "cation_counts": {m: labels.count(m) for m in metals},
        "_ox_idx": ox_idx,
    }
    return structure, info


def apply_delta_fluorite(
    host: Structure,
    info: dict,
    delta: float,
    rng: np.random.Generator,
) -> tuple[Structure, dict]:
    n_cat = int(info["n_cations"])
    ox_idx = list(info["_ox_idx"])
    n_vac = n_vac_for_delta(n_cat, delta)
    vac_local = farthest_vacancies(cart_of(host, ox_idx), n_vac, rng)
    drop = {ox_idx[i] for i in vac_local}
    structure = drop_sites(host, drop)
    n_ox = n_cat * 2 - n_vac
    out = {
        k: v
        for k, v in info.items()
        if not str(k).startswith("_")
    }
    out.update(
        {
            "delta_O_requested": float(delta),
            "delta_O": n_vac / n_cat if n_cat else 0.0,
            "o_per_cation": n_ox / n_cat if n_cat else 0.0,
            "n_oxygen": n_ox,
            "n_vacancy": n_vac,
            "n_atoms": len(structure),
        }
    )
    return structure, out


def build_ctype_host(
    metals: tuple[str, ...],
    props: dict,
    rng: np.random.Generator,
    n_trials: int,
) -> tuple[Structure, dict]:
    """C-type cation SQS + 16c placeholders. Zr/Hf/Ce allowed. Oxygen filled later."""
    a = vegard_a_ctype_hefo(metals, props)
    kind, dims, _ = ctype_supercell(len(metals))
    proto = ctype_with_16c_placeholders(a, metals[0])
    if kind == "primitive":
        proto = proto.get_primitive_structure()
    if dims != (1, 1, 1):
        proto.make_supercell(list(dims))
    cat_idx = [i for i, site in enumerate(proto) if site_symbol(site) not in {"O", "X"}]
    ox_idx = [i for i, site in enumerate(proto) if site_symbol(site) == "O"]
    x_idx = [i for i, site in enumerate(proto) if site_symbol(site) == "X"]
    n_cat = len(cat_idx)
    if not x_idx:
        raise RuntimeError("C-type host lost 16c placeholder sites")
    if n_cat * 2 != len(ox_idx) + len(x_idx):
        raise RuntimeError(
            f"C-type O+X={len(ox_idx)+len(x_idx)} != 2*n_cat={2*n_cat}"
        )
    pairs = cation_bonds_from_structure(proto, cat_idx)
    labels = sample_sqs_labels(metals, n_cat, pairs, rng, n_trials)
    species = [site_symbol(site) for site in proto]
    for i, lab in zip(cat_idx, labels):
        species[i] = lab
    structure = Structure(
        proto.lattice,
        species,
        [proto[i].frac_coords for i in range(len(proto))],
    )
    info = {
        "prototype": "ctype",
        "a_init_A": a,
        "cell": kind,
        "supercell": list(dims),
        "n_cations": n_cat,
        "n_oxygen_full": n_cat * 2,
        "n_oxygen_ctype_base": len(ox_idx),
        "sqs_pair_mismatch": pair_mismatch(labels, pairs, metals),
        "cation_counts": {m: labels.count(m) for m in metals},
        "_ox_idx": ox_idx,
        "_x_idx": x_idx,
    }
    return structure, info


def apply_delta_ctype(
    host: Structure,
    info: dict,
    delta: float,
    rng: np.random.Generator,
) -> tuple[Structure, dict]:
    n_cat = int(info["n_cations"])
    ox_idx = list(info["_ox_idx"])
    x_idx = list(info["_x_idx"])
    n_vac = n_vac_for_delta(n_cat, delta)
    n_ox_target = n_cat * 2 - n_vac
    n_base = len(ox_idx)
    n_fill = n_ox_target - n_base
    species = [site_symbol(site) for site in host]
    drop: set[int] = set()
    if n_fill >= 0:
        if n_fill > len(x_idx):
            raise ValueError(
                f"Need {n_fill} extra O but only {len(x_idx)} 16c sites"
            )
        fill_local = farthest_vacancies(cart_of(host, x_idx), n_fill, rng)
        fill = {x_idx[i] for i in fill_local}
        for i in fill:
            species[i] = "O"
        drop = set(x_idx) - fill
    else:
        n_remove = -n_fill
        rem_local = farthest_vacancies(cart_of(host, ox_idx), n_remove, rng)
        drop = {ox_idx[i] for i in rem_local} | set(x_idx)
    keep = [i for i in range(len(host)) if i not in drop]
    structure = Structure(
        host.lattice,
        [species[i] for i in keep],
        [host[i].frac_coords for i in keep],
    )
    if any(site_symbol(s) == "X" for s in structure):
        raise RuntimeError("Dummy 16c sites leaked into the compete cell")
    n_ox = sum(1 for s in structure if s.specie.symbol == "O")
    if n_ox != n_ox_target:
        raise RuntimeError(f"Expected {n_ox_target} O, got {n_ox}")
    out = {k: v for k, v in info.items() if not str(k).startswith("_")}
    out.update(
        {
            "delta_O_requested": float(delta),
            "delta_O": n_vac / n_cat if n_cat else 0.0,
            "o_per_cation": n_ox / n_cat if n_cat else 0.0,
            "n_oxygen": n_ox,
            "n_vacancy": n_vac,
            "n_atoms": len(structure),
        }
    )
    return structure, out


def enumerate_cells(
    rec: dict,
    props: dict,
    prototypes: tuple[str, ...],
    deltas: tuple[float, ...],
    cn: int,
    seed: int,
    n_trials: int,
) -> list[tuple[tuple[str, ...], Structure, dict]]:
    metals = parse_metals_token(str(rec["metals"]))
    has_yb = int("Yb" in metals)
    rows: list[tuple[tuple[str, ...], Structure, dict]] = []
    hosts: dict[str, tuple[Structure, dict]] = {}
    if "fluorite" in prototypes:
        rng = np.random.default_rng(stable_seed(seed, *metals, "fluorite-sqs"))
        hosts["fluorite"] = build_fluorite_host(metals, props, cn, rng, n_trials)
    if "ctype" in prototypes:
        rng = np.random.default_rng(stable_seed(seed, *metals, "ctype-sqs"))
        hosts["ctype"] = build_ctype_host(metals, props, rng, n_trials)

    carry_keys = (
        "queue_rank",
        "role",
        "exp_label",
        "in_basin",
        "radius_SD_A",
        "rank",
    )
    carried = {k: rec[k] for k in carry_keys if k in rec}
    for proto in prototypes:
        host, base = hosts[proto]
        apply = apply_delta_fluorite if proto == "fluorite" else apply_delta_ctype
        for delta in deltas:
            rng = np.random.default_rng(
                stable_seed(seed, *metals, proto, f"d{delta:.4f}")
            )
            structure, info = apply(host, base, delta, rng)
            dtag = f"{info['delta_O']:.2f}".replace(".", "p")
            name = f"{slug(metals)}_{proto}_d{dtag}"
            row = {
                **carried,
                "formula": rec.get("formula") or "(" + "".join(metals) + ")O2-d",
                "metals": "-".join(metals),
                "n": len(metals),
                **info,
                "has_Yb": has_yb,
                "rank_eligible": bool(has_yb == 0),
                "cell_name": name,
            }
            rows.append((metals, structure, row))
    return rows


def pivot_delta_e(df, mu_O: float | None) -> "pd.DataFrame":
    import pandas as pd

    need = {"formula", "metals", "prototype", "delta_O", "e_per_cation_eV"}
    if not need.issubset(df.columns) or df["e_per_cation_eV"].isna().all():
        return pd.DataFrame()
    work = df.dropna(subset=["e_per_cation_eV"]).copy()
    work["delta_key"] = work["delta_O"].round(6)
    rows = []
    for (formula, metals, delta), sub in work.groupby(
        ["formula", "metals", "delta_key"], sort=False
    ):
        by_p = {str(r["prototype"]): r for _, r in sub.iterrows()}
        if "fluorite" not in by_p or "ctype" not in by_p:
            continue
        e_f = float(by_p["fluorite"]["e_per_cation_eV"])
        e_c = float(by_p["ctype"]["e_per_cation_eV"])
        d_e = 1000.0 * (e_f - e_c)
        rec = {
            "formula": formula,
            "metals": metals,
            "delta_O": float(delta),
            "e_fluorite_eV_per_cation": e_f,
            "e_ctype_eV_per_cation": e_c,
            "deltaE_F_minus_C_meV_per_cation": d_e,
            "winner": "fluorite" if d_e < 0 else ("ctype" if d_e > 0 else "tie"),
            "has_Yb": int(by_p["fluorite"]["has_Yb"]),
            "rank_eligible": bool(by_p["fluorite"]["rank_eligible"]),
        }
        if mu_O is not None:
            o_f = float(by_p["fluorite"]["o_per_cation"])
            o_c = float(by_p["ctype"]["o_per_cation"])
            phi_f = e_f - o_f * mu_O
            phi_c = e_c - o_c * mu_O
            d_phi = 1000.0 * (phi_f - phi_c)
            rec.update(
                {
                    "mu_O_eV": mu_O,
                    "Phi_fluorite_eV_per_cation": phi_f,
                    "Phi_ctype_eV_per_cation": phi_c,
                    "deltaPhi_F_minus_C_meV_per_cation": d_phi,
                    "winner_Phi": (
                        "fluorite" if d_phi < 0 else ("ctype" if d_phi > 0 else "tie")
                    ),
                }
            )
        rows.append(rec)
    if not rows:
        return pd.DataFrame()
    out = pd.DataFrame(rows)
    out = out.sort_values(
        ["rank_eligible", "delta_O", "deltaE_F_minus_C_meV_per_cation"],
        ascending=[False, True, True],
        kind="mergesort",
    ).reset_index(drop=True)
    return out


def cache_key(row: dict, relax: bool) -> str:
    return (
        f"{row['cell_name']}|d{float(row['delta_O']):.4f}"
        f"|relax={int(relax)}|{CELL_RELAX_TAG}"
    )


def write_energy_tables(out: Path, scored: list[dict], mu_O: float | None) -> None:
    import pandas as pd

    df = pd.DataFrame(scored)
    long_path = out / "energies_long.csv"
    df.to_csv(long_path, index=False)
    cmp = pivot_delta_e(df, mu_O)
    if not cmp.empty:
        cmp.to_csv(out / "deltaE_vs_delta.csv", index=False)


def main() -> None:
    try:
        sys.stdout.reconfigure(line_buffering=True)
        sys.stderr.reconfigure(line_buffering=True)
    except Exception:  # noqa: BLE001
        pass
    args = parse_args()
    prototypes = tuple(x.strip() for x in args.prototypes.split(",") if x.strip())
    bad = [p for p in prototypes if p not in {"fluorite", "ctype"}]
    if bad:
        raise SystemExit(f"Unknown prototypes: {bad}")
    deltas = parse_floats(args.deltas)
    if not deltas:
        raise SystemExit("Empty --deltas")

    data = load_data(args.data)
    props = data["elements"]
    rows_in = load_queue(args)
    out = Path(args.out)
    out = out.resolve() if out.is_absolute() else (ROOT / out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    cif_root = out / "cifs"
    cif_root.mkdir(exist_ok=True)

    built: list[tuple[tuple[str, ...], Structure, dict]] = []
    for rec in rows_in:
        batch = enumerate_cells(
            rec,
            props,
            prototypes,
            deltas,
            args.cn,
            args.seed,
            args.sqs_trials,
        )
        for metals, structure, row in batch:
            cif_path = cif_root / f"{row['cell_name']}_init.cif"
            CifWriter(structure).write_file(str(cif_path))
            row["cif_init"] = str(cif_path.relative_to(ROOT)).replace("\\", "/")
            built.append((metals, structure, row))
            print(
                f"{row['cell_name']}: {row['n_cations']} cat + {row['n_oxygen']} O "
                f"(delta={row['delta_O']:.2f}, {row['n_atoms']} atoms, "
                f"mismatch={row['sqs_pair_mismatch']:.2f})"
            )
            if row["n_atoms"] >= 150:
                print(f"  warning: {row['n_atoms']} atoms; MACE relax will be slow.")

    import pandas as pd

    struct_df = pd.DataFrame([r for _, _, r in built])
    struct_path = out / "sqs_structures.csv"
    struct_df.to_csv(struct_path, index=False)
    print(f"Wrote {struct_path} ({len(struct_df)} cells)")

    if args.cifs_only:
        summary = {
            "n_formulas": int(struct_df["metals"].nunique()) if len(struct_df) else 0,
            "n_cells": int(len(struct_df)),
            "prototypes": list(prototypes),
            "deltas": list(deltas),
            "note": (
                "CIF-only. Oxygen grid is independent of JSON valence. "
                "Run without --cifs-only for MACE E(delta)."
            ),
        }
        (out / "summary.json").write_text(
            json.dumps(summary, indent=2), encoding="utf-8"
        )
        return

    device = resolve_device(args.device)
    print(f"Loading MACE medium-mpa-0 on {device} ...")
    dtype = "float32" if args.no_relax else "float64"
    calc = get_mace(device, args.model_path, dtype=dtype)
    relax = not args.no_relax

    cache_path = out / "energies.json"
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.is_file() else {}

    scored = []
    n_hit = 0
    for metals, structure, row in built:
        key = cache_key(row, relax)
        hit = cache.get(key)
        if hit and hit.get("relaxed") == relax and "energy_eV" in hit:
            row.update(hit)
            scored.append(row)
            n_hit += 1
            print(
                f"  cache {row['cell_name']}: "
                f"{1000.0 * row['e_per_cation_eV']:.1f} meV/cation"
            )
            continue
        try:
            e, st_r = structure_energy(
                structure, calc, relax, args.fmax, args.max_steps
            )
        except Exception as exc:  # noqa: BLE001
            row["error"] = str(exc)
            scored.append(row)
            print(f"FAILED {row['cell_name']}: {exc}")
            write_energy_tables(out, scored, args.mu_O)
            continue
        n_cat = int(row["n_cations"])
        n_at = len(st_r)
        n_ox = int(row["n_oxygen"])
        rel_path = cif_root / f"{row['cell_name']}_relaxed.cif"
        CifWriter(st_r).write_file(str(rel_path))
        e_cat = e / n_cat
        payload = {
            "energy_eV": e,
            "e_per_cation_eV": e_cat,
            "e_per_atom_eV": e / n_at,
            "relaxed": relax,
            "n_atoms_relaxed": n_at,
            "cif_relaxed": str(rel_path.relative_to(ROOT)).replace("\\", "/"),
        }
        if args.mu_O is not None:
            payload["mu_O_eV"] = args.mu_O
            payload["Phi_eV_per_cation"] = e_cat - (n_ox / n_cat) * args.mu_O
        cache[key] = payload
        row.update(payload)
        scored.append(row)
        print(
            f"  {row['cell_name']}: {1000.0 * e_cat:.1f} meV/cation "
            f"({n_at} atoms)  [{len(cache)}/{len(built)} cached]"
        )
        cache_path.write_text(json.dumps(cache, indent=2), encoding="utf-8")
        write_energy_tables(out, scored, args.mu_O)

    if n_hit:
        print(f"Reused {n_hit} cached energies from {cache_path}")
    write_energy_tables(out, scored, args.mu_O)
    df = pd.DataFrame(scored)
    long_path = out / "energies_long.csv"
    print(f"Wrote {long_path}")

    cmp = pivot_delta_e(df, args.mu_O)
    cmp_path = out / "deltaE_vs_delta.csv"
    if not cmp.empty:
        cmp.to_csv(cmp_path, index=False)
        print(f"Wrote {cmp_path}")
        show = cmp[cmp["rank_eligible"]] if "rank_eligible" in cmp.columns else cmp
        print("deltaE (fluorite minus C-type, meV/cation); negative => fluorite lower:")
        cols = [
            c
            for c in (
                "formula",
                "delta_O",
                "deltaE_F_minus_C_meV_per_cation",
                "winner",
                "rank_eligible",
            )
            if c in show.columns
        ]
        if not show.empty:
            print(show[cols].to_string(index=False))
    else:
        print("No paired fluorite/ctype energies to subtract.")

    summary = {
        "n_formulas": int(df["metals"].nunique()) if len(df) else 0,
        "n_cells": int(len(df)),
        "n_failed": int(df["error"].notna().sum()) if "error" in df.columns else 0,
        "prototypes": list(prototypes),
        "deltas": list(deltas),
        "relaxed": relax,
        "cell_relax": CELL_RELAX_TAG,
        "mu_O_eV": args.mu_O,
        "rank_col_unchanged": "radius_SD_A",
        "not_a_gate": True,
        "note": (
            "Oxygen-grid diagnostic: E(delta) fluorite vs C-type at the same O/M. "
            "Full-cell relax, not hydrostatic. Not a composition gate. "
            "Order/unmix at delta=0.20 is he_ceramic_order_unmix.py. "
            "Not E_mix subtraction, not G(T). Yb rows are diagnostic only."
        ),
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Wrote {out / 'summary.json'}")


if __name__ == "__main__":
    main()
