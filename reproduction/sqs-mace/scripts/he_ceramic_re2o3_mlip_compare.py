"""只比 10 个 C 型 RE₂O₃ 的 ε_M：MACE-MPA-0 vs CHGNet。

不重跑 SQS 库。仅当第二套势上 |ε_Yb−其它 C 型中位数| ≤ 门槛才允许换势。
La 的 MP 基态是 A 型，这里仍用搭的 Ia-3，保证十个结构同构。

    python scripts/he_ceramic_re2o3_mlip_compare.py
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from pymatgen.core import Structure

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from he_ceramic_fluorite_sqs import resolve_device, structure_energy  # noqa: E402
from he_ceramic_mp_endmembers import (  # noqa: E402
    DEFAULT_OUT as ENDMEMBER_DIR,
    RE_SET,
    c_type_re2o3,
    ctype_lattice,
)
from he_ceramic_screen import DEFAULT_DATA, load_data  # noqa: E402

DEFAULT_MACE_CACHE = (
    ROOT / "outputs" / "he_ceramic_screen" / "emix_surrogate" / "sqs_mace" / "endmember_energies.json"
)
DEFAULT_OUT = ROOT / "outputs" / "he_ceramic_screen" / "mlip_compare_re2o3"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=DEFAULT_DATA)
    p.add_argument("--endmember-dir", type=Path, default=ENDMEMBER_DIR)
    p.add_argument("--mace-cache", type=Path, default=DEFAULT_MACE_CACHE)
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument("--fmax", type=float, default=0.05)
    p.add_argument("--max-steps", type=int, default=80)
    p.add_argument("--yb-bias-max", type=float, default=1.5)
    p.add_argument("--device", type=str, default="auto", choices=("auto", "cuda", "cpu"))
    return p.parse_args()


def load_ctype_structure(metal: str, index: dict, end_dir: Path, props: dict):
    meta = index[metal]
    sg = str(meta.get("space_group") or "")
    if "Ia" in sg or "Ia-3" in sg:
        st = Structure.from_file(str(end_dir / meta["cif"]))
        return st, {
            "structure_source": "mp_cif_Ia-3",
            "material_id": meta.get("material_id"),
            "space_group": sg,
        }
    # La (A-type GS) and any non-C-type: isostructural C-type for this test only.
    a = ctype_lattice(metal, props)
    st = c_type_re2o3(metal, a)
    return st, {
        "structure_source": "constructed_C-type_Ia-3",
        "material_id": meta.get("material_id"),
        "space_group": "Ia-3 (constructed; MP GS is " + sg + ")",
        "note": "Not the MP ground state; used only for isostructural ε comparison.",
    }


def get_chgnet(device: str):
    from chgnet.model.dynamics import CHGNetCalculator

    print(f"Loading CHGNet on {device}")
    return CHGNetCalculator(use_device=device)


def yb_delta(eps: dict[str, float]) -> tuple[float | None, float | None]:
    others = [eps[m] for m in eps if m != "Yb"]
    if "Yb" not in eps or not others:
        return None, None
    med = float(np.median(others))
    return float(eps["Yb"] - med), med


def main() -> None:
    args = parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    props = load_data(args.data)["elements"]
    index = json.loads((args.endmember_dir / "index.json").read_text(encoding="utf-8"))
    mace_cache = {}
    if args.mace_cache.is_file():
        raw = json.loads(args.mace_cache.read_text(encoding="utf-8"))
        for metal in RE_SET:
            rec = raw.get(f"{metal}_mp_ctype")
            if rec:
                mace_cache[metal] = float(rec["e_per_cation_eV"])

    device = resolve_device(args.device)
    calc = get_chgnet(device)

    rows = []
    for metal in RE_SET:
        st, src = load_ctype_structure(metal, index, args.endmember_dir, props)
        print(f"CHGNet relax {metal}2O3 ({src['structure_source']}, {len(st)} atoms) …")
        e, st_r = structure_energy(st, calc, True, args.fmax, args.max_steps)
        n_cat = sum(1 for s in st_r if s.specie.symbol != "O")
        eps = e / n_cat
        rows.append(
            {
                "metal": metal,
                "formula": f"{metal}2O3",
                "n_atoms": len(st_r),
                "n_cations": n_cat,
                "chgnet_energy_eV": e,
                "chgnet_e_per_cation_eV": eps,
                "mace_e_per_cation_eV": mace_cache.get(metal),
                **src,
            }
        )
        print(f"  ε_CHGNet={eps:.4f} eV/cation  ε_MACE={mace_cache.get(metal)}")

    df = pd.DataFrame(rows)
    chg = {r["metal"]: r["chgnet_e_per_cation_eV"] for r in rows}
    mace_ia3 = {
        r["metal"]: r["mace_e_per_cation_eV"]
        for r in rows
        if r["mace_e_per_cation_eV"] is not None and "constructed" not in r["structure_source"]
    }
    d_chg, med_chg = yb_delta(chg)
    d_mace, med_mace = yb_delta(mace_ia3) if mace_ia3 else (None, None)
    switch = d_chg is not None and abs(d_chg) <= args.yb_bias_max

    df["chgnet_minus_median_other"] = df["chgnet_e_per_cation_eV"] - med_chg if med_chg is not None else np.nan
    df.to_csv(out / "ctype_re2o3_eps.csv", index=False)

    summary = {
        "second_mlip": "CHGNet",
        "n_oxides": len(RE_SET),
        "protocol": "hydrostatic LBFGS fmax=0.05, max_steps=80, same as MACE SQS end-members",
        "sqs_rerun": False,
        "yb_bias_max_eV_per_cation": args.yb_bias_max,
        "chgnet_median_other_RE_eV_per_cation": med_chg,
        "chgnet_Yb_delta_eV_per_cation": d_chg,
        "mace_median_other_RE_eV_per_cation": med_mace,
        "mace_Yb_delta_eV_per_cation": d_mace,
        "allow_switch_mlip_and_rerun_sqs": switch,
        "verdict": (
            "CHGNet brings |Δε_Yb| within gate. SQS+E_mix may be recomputed with CHGNet."
            if switch
            else "CHGNet does not fix Yb. Do NOT switch MLIP or rerun the SQS library."
        ),
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print("\nC-type RE2O3 ε (eV/cation):")
    print(
        df[
            [
                "metal",
                "structure_source",
                "chgnet_e_per_cation_eV",
                "mace_e_per_cation_eV",
                "chgnet_minus_median_other",
            ]
        ].to_string(index=False)
    )
    print(f"\nCHGNet  Δε_Yb={d_chg}  median others={med_chg}")
    print(f"MACE    Δε_Yb={d_mace}  median others={med_mace}")
    print(f"allow_switch_mlip_and_rerun_sqs={switch}")
    print(summary["verdict"])
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
