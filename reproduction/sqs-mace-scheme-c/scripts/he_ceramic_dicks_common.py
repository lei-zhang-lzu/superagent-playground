"""Dicks (arXiv:2508.13389) descriptors shared by the two HEFO schemes.

Scheme A (``he_ceramic_dicks_sigma.py``): σ_Ei on already-relaxed fluorite SQS.
Scheme B (``he_ceramic_dicks_search.py``): four AO2 lattices, ΔH vs ground-state
binaries, synthesizability ρ. ρ weights come from (Hf,Sn,Ti,Zr)O2, not XRD.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from pymatgen.core import Lattice, Structure

ROOT = Path(__file__).resolve().parent.parent

# Shannon CN=6/8 for Dicks-only tetravalent cations (not in the HEFO JSON pool).
EXTRA_PROPS: dict[str, dict] = {
    "Ti": {"radius_cn6_A": 0.605, "radius_cn8_A": 0.74, "valence": 4.0},
    "Sn": {"radius_cn6_A": 0.69, "radius_cn8_A": 0.81, "valence": 4.0},
    "Ge": {"radius_cn6_A": 0.53, "radius_cn8_A": 0.66, "valence": 4.0},
    "Pb": {"radius_cn6_A": 0.775, "radius_cn8_A": 0.94, "valence": 4.0},
}

DICKS_ANCHOR = ("Hf", "Sn", "Ti", "Zr")
DICKS_ANCHOR_CE = ("Hf", "Sn", "Ti", "Zr", "Ce")
LATTICES = ("fluorite", "rutile", "baddeleyite", "alpha_pbo2")

# α-PbO2 / columbite TiO2, Pbcn (60). Dicks' experimental HEO is this lattice.
ALPHA_PBO2_ABC = (4.515, 5.497, 4.940)
ALPHA_PBO2_TI = (0.0, 0.170, 0.25)
ALPHA_PBO2_O = (0.272, 0.390, 0.425)

# Rutile TiO2, P4_2/mnm (136).
RUTILE_AC = (4.593, 2.959)
RUTILE_U = 0.305


def radius_of(metal: str, props: dict, cn: int) -> float:
    key = f"radius_cn{cn}_A"
    if metal in props and props[metal].get(key) is not None:
        return float(props[metal][key])
    extra = EXTRA_PROPS.get(metal)
    if extra and extra.get(key) is not None:
        return float(extra[key])
    raise KeyError(f"No CN={cn} radius for {metal}")


def valence_of(metal: str, props: dict) -> float:
    if metal in props and props[metal].get("valence") is not None:
        return float(props[metal]["valence"])
    extra = EXTRA_PROPS.get(metal)
    if extra:
        return float(extra["valence"])
    raise KeyError(f"No valence for {metal}")


def merge_props(props: dict) -> dict:
    out = dict(props)
    for metal, rec in EXTRA_PROPS.items():
        if metal not in out:
            out[metal] = dict(rec)
    return out


def atom_energies(structure: Structure, calc) -> tuple[float, np.ndarray, np.ndarray]:
    """Single-point MACE. Returns (E_tot, per-atom E, symbols)."""
    from pymatgen.io.ase import AseAtomsAdaptor

    atoms = AseAtomsAdaptor.get_atoms(structure)
    atoms.calc = calc
    e_tot = float(atoms.get_potential_energy())
    energies = None
    res = getattr(atoms.calc, "results", None) or {}
    for key in ("energies", "node_energy", "energy_per_atom"):
        if key in res and res[key] is not None:
            arr = np.asarray(res[key], dtype=float).reshape(-1)
            if arr.size == len(atoms):
                energies = arr
                break
    if energies is None:
        try:
            energies = np.asarray(atoms.get_potential_energies(), dtype=float)
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError("MACE calculator did not return per-atom energies") from exc
    if energies.size != len(atoms):
        raise RuntimeError(f"per-atom energy size {energies.size} != {len(atoms)} atoms")
    symbols = np.array(atoms.get_chemical_symbols())
    return e_tot, energies, symbols


def sigma_ei_from_atoms(symbols: np.ndarray, energies: np.ndarray) -> dict:
    """Dicks eqs. 6–7. Population SD per cation species, then mean. Oxygen omitted."""
    cats = [s for s in sorted(set(symbols.tolist())) if s not in {"O", "X"}]
    per: dict[str, float] = {}
    vals: list[float] = []
    for cat in cats:
        e = energies[symbols == cat]
        if e.size < 2:
            per[cat] = 0.0
            vals.append(0.0)
            continue
        mean = float(np.mean(e))
        sig = float(math.sqrt(np.mean((e - mean) ** 2)))
        per[cat] = sig
        vals.append(sig)
    sigma = float(np.mean(vals)) if vals else float("nan")
    return {
        "sigma_Ei_eV": sigma,
        "sigma_Ei_meV": 1000.0 * sigma,
        "n_cation_species": len(cats),
        "per_species_eV": per,
    }


def sigma_bond_ao(structure: Structure, rmax: float = 3.2) -> float:
    """RDF first-shell A–O SD (Dicks eq. 5, compact histogram version)."""
    cat = [i for i, s in enumerate(structure) if s.specie.symbol not in {"O", "X"}]
    ox = [i for i, s in enumerate(structure) if s.specie.symbol == "O"]
    if not cat or not ox:
        return float("nan")
    chunks = []
    ox_frac = [structure[j].frac_coords for j in ox]
    for i in cat:
        d = structure.lattice.get_all_distances([structure[i].frac_coords], ox_frac)[0]
        chunks.append(d)
    dist = np.concatenate(chunks)
    dist = dist[(dist > 1.5) & (dist < rmax)]
    if dist.size < 8:
        return float("nan")
    hist, edges = np.histogram(dist, bins=40, range=(1.6, rmax))
    if int(hist.max()) <= 0:
        return float("nan")
    imax = int(np.argmax(hist[: max(2, len(hist) // 2)]))
    imin = imax + 1
    while imin < len(hist) - 1 and hist[imin] >= hist[imin + 1]:
        imin += 1
    rcut = float(edges[min(imin + 1, len(edges) - 1)])
    shell = dist[dist <= rcut]
    if shell.size < 4:
        shell = dist
    mean = float(np.mean(shell))
    return float(math.sqrt(np.mean((shell - mean) ** 2)))


def rho_dicks(sigma_eV: float, dH_eV_per_fu: float, w_sigma: float, w_H: float) -> float:
    """Eq. 9. w from (Hf,Sn,Ti,Zr)O2, not from this campaign's XRD."""
    if w_sigma <= 0 or w_H <= 0 or not math.isfinite(sigma_eV) or not math.isfinite(dH_eV_per_fu):
        return float("nan")
    return float(math.sqrt(0.5 * ((sigma_eV / w_sigma) ** 2 + (dH_eV_per_fu / w_H) ** 2)))


def gs_ao2_per_cation(energy_eV: float, n_cat: int, n_ox: int, e_o2: float) -> float:
    """Align a binary oxide cell onto AO2 per cation (Dicks eq. 8, per cation)."""
    if n_cat < 1:
        raise ValueError("n_cat < 1")
    return energy_eV / n_cat + (n_ox / n_cat - 2.0) * 0.5 * e_o2


def counts_cat_ox(structure: Structure) -> tuple[int, int]:
    n_cat = sum(1 for s in structure if s.specie.symbol not in {"O", "X"})
    n_ox = sum(1 for s in structure if s.specie.symbol == "O")
    return n_cat, n_ox


def drop_dummy(structure: Structure) -> Structure:
    keep = [i for i, s in enumerate(structure) if s.specie.symbol != "X"]
    if len(keep) == len(structure):
        return structure
    return Structure(
        structure.lattice,
        [structure[i].specie.symbol for i in keep],
        [structure[i].frac_coords for i in keep],
    )


def prototype_fluorite(a: float) -> Structure:
    from he_ceramic_fluorite_sqs import fluorite_conventional

    return fluorite_conventional(a, "Zr")


def prototype_rutile(a: float | None = None, c: float | None = None) -> Structure:
    aa, cc = a or RUTILE_AC[0], c or RUTILE_AC[1]
    u = RUTILE_U
    st = Structure.from_spacegroup(
        136,
        Lattice.tetragonal(aa, cc),
        ["Ti", "O"],
        [[0.0, 0.0, 0.0], [u, u, 0.0]],
    )
    return st


def prototype_alpha_pbo2() -> Structure:
    a, b, c = ALPHA_PBO2_ABC
    return Structure.from_spacegroup(
        60,
        Lattice.orthorhombic(a, b, c),
        ["Ti", "O"],
        [list(ALPHA_PBO2_TI), list(ALPHA_PBO2_O)],
    )


def prototype_baddeleyite(cif: Path) -> Structure:
    st = Structure.from_file(str(cif))
    return drop_dummy(st)


def scale_volume_per_cation(proto: Structure, v_per_cat: float) -> Structure:
    n_cat, _ = counts_cat_ox(proto)
    if n_cat < 1:
        raise ValueError("prototype has no cations")
    target = v_per_cat * n_cat
    st = proto.copy()
    if st.volume <= 0:
        raise ValueError("non-positive prototype volume")
    st.scale_lattice(target)
    return st


def json_ready(obj):
    if isinstance(obj, dict):
        return {str(k): json_ready(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [json_ready(v) for v in obj]
    if isinstance(obj, np.generic):
        return obj.item()
    if isinstance(obj, Path):
        return str(obj)
    return obj


def vegard_volume_per_cation(metals: tuple[str, ...], props: dict, cn: int) -> float:
    from he_ceramic_fluorite_sqs import vegard_a

    a = vegard_a(metals, props, cn)
    return (a**3) / 4.0


def supercell_dims_n(
    n_cat_proto: int,
    n_metals: int,
    min_each: int = 1,
    max_cat: int = 40,
    min_cat: int | None = None,
) -> tuple[int, int, int]:
    min_cat = max(n_metals * min_each, int(min_cat or 0))
    hits: list[tuple[int, float, tuple[int, int, int]]] = []
    for nx in range(1, 10):
        for ny in range(1, 10):
            for nz in range(1, 10):
                n_cat = n_cat_proto * nx * ny * nz
                if n_cat % n_metals:
                    continue
                if n_cat < min_cat or n_cat > max_cat:
                    continue
                edges = tuple(sorted((nx, ny, nz), reverse=True))
                hits.append((n_cat, edges[0] / max(edges[2], 1), edges))
    if not hits:
        for nx in range(1, 12):
            for ny in range(1, 12):
                for nz in range(1, 12):
                    n_cat = n_cat_proto * nx * ny * nz
                    if n_cat % n_metals or n_cat < min_cat:
                        continue
                    edges = tuple(sorted((nx, ny, nz), reverse=True))
                    hits.append((n_cat, edges[0] / max(edges[2], 1), edges))
                    if hits:
                        break
    if not hits:
        raise ValueError(f"No supercell for proto={n_cat_proto} n={n_metals}")
    hits.sort(key=lambda t: (t[0], t[1], t[2][0]))
    return hits[0][2]
