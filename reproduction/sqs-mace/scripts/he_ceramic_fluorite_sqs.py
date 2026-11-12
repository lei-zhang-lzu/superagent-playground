"""萤石 SQS + MACE 氧化物参比混合能（结构层，不是成分发现）。

阅读顺序
--------
1. ``decorate_fluorite``：Vegard 晶格 → 超胞 → 阳离子 SQS 占位 → 按电荷抽氧空位。
2. ``n_oxygen_vacancies`` / ``delta_O``：固定化学计量 δ，不扫 pO₂。
3. ``main`` 后半：MACE 弛豫 SQS 与端元，E_mix = E(SQS) − Σ n_M ε_M。
4. 含 Yb：ε_Yb 相对其它 C 型 RE₂O₃ 可偏约 +6.4 eV/阳离子 → 表上 E_mix 虚低，**不能排序**。

口径
----
- 对应 HEPO 论文「有序端元 → 无序 SQS」的**焓/形成能**通道，不是 G(T)。
- 弛豫后空间群常掉到 P1/P2，不要当成「发现了单斜相」。
- 不要把这些 CIF 喂给 Chemeleon2 结构 RL。

    python scripts/he_ceramic_fluorite_sqs.py
    python scripts/he_ceramic_fluorite_sqs.py --cifs-only
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
from pymatgen.core import Lattice, Structure
from pymatgen.io.cif import CifWriter

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from he_ceramic_screen import (  # noqa: E402
    DEFAULT_DATA,
    attach_descriptors,
    layout_rank_columns,
    load_data,
    spearman_vs,
)

R_OXYGEN_CN4 = 1.38  # Shannon O2- (IV), Angstrom
DEFAULT_QUEUE = (
    ROOT / "outputs" / "he_ceramic_screen" / "exp_basin_score0" / "sqs_queue.csv"
)
DEFAULT_OUT = ROOT / "outputs" / "he_ceramic_screen" / "fluorite_sqs"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=DEFAULT_DATA)
    p.add_argument("--queue", type=Path, default=DEFAULT_QUEUE)
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument(
        "--formulas",
        type=str,
        default="",
        help="Override queue with comma-separated metal lists, "
        "e.g. Zr-Hf-Ce-Tm-Yb-Lu,Zr-Hf-Ce-Y-Yb",
    )
    p.add_argument("--cn", type=int, default=8, choices=(6, 8))
    p.add_argument("--sqs-trials", type=int, default=400)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--cifs-only", action="store_true")
    p.add_argument("--no-relax", action="store_true")
    p.add_argument("--fmax", type=float, default=0.05)
    p.add_argument("--max-steps", type=int, default=80)
    p.add_argument("--device", type=str, default="auto", choices=("auto", "cuda", "cpu"))
    p.add_argument(
        "--model-path",
        type=Path,
        default=None,
        help="Local MACE checkpoint. Defaults to the mace-mp cache if present.",
    )
    p.add_argument(
        "--endmember-index",
        type=Path,
        default=None,
        help="index.json from he_ceramic_mp_endmembers.py. "
        "If omitted, isostructural fluorite AO2/AO1.5 is used.",
    )
    return p.parse_args()


def parse_metals_token(token: str) -> tuple[str, ...]:
    token = token.strip().strip("()")
    token = token.replace("O2-d", "").replace("O2-δ", "")
    if "-" in token:
        return tuple(x.strip() for x in token.split("-") if x.strip())
    known = [
        "Zr",
        "Hf",
        "Ce",
        "Sm",
        "Gd",
        "Dy",
        "Ho",
        "Er",
        "Tm",
        "Yb",
        "Lu",
        "Nb",
        "Mo",
        "La",
        "Y",
        "W",
        "Ti",
        "Sn",
        "Ge",
        "Pb",
    ]
    known = sorted(known, key=len, reverse=True)
    rest = token
    out: list[str] = []
    while rest:
        hit = next((s for s in known if rest.startswith(s)), None)
        if hit is None:
            raise ValueError(f"Cannot parse metals from {token!r} at {rest!r}")
        out.append(hit)
        rest = rest[len(hit) :]
    return tuple(out)


def load_queue(args: argparse.Namespace) -> list[dict]:
    if args.formulas:
        rows = []
        for i, tok in enumerate(args.formulas.split(","), start=1):
            metals = parse_metals_token(tok)
            rows.append(
                {
                    "queue_rank": i,
                    "role": "cli",
                    "n": len(metals),
                    "formula": "(" + "".join(metals) + ")O2-d",
                    "metals": "-".join(metals),
                }
            )
        return rows
    if not args.queue.is_file():
        raise SystemExit(
            f"Queue file not found: {args.queue}. Run scripts/he_ceramic_basin.py first."
        )
    import pandas as pd

    df = pd.read_csv(args.queue)
    return df.to_dict(orient="records")


def vegard_a(metals: tuple[str, ...], props: dict, cn: int) -> float:
    """萤石常规胞边长：a = 4/√3 · (r̄_cation + r_O(CN=4))。等摩尔平均半径。"""
    radii = []
    for m in metals:
        r = props[m].get(f"radius_cn{cn}_A")
        if r is None:
            raise ValueError(f"{m} has no CN={cn} radius")
        radii.append(float(r))
    r_bar = float(np.mean(radii))
    return (4.0 / math.sqrt(3.0)) * (r_bar + R_OXYGEN_CN4)


def fluorite_conventional(a: float, cation: str = "Zr") -> Structure:
    """Fm-3m 常规胞：4 个阳离子 FCC + 8 个氧（四面体空隙）。"""
    lattice = Lattice.cubic(a)
    species = [cation] * 4 + ["O"] * 8
    frac = [
        [0.0, 0.0, 0.0],
        [0.5, 0.5, 0.0],
        [0.5, 0.0, 0.5],
        [0.0, 0.5, 0.5],
        [0.25, 0.25, 0.25],
        [0.75, 0.75, 0.25],
        [0.75, 0.25, 0.75],
        [0.25, 0.75, 0.75],
        [0.75, 0.75, 0.75],
        [0.25, 0.25, 0.75],
        [0.25, 0.75, 0.25],
        [0.75, 0.25, 0.25],
    ]
    return Structure(lattice, species, frac)


def supercell_dims(n_metals: int) -> tuple[int, int, int]:
    """Smallest conventional supercell whose cation count is a multiple of n."""
    # 4 cations per conventional cell. Prefer the least elongated shape.
    # Keep at least two copies of each cation so SQS is not a single formula unit.
    min_copies = 2 if n_metals <= 4 else 1
    for k in range(1, 13):
        n_cat = 4 * k
        if n_cat % n_metals:
            continue
        if n_cat // n_metals < min_copies:
            continue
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
        # pick most cubic: min max/min edge
        best = min(factors, key=lambda t: (t[0] / t[2], t[0], -t[1]))
        return best
    raise ValueError(f"No supercell for n={n_metals}")


def cation_bonds_from_structure(
    structure: Structure, cat_idx: list[int]
) -> list[tuple[int, int]]:
    """First-shell cation–cation pairs in the same order as ``cat_idx``."""
    fracs = [structure[i].frac_coords for i in cat_idx]
    dmat = structure.lattice.get_all_distances(fracs, fracs)
    np.fill_diagonal(dmat, np.inf)
    dmin = float(np.min(dmat))
    cutoff = dmin * 1.15
    pairs = []
    n = len(cat_idx)
    for i in range(n):
        for j in range(i + 1, n):
            if dmat[i, j] < cutoff:
                pairs.append((i, j))
    if not pairs:
        raise RuntimeError("No cation nearest-neighbour pairs found")
    return pairs


def pair_mismatch(labels: list[str], pairs: list[tuple[int, int]], metals: tuple[str, ...]) -> float:
    """SQS 目标：近邻对频率接近随机固溶 x_a x_b。返回 Σ (观测−期望)²，越小越「无序」。"""
    n_sites = len(labels)
    frac = {m: labels.count(m) / n_sites for m in metals}
    obs: dict[tuple[str, str], int] = {}
    for i, j in pairs:
        key = tuple(sorted((labels[i], labels[j])))
        obs[key] = obs.get(key, 0) + 1
    n_pairs = len(pairs)
    miss = 0.0
    for a_i, a in enumerate(metals):
        for b in metals[a_i:]:
            key = tuple(sorted((a, b)))
            expected = (
                frac[a] * frac[a] * n_pairs
                if a == b
                else 2.0 * frac[a] * frac[b] * n_pairs
            )
            miss += (obs.get(key, 0) - expected) ** 2
    return miss


def sample_sqs_labels(
    metals: tuple[str, ...],
    n_sites: int,
    pairs: list[tuple[int, int]],
    rng: np.random.Generator,
    n_trials: int,
) -> list[str]:
    """随机打乱等摩尔标签 ``n_trials`` 次，保留 mismatch 最小的一套（穷搜 SQS 的廉价代替）。"""
    k = n_sites // len(metals)
    if k * len(metals) != n_sites:
        raise ValueError(f"{n_sites} sites not divisible by {len(metals)} metals")
    best = None
    best_s = float("inf")
    base = []
    for m in metals:
        base.extend([m] * k)
    for _ in range(n_trials):
        labels = list(base)
        rng.shuffle(labels)
        s = pair_mismatch(labels, pairs, metals)
        if s < best_s:
            best_s = s
            best = labels
    assert best is not None
    return best


def farthest_vacancies(coords: np.ndarray, n_vac: int, rng: np.random.Generator) -> list[int]:
    """贪心把空位尽量隔开（静电能启发）。不是空位构型熵平均。"""
    n = len(coords)
    if n_vac <= 0:
        return []
    if n_vac >= n:
        return list(range(n))
    chosen = [int(rng.integers(0, n))]
    remaining = set(range(n)) - set(chosen)
    for _ in range(n_vac - 1):
        best_i, best_d = None, -1.0
        for i in remaining:
            dmin = min(float(np.linalg.norm(coords[i] - coords[j])) for j in chosen)
            if dmin > best_d:
                best_d = dmin
                best_i = i
        chosen.append(int(best_i))
        remaining.remove(int(best_i))
    return chosen


def n_oxygen_vacancies(metals: tuple[str, ...], props: dict, n_cations: int) -> int:
    """电荷守恒：相对 AO₂，每个 +3 抽 0.25 个氧。返回超胞空位数（整数）。"""
    valence = np.array([props[m]["valence"] for m in metals], dtype=float)
    # n_cations / n_metals of each metal
    mean_v = float(np.mean(valence))
    o_per_cat = mean_v / 2.0
    n_o_stoich = n_cations * 2.0
    n_o = n_cations * o_per_cat
    return int(round(n_o_stoich - n_o))


def decorate_fluorite(
    metals: tuple[str, ...],
    props: dict,
    cn: int,
    rng: np.random.Generator,
    n_trials: int,
) -> tuple[Structure, dict]:
    """搭一个可交给 MACE 的无序萤石胞。信息字典写入 ranked_emix 的结构列。"""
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
    n_vac = n_oxygen_vacancies(metals, props, n_cat)
    ox_frac = np.array([proto[i].frac_coords for i in ox_idx])
    vac_local = farthest_vacancies(ox_frac, n_vac, rng)
    drop = {ox_idx[i] for i in vac_local}
    keep = [i for i in range(len(proto)) if i not in drop]
    structure = Structure(
        proto.lattice,
        [species[i] for i in keep],
        [proto[i].frac_coords for i in keep],
    )
    info = {
        "a_init_A": a,
        "supercell": [nx, ny, nz],
        "n_cations": n_cat,
        "n_oxygen": n_cat * 2 - n_vac,
        "n_vacancy": n_vac,
        "n_atoms": len(structure),
        "sqs_pair_mismatch": pair_mismatch(labels, pairs, metals),
        "cation_counts": {m: labels.count(m) for m in metals},
    }
    return structure, info


def load_endmember_index(path: Path | None) -> dict:
    if path is None:
        return {}
    return json.loads(Path(path).read_text(encoding="utf-8"))


def resolve_endmember(
    metal: str,
    props: dict,
    cn: int,
    index: dict,
    index_path: Path | None,
) -> tuple[Structure, str]:
    """优先 MP 缓存 CIF（C 型 RE₂O₃ 等）；否则搭等结构萤石 AO₂ / AO₁.₅。"""
    if metal in index and index_path is not None:
        cif = Path(index_path).parent / index[metal]["cif"]
        st = Structure.from_file(str(cif))
        return st, str(index[metal].get("source", "index"))
    return endmember_structure(metal, props, cn), "fluorite_isostructural"


def endmember_structure(metal: str, props: dict, cn: int) -> Structure:
    a = vegard_a((metal,), props, cn)
    st = fluorite_conventional(a, metal)
    valence = int(props[metal]["valence"])
    if valence == 4:
        return st
    if valence == 3:
        # 4 cations + 6 O (fluorite AO1.5). Drop two maximally separated O.
        ox_idx = [i for i, site in enumerate(st) if site.specie.symbol == "O"]
        coords = np.array([st[i].frac_coords for i in ox_idx])
        rng = np.random.default_rng(0)
        drop_local = farthest_vacancies(coords, 2, rng)
        drop = {ox_idx[i] for i in drop_local}
        keep = [i for i in range(len(st)) if i not in drop]
        return Structure(
            st.lattice,
            [st[i].specie.symbol for i in keep],
            [st[i].frac_coords for i in keep],
        )
    raise ValueError(f"No fluorite end-member recipe for {metal} valence {valence}")


def resolve_device(choice: str) -> str:
    if choice != "auto":
        return choice
    try:
        import torch

        return "cuda" if torch.cuda.is_available() else "cpu"
    except ImportError:
        return "cpu"


def default_mace_path() -> Path | None:
    cache = Path.home() / ".cache" / "mace" / "macempa0mediummodel"
    if cache.is_file() and cache.stat().st_size > 70_000_000:
        return cache
    return None


def default_omat_path() -> Path | None:
    cache_dir = Path.home() / ".cache" / "mace"
    for name in ("maceomat0mediummodel", "mace-omat-0-medium.model"):
        cache = cache_dir / name
        if cache.is_file() and cache.stat().st_size > 70_000_000:
            return cache
    return None


def get_mace(
    device: str,
    model_path: Path | None = None,
    dtype: str = "float64",
    model: str = "medium-mpa-0",
):
    """Load a MACE calculator.

    Production SQS/Pitike stay on ``medium-mpa-0`` (local cache if present).
    Pass ``model="medium-omat-0"`` for the OMAT24 shortlist check; that path
    must not silently reuse the MPA checkpoint.
    """
    from mace.calculators import mace_mp

    if model_path is not None:
        print(f"Using local MACE checkpoint {model_path}")
        return mace_mp(model=str(model_path), device=device, default_dtype=dtype)
    want_mpa = model in {"medium-mpa-0", "mace-mpa-0-medium", "mpa-0"}
    if want_mpa:
        path = default_mace_path()
        if path is not None:
            print(f"Using local MACE checkpoint {path}")
            return mace_mp(model=str(path), device=device, default_dtype=dtype)
        model = "medium-mpa-0"
    want_omat = model in {"medium-omat-0", "mace-omat-0-medium", "omat-0"}
    if want_omat:
        path = default_omat_path()
        if path is not None:
            print(f"Using local MACE checkpoint {path}")
            return mace_mp(model=str(path), device=device, default_dtype=dtype)
        model = "medium-omat-0"
    print(f"Loading MACE model={model}")
    return mace_mp(model=model, device=device, default_dtype=dtype)


def structure_energy(structure: Structure, calc, relax: bool, fmax: float, max_steps: int) -> tuple[float, Structure]:
    """MACE 单点或全胞弛豫（不锁立方）。力不回传到「选哪个元素」。

    默认 ``FrechetCellFilter`` 放开全部应变，让单斜 / 四方能从萤石格子长出来。
    旧竞相表曾用静水约束，那些数字不能和全胞弛豫混比。
    """
    from pymatgen.io.ase import AseAtomsAdaptor

    atoms = AseAtomsAdaptor.get_atoms(structure)
    atoms.calc = calc
    if relax:
        try:
            from ase.filters import FrechetCellFilter

            wrapped = FrechetCellFilter(atoms, hydrostatic_strain=False)
        except ImportError:  # pragma: no cover
            from ase.constraints import ExpCellFilter

            wrapped = ExpCellFilter(atoms)
        from ase.optimize import LBFGS

        opt = LBFGS(wrapped, logfile=None)
        opt.run(fmax=fmax, steps=max_steps)
    energy = float(atoms.get_potential_energy())
    relaxed = AseAtomsAdaptor.get_structure(atoms)
    return energy, relaxed


def slug(metals: tuple[str, ...]) -> str:
    return "".join(metals)


def main() -> None:
    """读队列 → 写 init CIF →（可选）MACE → ranked_emix + corr_emix。"""
    args = parse_args()
    data = load_data(args.data)
    props = data["elements"]
    rows = load_queue(args)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(args.seed)

    results = []
    cif_root = out / "cifs"
    cif_root.mkdir(exist_ok=True)
    for rec in rows:
        metals = parse_metals_token(str(rec["metals"]))
        structure, info = decorate_fluorite(metals, props, args.cn, rng, args.sqs_trials)
        name = slug(metals)
        cif_path = cif_root / f"{name}_sqs_init.cif"
        CifWriter(structure).write_file(str(cif_path))
        skip = {"formula", "metals", "n"} | set(info)
        carried = {k: rec.get(k) for k in rec if k not in skip}
        row = {
            **carried,
            "formula": rec.get("formula") or "(" + "".join(metals) + ")O2-d",
            "metals": "-".join(metals),
            "n": len(metals),
            **info,
            "cif_init": str(cif_path.relative_to(ROOT)).replace("\\", "/"),
        }
        results.append((metals, structure, row))
        print(
            f"SQS {row['formula']}: {info['n_cations']} cat + {info['n_oxygen']} O "
            f"(vac={info['n_vacancy']}), supercell {info['supercell']}, "
            f"mismatch={info['sqs_pair_mismatch']:.2f}"
        )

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
    em_index = load_endmember_index(args.endmember_index)
    em_source = "mp_ctype" if em_index else "fluorite_isostructural"
    cache_path = out / "endmember_energies.json"
    cache = {}
    if cache_path.is_file():
        cache = json.loads(cache_path.read_text(encoding="utf-8"))
    for metal in needed:
        key = f"{metal}_{em_source}"
        if (
            key in cache
            and cache[key].get("relaxed") == relax
            and cache[key].get("source") == em_source
        ):
            continue
        st, src = resolve_endmember(
            metal, props, args.cn, em_index, args.endmember_index
        )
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
            f"({len(st_r)} atoms)"
        )
        cache_path.write_text(json.dumps(cache, indent=2), encoding="utf-8")

    scored = []
    for metals, structure, row in results:
        try:
            e, st_r = structure_energy(
                structure, calc, relax, args.fmax, args.max_steps
            )
        except Exception as exc:  # noqa: BLE001
            row["error"] = str(exc)
            scored.append(row)
            print(f"FAILED {row['formula']}: {exc}")
            continue
        n_cat = sum(1 for s in st_r if s.specie.symbol != "O")
        n_at = len(st_r)
        e_ref = 0.0
        counts = row["cation_counts"]
        for m, n_m in counts.items():
            e_ref += n_m * cache[f"{m}_{em_source}"]["e_per_cation_eV"]
        e_mix = e - e_ref
        rel_path = cif_root / f"{slug(metals)}_sqs_relaxed.cif"
        CifWriter(st_r).write_file(str(rel_path))
        row.update(
            {
                "energy_eV": e,
                "e_ref_eV": e_ref,
                "E_mix_eV": e_mix,
                "E_mix_meV_per_atom": 1000.0 * e_mix / n_at,
                "E_mix_meV_per_cation": 1000.0 * e_mix / n_cat,
                "e_per_atom_eV": e / n_at,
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
        args.cn,
        experimental=data.get("experimental", {}),
    )
    df = layout_rank_columns(
        df,
        (
            "rank_Emix",
            "queue_rank",
            "role",
            "exp_label",
            "formula",
            "metals",
            "E_mix_meV_per_atom",
            "E_mix_meV_per_cation",
        ),
    )
    path = out / "ranked_emix.csv"
    df.to_csv(path, index=False)
    work = df
    if "has_Yb" in df.columns:
        work = df[df["has_Yb"] != 1]
    corr = spearman_vs(work, "E_mix_meV_per_atom")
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
        "model": "mace-mpa-0-medium",
        "relaxed": relax,
        "endmember_source": em_source,
        "n_recipes": int(len(df)),
        "reference": (
            "MP-20 binaries + C-type RE2O3"
            if em_source == "mp_ctype"
            else "isostructural fluorite AO2 / AO1.5"
        ),
        "yb_endmember_warning": yb_note,
        "note": (
            "Negative E_mix means the SQS is below the composition-weighted "
            "fluorite end-members. This ranks disordered candidates inside an "
            "already-locked basin; it does not replace n_F or XRD. "
            "Electronic/vacancy transport still needs HEO DFT or AIMD."
        ),
        "lowest_Emix": None
        if df.empty or "formula" not in df or "E_mix_meV_per_atom" not in df
        else {
            "formula": str(df.iloc[0]["formula"]),
            "E_mix_meV_per_atom": float(df.iloc[0]["E_mix_meV_per_atom"]),
        },
        "lowest_Emix_no_Yb": None,
    }
    if "has_Yb" in df.columns and "E_mix_meV_per_atom" in df.columns:
        no_yb = df[df["has_Yb"] != 1]
        if not no_yb.empty:
            row0 = no_yb.iloc[0]
            summary["lowest_Emix_no_Yb"] = {
                "formula": str(row0["formula"]),
                "E_mix_meV_per_atom": float(row0["E_mix_meV_per_atom"]),
            }
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Wrote {path}")
    if "E_mix_meV_per_atom" in df.columns:
        show = [
            c
            for c in [
                "rank_Emix",
                "formula",
                "role",
                "E_mix_meV_per_atom",
                "delta_r_pct",
                "delta_O",
                "Tm_oxide_C",
                "radius_SD_A",
                "exp_label",
            ]
            if c in df.columns
        ]
        print(df[show].to_string(index=False))


if __name__ == "__main__":
    main()
