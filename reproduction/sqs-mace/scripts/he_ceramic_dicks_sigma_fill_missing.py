"""Relax compensating-δ SQS inits that lack σ_Ei among energy-passers."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pandas as pd
from pymatgen.core import Structure
from pymatgen.io.cif import CifWriter

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from he_ceramic_dicks_common import atom_energies, json_ready, sigma_ei_from_atoms  # noqa: E402
from he_ceramic_fluorite_sqs import get_mace, resolve_device, slug, structure_energy  # noqa: E402

SCREEN = ROOT / "outputs" / "he_ceramic_screen" / "dicks_fluorite_screen" / "ranked_pass_energy_SD.csv"
CIF_DIR = ROOT / "outputs" / "he_ceramic_screen" / "fluorite_delta_pyro_ctype" / "cifs"
CACHE = ROOT / "outputs" / "he_ceramic_screen" / "dicks_sigma" / "energies.json"


def main() -> None:
    os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
    work = pd.read_csv(SCREEN)
    miss = work[work["sigma_Ei_meV"].isna()]
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.is_file() else {}
    device = resolve_device("auto")
    print(f"Missing {len(miss)}  MACE on {device}", flush=True)
    calc = get_mace(device, None, dtype="float64")
    for i, rec in enumerate(miss.to_dict(orient="records"), 1):
        metals = str(rec["metals"])
        key = f"delta_fluorite|{metals}"
        if cache.get(key, {}).get("ok"):
            print(f"cache {key}", flush=True)
            continue
        name = slug(tuple(metals.split("-")))
        init = CIF_DIR / f"{name}_sqs_init.cif"
        if not init.is_file():
            print(f"NO INIT {metals}", flush=True)
            continue
        st = Structure.from_file(str(init))
        _e, st_r = structure_energy(st, calc, True, 0.05, 80)
        rel = CIF_DIR / f"{name}_sqs_relaxed.cif"
        CifWriter(st_r).write_file(str(rel))
        e2, energies, symbols = atom_energies(st_r, calc)
        sig = sigma_ei_from_atoms(symbols, energies)
        n_cat = int(sum(s != "O" for s in symbols))
        n_ox = int(sum(s == "O" for s in symbols))
        packed = {
            "ok": True,
            "source": "delta_fluorite",
            "metals": metals,
            "n_cations": n_cat,
            "n_oxygen": n_ox,
            "o_per_cation": n_ox / n_cat,
            "delta_O": 2.0 - n_ox / n_cat,
            "energy_eV": float(e2),
            "sigma_Ei_eV": sig["sigma_Ei_eV"],
            "sigma_Ei_meV": sig["sigma_Ei_meV"],
            "cif": str(rel.relative_to(ROOT)).replace("\\", "/"),
        }
        cache[key] = json_ready(packed)
        CACHE.write_text(json.dumps(json_ready(cache), indent=2), encoding="utf-8")
        print(
            f"{i}/{len(miss)} {metals}  σ={sig['sigma_Ei_meV']:.1f} meV  O/M={n_ox / n_cat:.2f}",
            flush=True,
        )


if __name__ == "__main__":
    main()
