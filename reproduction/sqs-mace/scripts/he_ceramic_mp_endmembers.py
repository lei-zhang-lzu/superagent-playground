"""缓存二元氧化物端元 CIF，供 MACE 算 ε_M（每阳离子能量）。

优先级：MP API → 本地 alex_mp_20 最低 E_hull → 仅稀土可搭 C 型 Ia-3。
Yb₂O₃ 应对 mp-2814；结构对了不等于 MACE 能量对（见 re2o3 对照）。

    python scripts/he_ceramic_mp_endmembers.py
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from pymatgen.core import Lattice, Structure
from pymatgen.io.cif import CifWriter

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from he_ceramic_screen import DEFAULT_DATA, load_data  # noqa: E402

DEFAULT_ALEX = ROOT / "data" / "alex_mp_20_bandgap" / "train.csv"
DEFAULT_OUT = ROOT / "data" / "he_ceramic" / "mp_endmembers"
RE_SET = ("Y", "La", "Sm", "Gd", "Dy", "Ho", "Er", "Tm", "Yb", "Lu")
A_Y2O3 = 10.607  # Å, ambient C-type Y2O3
R_O_CN6 = 1.40
R_Y_CN6 = 0.90
# Prefer a compact cell when the MP GS is huge (e.g. Nb2O5, 98 atoms).
MAX_SITES = 48


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=DEFAULT_DATA)
    p.add_argument("--alex", type=Path, default=DEFAULT_ALEX)
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument(
        "--try-mp-api",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Query the Materials Project API when a key is available (default: on).",
    )
    return p.parse_args()


def mp_api_key() -> str:
    env_path = ROOT / ".env"
    if env_path.is_file():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("MP_API_KEY=") and "MP_API_KEY" not in os.environ:
                os.environ["MP_API_KEY"] = line.split("=", 1)[1].strip()
    key = os.environ.get("MP_API_KEY") or os.environ.get("PMG_MAPI_KEY") or ""
    if key:
        return key
    try:
        from pymatgen.core import SETTINGS

        return str(SETTINGS.get("PMG_MAPI_KEY") or "")
    except Exception:
        return ""


def oxide_formula(metal: str, props: dict) -> str:
    return str(props[metal]["oxide"])


def c_type_re2o3(metal: str, a: float) -> Structure:
    """Ia-3 bixbyite (32 cations + 48 O). Wyckoff sites of C-Y2O3."""
    return Structure.from_spacegroup(
        206,
        Lattice.cubic(a),
        [metal, metal, "O"],
        [
            [0.25, 0.25, 0.25],
            [0.9679, 0.0, 0.25],
            [0.3907, 0.1524, 0.3796],
        ],
    )


def ctype_lattice(metal: str, props: dict) -> float:
    r = float(props[metal]["radius_cn6_A"])
    return A_Y2O3 * (r + R_O_CN6) / (R_Y_CN6 + R_O_CN6)


def extract_alex(alex: Path, formulas: set[str]) -> dict[str, dict]:
    import pandas as pd

    if not alex.is_file():
        print(f"No local MP-20 dump at {alex}")
        return {}
    wanted = None
    for chunk in pd.read_csv(
        alex,
        usecols=[
            "material_id",
            "reduced_formula",
            "space_group",
            "num_sites",
            "energy_above_hull",
            "cif",
        ],
        chunksize=80_000,
    ):
        hit = chunk[chunk["reduced_formula"].isin(formulas)]
        if hit.empty:
            continue
        wanted = hit if wanted is None else pd.concat([wanted, hit], ignore_index=True)
    if wanted is None or wanted.empty:
        return {}
    wanted = wanted.sort_values("energy_above_hull")
    out = {}
    for formula, sub in wanted.groupby("reduced_formula"):
        row = sub.iloc[0]
        out[str(formula)] = {
            "material_id": str(row["material_id"]),
            "space_group": str(row["space_group"]),
            "num_sites": int(row["num_sites"]),
            "energy_above_hull": float(row["energy_above_hull"]),
            "cif": str(row["cif"]),
        }
    return out


def _ehull(doc) -> float:
    v = getattr(doc, "energy_above_hull", None)
    return float(v) if v is not None else 1e9


def try_mp_api(formulas: set[str]) -> dict[str, dict]:
    key = mp_api_key()
    if not key:
        print("No MP API key (MP_API_KEY / ~/.pmgrc.yaml). Skipping live MP.")
        return {}
    try:
        from mp_api.client import MPRester
    except ImportError:
        print("mp-api is not installed; skipping live MP (pip install mp-api).")
        return {}
    print("Querying Materials Project API (key not printed).")
    got = {}
    try:
        with MPRester(key) as mpr:
            for formula in sorted(formulas):
                docs = mpr.materials.summary.search(
                    formula=formula,
                    fields=[
                        "material_id",
                        "symmetry",
                        "nsites",
                        "energy_above_hull",
                        "structure",
                        "theoretical",
                    ],
                )
                if not docs:
                    print(f"  MP API miss: {formula}")
                    continue
                # energy_above_hull == 0.0 is valid; do not use `or 1e9`.
                def rank_key(d):
                    return (
                        _ehull(d),
                        int(bool(getattr(d, "theoretical", False))),
                        int(d.nsites or 10**9),
                    )

                docs = sorted(docs, key=rank_key)
                d0 = docs[0]
                if int(d0.nsites or 0) > MAX_SITES:
                    compact = [d for d in docs if int(d.nsites or 0) <= MAX_SITES]
                    if compact:
                        alt = compact[0]
                        print(
                            f"  {formula}: GS {d0.material_id} N={d0.nsites} exceeds "
                            f"{MAX_SITES} atoms; using {alt.material_id} N={alt.nsites} "
                            f"Ehull={_ehull(alt):.4f}"
                        )
                        d0 = alt
                got[formula] = {
                    "material_id": str(d0.material_id),
                    "space_group": str(getattr(d0.symmetry, "symbol", "")),
                    "num_sites": int(d0.nsites),
                    "energy_above_hull": _ehull(d0),
                    "structure": d0.structure,
                }
                print(
                    f"  MP API hit:  {formula:6s}  {d0.material_id}  "
                    f"Ehull={_ehull(d0):.4f}  "
                    f"N={int(d0.nsites)}  {getattr(d0.symmetry, 'symbol', '')}"
                )
    except Exception as exc:
        print(f"MP API query failed ({type(exc).__name__}): {exc}")
        print("Falling back to local MP-20 / C-type.")
        return got
    return got


def main() -> None:
    args = parse_args()
    props = load_data(args.data)["elements"]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    formulas = {oxide_formula(m, props) for m in props}
    index: dict[str, dict] = {}

    api_hits = try_mp_api(formulas) if args.try_mp_api else {}
    alex_hits = extract_alex(args.alex, formulas)

    for metal in props:
        formula = oxide_formula(metal, props)
        valence = int(props[metal]["valence"])
        path = out / f"{metal}_{formula.replace('2', '2')}.cif"
        source = None
        meta: dict = {"metal": metal, "formula": formula, "valence": valence}

        if formula in api_hits:
            st = api_hits[formula]["structure"]
            CifWriter(st).write_file(str(path))
            source = "mp_api"
            meta.update(
                {
                    k: api_hits[formula][k]
                    for k in ("material_id", "space_group", "num_sites", "energy_above_hull")
                }
            )
        elif formula in alex_hits:
            from pymatgen.core import Structure as S

            st = S.from_str(alex_hits[formula]["cif"], fmt="cif")
            CifWriter(st).write_file(str(path))
            source = "alex_mp_20"
            meta.update(
                {
                    k: alex_hits[formula][k]
                    for k in ("material_id", "space_group", "num_sites", "energy_above_hull")
                }
            )
        elif metal in RE_SET:
            a = ctype_lattice(metal, props)
            st = c_type_re2o3(metal, a)
            n_cat = sum(1 for s in st if s.specie.symbol != "O")
            if n_cat != 32:
                raise RuntimeError(f"C-type {metal}2O3 has {n_cat} cations, expected 32")
            CifWriter(st).write_file(str(path))
            source = "c_type_bixbyite"
            meta.update(
                {
                    "prototype": "C-type Ia-3",
                    "a_A": a,
                    "n_cations": n_cat,
                    "n_atoms": len(st),
                    "note": "Fallback; MP API did not return this oxide.",
                }
            )
        else:
            raise SystemExit(f"No end-member structure for {metal} ({formula})")

        meta["source"] = source
        meta["cif"] = path.name
        index[metal] = meta
        print(
            f"{metal:3s} {formula:6s}  {source:18s}  "
            f"{meta.get('material_id', meta.get('prototype', ''))}  "
            f"-> {path.name}"
        )

    (out / "index.json").write_text(json.dumps(index, indent=2), encoding="utf-8")
    print(f"Wrote {out / 'index.json'} ({len(index)} end-members)")
    n_api = sum(1 for v in index.values() if v.get("source") == "mp_api")
    print(f"From live MP API: {n_api}/{len(index)}")


if __name__ == "__main__":
    main()
