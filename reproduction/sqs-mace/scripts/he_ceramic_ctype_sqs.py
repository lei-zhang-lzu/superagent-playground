"""C 型（Ia-3 / bixbyite）RE₂O₃ SQS + MACE 氧化物参比混合能。

阅读顺序
--------
1. ``decorate_ctype``：Vegard 晶格 → 常规胞或原胞超胞 → 全部阳离子位 SQS（8a+24d 一起混）。
2. 全 +3：不抽氧空位。Zr/Hf/Ce/Nb 等非稀土会直接拒绝。
3. 端元优先 MP C 型 CIF，否则 ``c_type_re2o3``。E_mix = E(SQS) − Σ n_M ε_M。
4. 五元等摩尔原胞要 80 个阳离子（约 200 原子）。含 Yb 的 ε_Yb 仍可能偏置，不能排序。

口径
----
- 给纯稀土 RE₂O₃ 盘用，**不要**再塞进萤石 SQS。
- HEFO（含 Zr/Hf/Ce）萤石对 C 型、氧含量网格见 ``he_ceramic_compete_sqs.py``。
- 不是 G(T)；弛豫后空间群常掉到低对称。

    python scripts/he_ceramic_ctype_sqs.py --cifs-only
    python scripts/he_ceramic_ctype_sqs.py --formulas Y-Dy-Ho-Er-Tm
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from pymatgen.io.cif import CifWriter

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from he_ceramic_fluorite_sqs import (  # noqa: E402
    cation_bonds_from_structure,
    default_mace_path,
    get_mace,
    load_endmember_index,
    pair_mismatch,
    parse_metals_token,
    resolve_device,
    sample_sqs_labels,
    slug,
    structure_energy,
)
from he_ceramic_mp_endmembers import (  # noqa: E402
    A_Y2O3,
    R_O_CN6,
    R_Y_CN6,
    RE_SET,
    c_type_re2o3,
    ctype_lattice,
)
from he_ceramic_screen import (  # noqa: E402
    DEFAULT_DATA,
    attach_descriptors,
    layout_rank_columns,
    load_data,
    spearman_vs,
)

DEFAULT_OUT = ROOT / "outputs" / "he_ceramic_screen" / "ctype_sqs"
DEFAULT_INDEX = ROOT / "data" / "he_ceramic" / "mp_endmembers" / "index.json"
DEFAULT_FORMULAS = "Y-Dy-Ho-Er-Tm,Y-Ho-Er-Tm-Yb"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=DEFAULT_DATA)
    p.add_argument("--queue", type=Path, default=None)
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument(
        "--formulas",
        type=str,
        default="",
        help="Comma-separated metal lists. Default: high-SD RE-only pentanaries for C-type.",
    )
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
    return p.parse_args()


def require_ctype_metals(metals: tuple[str, ...], props: dict) -> None:
    bad = []
    for m in metals:
        if m not in props:
            bad.append(f"{m} not in element_properties")
            continue
        if props[m].get("structure_family") != "rare_earth":
            bad.append(f"{m} family={props[m].get('structure_family')}")
        if int(props[m]["valence"]) != 3:
            bad.append(f"{m} valence={props[m]['valence']}")
        if m not in RE_SET:
            bad.append(f"{m} not in C-type RE_SET")
    if bad:
        raise SystemExit(
            "C-type SQS is RE2O3 only (all +3). Offending: " + "; ".join(bad)
        )


def vegard_a_ctype(metals: tuple[str, ...], props: dict) -> float:
    radii = np.array([float(props[m]["radius_cn6_A"]) for m in metals], dtype=float)
    r_bar = float(np.mean(radii))
    return A_Y2O3 * (r_bar + R_O_CN6) / (R_Y_CN6 + R_O_CN6)


def factor_copies(k: int) -> tuple[int, int, int]:
    factors = []
    for nx in range(1, k + 1):
        if k % nx:
            continue
        rest = k // nx
        for ny in range(1, rest + 1):
            if rest % ny:
                continue
            nz = rest // ny
            factors.append(tuple(sorted((nx, ny, nz), reverse=True)))
    return min(factors, key=lambda t: (t[0] / t[2], t[0], -t[1]))


def ctype_supercell(n_metals: int) -> tuple[str, tuple[int, int, int], int]:
    """Pick conventional (32 A) or primitive (16 A) so |A| is a multiple of n."""
    if 32 % n_metals == 0:
        return "conventional", (1, 1, 1), 32
    if 16 % n_metals == 0:
        return "primitive", (1, 1, 1), 16
    for k in range(1, 21):
        n_cat = 16 * k
        if n_cat % n_metals == 0:
            return "primitive", factor_copies(k), n_cat
    raise ValueError(f"No C-type supercell for n={n_metals}")


def decorate_ctype(
    metals: tuple[str, ...],
    props: dict,
    rng: np.random.Generator,
    n_trials: int,
) -> tuple:
    from pymatgen.core import Structure

    a = vegard_a_ctype(metals, props)
    kind, dims, _ = ctype_supercell(len(metals))
    proto = c_type_re2o3(metals[0], a)
    if kind == "primitive":
        proto = proto.get_primitive_structure()
    if dims != (1, 1, 1):
        proto.make_supercell(list(dims))
    cat_idx = [i for i, site in enumerate(proto) if site.specie.symbol != "O"]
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
    n_ox = len(structure) - n_cat
    info = {
        "prototype": "C-type Ia-3",
        "a_init_A": a,
        "cell": kind,
        "supercell": list(dims),
        "n_cations": n_cat,
        "n_oxygen": n_ox,
        "n_vacancy": 0,
        "n_atoms": len(structure),
        "copies_per_metal": n_cat // len(metals),
        "sqs_pair_mismatch": pair_mismatch(labels, pairs, metals),
        "cation_counts": {m: labels.count(m) for m in metals},
    }
    return structure, info


def resolve_ctype_endmember(
    metal: str,
    props: dict,
    index: dict,
    index_path: Path | None,
):
    if metal in index and index_path is not None:
        cif = Path(index_path).parent / index[metal]["cif"]
        from pymatgen.core import Structure

        st = Structure.from_file(str(cif))
        return st, str(index[metal].get("source", "index"))
    a = ctype_lattice(metal, props)
    return c_type_re2o3(metal, a), "c_type_built"


def load_rows(args: argparse.Namespace) -> list[dict]:
    import pandas as pd

    if args.formulas:
        tokens = args.formulas
    elif args.queue is not None and args.queue.is_file():
        df = pd.read_csv(args.queue)
        return df.to_dict(orient="records")
    else:
        tokens = DEFAULT_FORMULAS
    rows = []
    for i, tok in enumerate(tokens.split(","), start=1):
        metals = parse_metals_token(tok)
        rows.append(
            {
                "queue_rank": i,
                "role": "cli",
                "n": len(metals),
                "formula": "(" + "".join(metals) + ")2O3",
                "metals": "-".join(metals),
            }
        )
    return rows


def main() -> None:
    args = parse_args()
    data = load_data(args.data)
    props = data["elements"]
    rows = load_rows(args)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(args.seed)
    em_index = load_endmember_index(args.endmember_index)
    em_source = "mp_ctype" if em_index else "c_type_built"

    results = []
    cif_root = out / "cifs"
    cif_root.mkdir(exist_ok=True)
    for rec in rows:
        metals = parse_metals_token(str(rec["metals"]))
        require_ctype_metals(metals, props)
        structure, info = decorate_ctype(metals, props, rng, args.sqs_trials)
        name = slug(metals)
        cif_path = cif_root / f"{name}_ctype_sqs_init.cif"
        CifWriter(structure).write_file(str(cif_path))
        skip = {"formula", "metals", "n"} | set(info)
        carried = {k: rec.get(k) for k in rec if k not in skip}
        row = {
            **carried,
            "formula": rec.get("formula") or "(" + "".join(metals) + ")2O3",
            "metals": "-".join(metals),
            "n": len(metals),
            **info,
            "cif_init": str(cif_path.relative_to(ROOT)).replace("\\", "/"),
        }
        results.append((metals, structure, row))
        print(
            f"C-type SQS {row['formula']}: {info['n_cations']} cat + {info['n_oxygen']} O "
            f"({info['cell']} {info['supercell']}), mismatch={info['sqs_pair_mismatch']:.2f}"
        )
        if info["n_atoms"] >= 150:
            print(f"  warning: {info['n_atoms']} atoms; MACE relax will be slow.")

    if args.cifs_only:
        import pandas as pd

        df = pd.DataFrame([r for _, _, r in results])
        path = out / "sqs_structures.csv"
        df.to_csv(path, index=False)
        print(f"CIF-only mode. Wrote {path}")
        return

    device = resolve_device(args.device)
    print(f"Loading MACE medium-mpa-0 on {device} …")
    dtype = "float32" if args.no_relax else "float64"
    calc = get_mace(device, args.model_path, dtype=dtype)
    relax = not args.no_relax

    needed = sorted({m for metals, _, _ in results for m in metals})
    cache_path = out / "endmember_energies.json"
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.is_file() else {}
    for metal in needed:
        key = f"{metal}_{em_source}"
        if (
            key in cache
            and cache[key].get("relaxed") == relax
            and cache[key].get("source") == em_source
        ):
            continue
        st, src = resolve_ctype_endmember(metal, props, em_index, args.endmember_index)
        e, st_r = structure_energy(st, calc, relax, args.fmax, args.max_steps)
        n_cat = sum(1 for s in st_r if s.specie.symbol != "O")
        cache[key] = {
            "energy_eV": e,
            "n_cations": n_cat,
            "n_atoms": len(st_r),
            "e_per_cation_eV": e / n_cat,
            "relaxed": relax,
            "valence": int(props[metal]["valence"]),
            "source": src,
        }
        CifWriter(st_r).write_file(str(cif_root / f"endmember_{metal}.cif"))
        print(
            f"  endmember {metal}: {cache[key]['e_per_cation_eV']:.4f} eV/cation "
            f"({len(st_r)} atoms, {src})"
        )
        cache_path.write_text(json.dumps(cache, indent=2), encoding="utf-8")

    scored = []
    for metals, structure, row in results:
        try:
            e, st_r = structure_energy(structure, calc, relax, args.fmax, args.max_steps)
        except Exception as exc:  # noqa: BLE001
            row["error"] = str(exc)
            scored.append(row)
            print(f"FAILED {row['formula']}: {exc}")
            continue
        n_cat = sum(1 for s in st_r if s.specie.symbol != "O")
        n_at = len(st_r)
        counts = row["cation_counts"]
        e_ref = sum(
            n_m * cache[f"{m}_{em_source}"]["e_per_cation_eV"] for m, n_m in counts.items()
        )
        e_mix = e - e_ref
        rel_path = cif_root / f"{slug(metals)}_ctype_sqs_relaxed.cif"
        CifWriter(st_r).write_file(str(rel_path))
        row.update(
            {
                "energy_eV": e,
                "e_ref_eV": e_ref,
                "E_mix_eV": e_mix,
                "E_mix_meV_per_atom": 1000.0 * e_mix / n_at,
                "E_mix_meV_per_cation": 1000.0 * e_mix / n_cat,
                "relaxed": relax,
                "n_atoms_relaxed": n_at,
                "has_Yb": int("Yb" in metals),
                "cif_relaxed": str(rel_path.relative_to(ROOT)).replace("\\", "/"),
            }
        )
        scored.append(row)
        print(
            f"  {row['formula']}: E_mix={row['E_mix_meV_per_atom']:.1f} meV/atom "
            f"({row['E_mix_meV_per_cation']:.1f} meV/cation)"
        )

    import pandas as pd

    df = pd.DataFrame(scored)
    if "E_mix_meV_per_atom" in df.columns:
        df = df.sort_values("E_mix_meV_per_atom", ascending=True).reset_index(drop=True)
        df.insert(0, "rank_Emix", np.arange(1, len(df) + 1))
    df = attach_descriptors(
        df,
        props,
        data["structure_pair_scores"],
        6,
        experimental=data.get("experimental", {}),
    )
    df = layout_rank_columns(
        df,
        (
            "rank_Emix",
            "queue_rank",
            "role",
            "formula",
            "metals",
            "E_mix_meV_per_atom",
            "E_mix_meV_per_cation",
        ),
    )
    path = out / "ranked_emix.csv"
    df.to_csv(path, index=False)
    work = df[df["has_Yb"] != 1] if "has_Yb" in df.columns else df
    corr = spearman_vs(work, "E_mix_meV_per_atom") if "E_mix_meV_per_atom" in work.columns else pd.DataFrame()
    if not corr.empty:
        corr.to_csv(out / "corr_emix_vs_descriptors.csv", index=False)

    re_e = [
        v["e_per_cation_eV"]
        for k, v in cache.items()
        if v.get("valence") == 3 and k.endswith(em_source)
    ]
    yb_note = None
    yb_key = f"Yb_{em_source}"
    if yb_key in cache and re_e:
        yb_e = cache[yb_key]["e_per_cation_eV"]
        med = float(np.median(re_e))
        if abs(yb_e - med) > 1.5:
            yb_note = (
                f"Yb end-member ({cache[yb_key].get('source')}) is "
                f"{yb_e - med:.1f} eV/cation from the median RE."
            )
    summary = {
        "prototype": "C-type Ia-3 RE2O3",
        "model": "mace-mpa-0-medium",
        "relaxed": relax,
        "endmember_source": em_source,
        "n_recipes": int(len(df)),
        "yb_endmember_warning": yb_note,
        "note": (
            "Negative E_mix: C-type SQS below composition-weighted RE2O3 end-members. "
            "Not Gibbs. Do not rank Yb-containing rows if the Yb bias warning is set."
        ),
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {path}")
    if "E_mix_meV_per_atom" in df.columns:
        show = [c for c in ["rank_Emix", "formula", "E_mix_meV_per_atom", "n_atoms", "radius_SD_A"] if c in df.columns]
        print(df[show].to_string(index=False))


if __name__ == "__main__":
    main()
