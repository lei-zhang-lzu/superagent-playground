"""Debye sound speed on the Ce-containing 495 charge-compensating fluorite SQS cells.

Default potential is MACE-MPA-0 medium, the same checkpoint as the production
mixing enthalpies. Relaxed-ion finite-difference elastic tensor, Voigt–Reuss–Hill,
then Anderson's mean of one longitudinal and two transverse speeds.
The result is a descriptor. It does not enter pass_gate and does not replace Γ_M.
Pass ``--model medium`` only for the MACE-MP-0 medium checkpoint used by Shen et al.

    python scripts/he_ceramic_sound_velocity.py
    python scripts/he_ceramic_sound_velocity.py --model medium --limit 1
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from pymatgen.core import Structure
from pymatgen.io.ase import AseAtomsAdaptor

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from he_ceramic_fluorite_sqs import get_mace  # noqa: E402

KAPPA = ROOT / "outputs" / "he_ceramic_screen" / "kappa" / "ranked_kappa_n5.csv"
CACHE = ROOT / "outputs" / "he_ceramic_screen" / "fluorite_delta_pyro_ctype" / "energies.json"
SCREEN = ROOT / "outputs" / "he_ceramic_screen"
KAPPA_DIR = ROOT / "outputs" / "he_ceramic_screen" / "kappa"

DELTA_OF_NF = {3: 0.20, 2: 0.30, 1: 0.40}
STRAIN = 0.01
FMAX = 0.05
MAX_STEPS = 40
EV_A3_TO_GPA = 160.21766208
U_PER_A3_TO_G_CM3 = 1.66053906660

# Prefer the production compete folder, then the nf-split archives.
CIF_DIRS = (
    SCREEN / "compete_sqs" / "cifs",
    SCREEN / "compete_sqs_holdout" / "cifs",
    SCREEN / "compete_sqs_c16_nf3" / "cifs",
    SCREEN / "compete_sqs_c16_nf2" / "cifs",
    SCREEN / "compete_sqs_c16_nf1" / "cifs",
    SCREEN / "compete_sqs_c16_nf1_schemeA" / "cifs",
)


def slug(metals: str) -> str:
    return "".join(str(metals).split("-"))


def delta_tag(delta: float) -> str:
    return f"d{delta:.2f}".replace(".", "p")


def resolve_cif(metals: str, n_f: int, cache: dict) -> Path:
    slug_name = slug(metals)
    delta = DELTA_OF_NF[int(n_f)]
    key = f"{slug_name}_sqs|d{delta:.4f}|relax=1"
    hit = cache.get(key) or {}
    recorded = hit.get("cif_relaxed")
    if recorded:
        path = ROOT / recorded
        if path.is_file():
            return path
    name = f"{slug_name}_fluorite_{delta_tag(delta)}_relaxed.cif"
    for folder in CIF_DIRS:
        path = folder / name
        if path.is_file():
            return path
    raise FileNotFoundError(name)


def strain_matrix(index: int, delta: float) -> np.ndarray:
    strain = np.zeros((3, 3))
    pairs = ((0, 0), (1, 1), (2, 2), (1, 2), (0, 2), (0, 1))
    a, b = pairs[index]
    if a == b:
        strain[a, a] = delta
    else:
        strain[a, b] = strain[b, a] = 0.5 * delta
    return strain


def relax_ions(atoms, fmax: float, max_steps: int) -> float:
    from ase.optimize import LBFGS

    dyn = LBFGS(atoms, logfile=None)
    dyn.run(fmax=fmax, steps=max_steps)
    forces = atoms.get_forces()
    return float(np.linalg.norm(forces, axis=1).max())


def elastic_tensor(atoms, calc) -> tuple[np.ndarray, float]:
    """Relaxed-ion C_ij in GPa from central differences of the ASE stress."""
    base = atoms.copy()
    base.calc = calc
    stiffness = np.zeros((6, 6))
    worst = 0.0
    for index in range(6):
        stresses = []
        for sign in (1.0, -1.0):
            trial = base.copy()
            trial.calc = calc
            cell = base.cell.array @ (np.eye(3) + strain_matrix(index, sign * STRAIN))
            trial.set_cell(cell, scale_atoms=True)
            worst = max(worst, relax_ions(trial, FMAX, MAX_STEPS))
            stresses.append(np.asarray(trial.get_stress(voigt=True), dtype=float))
        stiffness[:, index] = (stresses[0] - stresses[1]) / (2.0 * STRAIN)
    stiffness = 0.5 * (stiffness + stiffness.T) * EV_A3_TO_GPA
    return stiffness, worst


def hill_moduli(stiffness: np.ndarray) -> tuple[float, float, bool]:
    c = stiffness
    b_v = (c[0, 0] + c[1, 1] + c[2, 2] + 2.0 * (c[0, 1] + c[0, 2] + c[1, 2])) / 9.0
    g_v = (
        c[0, 0] + c[1, 1] + c[2, 2] - (c[0, 1] + c[0, 2] + c[1, 2]) + 3.0 * (c[3, 3] + c[4, 4] + c[5, 5])
    ) / 15.0
    try:
        compliance = np.linalg.inv(c)
    except np.linalg.LinAlgError:
        return float("nan"), float("nan"), False
    b_r = 1.0 / (compliance[0, 0] + compliance[1, 1] + compliance[2, 2] + 2.0 * (compliance[0, 1] + compliance[0, 2] + compliance[1, 2]))
    g_r = 15.0 / (
        4.0 * (compliance[0, 0] + compliance[1, 1] + compliance[2, 2])
        - 4.0 * (compliance[0, 1] + compliance[0, 2] + compliance[1, 2])
        + 3.0 * (compliance[3, 3] + compliance[4, 4] + compliance[5, 5])
    )
    bulk = 0.5 * (b_v + b_r)
    shear = 0.5 * (g_v + g_r)
    stable = bool(np.isfinite(bulk) and np.isfinite(shear) and shear > 0.0 and bulk + 4.0 * shear / 3.0 > 0.0)
    return float(bulk), float(shear), stable


def debye_speed(atoms, bulk_gpa: float, shear_gpa: float) -> tuple[float, float, float, float]:
    rho_g_cm3 = float(atoms.get_masses().sum() * U_PER_A3_TO_G_CM3 / atoms.get_volume())
    rho = rho_g_cm3 * 1000.0
    shear = shear_gpa * 1e9
    longitudinal_modulus = (bulk_gpa + 4.0 * shear_gpa / 3.0) * 1e9
    v_t = float(np.sqrt(shear / rho))
    v_l = float(np.sqrt(longitudinal_modulus / rho))
    v_a = float((1.0 / 3.0 * (1.0 / v_l**3 + 2.0 / v_t**3)) ** (-1.0 / 3.0))
    return v_l, v_t, v_a, rho_g_cm3


def load_done(path: Path) -> set[str]:
    if not path.is_file():
        return set()
    done = pd.read_csv(path)
    if "metals" not in done.columns:
        return set()
    return set(done["metals"].astype(str))


def append_row(path: Path, row: dict) -> None:
    frame = pd.DataFrame([row])
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, mode="a", header=not path.is_file(), index=False)


def output_path(model: str) -> Path:
    if model == "medium":
        name = "sound_velocity_n5_mp0.csv"
    elif model in {"medium-mpa-0", "mace-mpa-0-medium", "mpa-0"}:
        name = "sound_velocity_n5_mpa.csv"
    else:
        name = "sound_velocity_n5_" + "".join(c if c.isalnum() else "_" for c in model) + ".csv"
    return KAPPA_DIR / name


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--device", default="cuda")
    parser.add_argument(
        "--model",
        default="medium-mpa-0",
        help="MACE name. Default is MACE-MPA-0. 'medium' is MACE-MP-0 medium.",
    )
    args = parser.parse_args()
    out = output_path(args.model)
    kappa = pd.read_csv(KAPPA)
    cache = json.loads(CACHE.read_text(encoding="utf-8"))
    done = load_done(out)
    calc = None
    n_run = 0
    for rec in kappa.itertuples(index=False):
        metals = str(rec.metals)
        if metals in done:
            continue
        if args.limit and n_run >= args.limit:
            break
        if calc is None:
            calc = get_mace(args.device, dtype="float64", model=args.model)
        started = time.perf_counter()
        try:
            cif = resolve_cif(metals, int(rec.n_F), cache)
            structure = Structure.from_file(cif)
            atoms = AseAtomsAdaptor.get_atoms(structure)
            stiffness, max_force = elastic_tensor(atoms, calc)
            bulk, shear, stable = hill_moduli(stiffness)
            if stable:
                v_l, v_t, v_a, rho = debye_speed(atoms, bulk, shear)
            else:
                v_l = v_t = v_a = float("nan")
                rho = float(atoms.get_masses().sum() * U_PER_A3_TO_G_CM3 / atoms.get_volume())
            note = ""
        except Exception as exc:  # noqa: BLE001
            cif = Path(".")
            bulk = shear = v_l = v_t = v_a = rho = max_force = float("nan")
            stable = False
            note = str(exc)
        elapsed = time.perf_counter() - started
        row = {
            "metals": metals,
            "n_F": int(rec.n_F),
            "gamma_M": float(rec.gamma_M),
            "cif": "" if cif == Path(".") else str(cif.relative_to(ROOT)).replace("\\", "/"),
            "n_atoms": 0 if cif == Path(".") else len(atoms),
            "rho_g_cm3": rho,
            "B_GPa": bulk,
            "G_GPa": shear,
            "v_l_m_s": v_l,
            "v_t_m_s": v_t,
            "v_a_m_s": v_a,
            "stable": stable,
            "max_force_eV_A": max_force,
            "seconds": round(elapsed, 2),
            "model": args.model,
            "note": note,
        }
        append_row(out, row)
        n_run += 1
        va_text = "nan" if not np.isfinite(v_a) else f"{v_a:.0f}"
        print(
            f"{n_run} {metals} va={va_text} m/s stable={stable} {elapsed:.1f}s {note}",
            flush=True,
        )


if __name__ == "__main__":
    main()
