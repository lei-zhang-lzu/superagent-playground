"""方案 B：整套 Dicks——四格子 AO2、ΔH vs 二元基态、ρ 可合成。

格子：萤石 / 金红石 / 斜锆 / α-PbO2。计量满氧 AO2（Dicks 原文），不是缺陷萤石。
ρ 的权重来自 (Hf,Sn,Ti,Zr)O2 的 α-PbO2 描述符，不用本工作 XRD 单向标定。
已弛豫的满氧萤石 SQS 可复用，其余格子新建 SQS 并全胞弛豫。

    python scripts/he_ceramic_dicks_search.py
    python scripts/he_ceramic_dicks_search.py --formulas Zr-Hf-Ce-Y-Sm
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from pymatgen.core import Structure
from pymatgen.io.cif import CifWriter

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from he_ceramic_compete_sqs import stable_seed  # noqa: E402
from he_ceramic_dicks_common import (  # noqa: E402
    DICKS_ANCHOR,
    DICKS_ANCHOR_CE,
    LATTICES,
    atom_energies,
    counts_cat_ox,
    drop_dummy,
    gs_ao2_per_cation,
    json_ready,
    merge_props,
    prototype_alpha_pbo2,
    prototype_baddeleyite,
    prototype_fluorite,
    prototype_rutile,
    rho_dicks,
    scale_volume_per_cation,
    sigma_bond_ao,
    sigma_ei_from_atoms,
    supercell_dims_n,
    vegard_volume_per_cation,
)
from he_ceramic_fluorite_sqs import (  # noqa: E402
    cation_bonds_from_structure,
    get_mace,
    parse_metals_token,
    pair_mismatch,
    resolve_device,
    sample_sqs_labels,
    slug,
    structure_energy,
    vegard_a,
)
from he_ceramic_pitike import o2_molecule  # noqa: E402
from he_ceramic_screen import (  # noqa: E402
    DEFAULT_DATA,
    FLUORITE_FORMERS,
    SCREEN_EXCLUDE_DEFAULT,
    experimental_label,
    load_data,
)

AO2_CIFS = ROOT / "outputs" / "he_ceramic_screen" / "fluorite_sqs_ao2" / "cifs"
ENDMEMBERS = ROOT / "data" / "he_ceramic" / "mp_endmembers"
ENDMEMBER_INDEX = ENDMEMBERS / "index.json"
GATE = ROOT / "outputs" / "he_ceramic_screen" / "full_c15_n5" / "ranked_n5_cn8.csv"
DEFAULT_OUT = ROOT / "outputs" / "he_ceramic_screen" / "dicks_search"

PAPER_FORMULAS = (
    "-".join(DICKS_ANCHOR),
    "-".join(DICKS_ANCHOR_CE),
    "Zr-Hf-Ce-Y-Sm",
    "Zr-Hf-Ce-Y-Gd",
    "Zr-Hf-Ce-Y-Dy",
    "Zr-Hf-Ce-Y-Er",
    "Zr-Hf-Ce-Y-Yb",
    "Zr-Hf-Ce-Y-La",
    "Zr-Hf-Ce-Ho-Yb",
    "Zr-Hf-Ce-Y-Ho",
    "Zr-Ce-Y-Yb-Lu",
    "Ce-Y-Sm-Gd-Dy",
)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=DEFAULT_DATA)
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument("--formulas", type=str, default="")
    p.add_argument(
        "--queue-mode",
        choices=("paper", "fill"),
        default="paper",
        help="paper = XRD + Dicks anchor; fill = current JSON pool, Ce-lock pentanaries.",
    )
    p.add_argument("--head", type=int, default=0, help="Extra pass_gate rows by radius_SD_A.")
    p.add_argument("--cn", type=int, default=8)
    p.add_argument("--sqs-trials", type=int, default=400)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--fmax", type=float, default=0.05)
    p.add_argument("--max-steps", type=int, default=80)
    p.add_argument("--device", type=str, default="auto", choices=("auto", "cuda", "cpu"))
    p.add_argument("--model-path", type=Path, default=None)
    p.add_argument("--cifs-only", action="store_true")
    p.add_argument(
        "--lattices",
        type=str,
        default=",".join(LATTICES),
        help="Comma-separated: fluorite,rutile,baddeleyite,alpha_pbo2",
    )
    p.add_argument(
        "--reuse-fluorite",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Reuse existing full-oxygen fluorite SQS relaxed CIFs.",
    )
    return p.parse_args()


def n_F_of(metals: tuple[str, ...]) -> int:
    return sum(1 for m in metals if m in FLUORITE_FORMERS)


def pool_set(data: dict) -> set[str]:
    exclude = set(data.get("_screen_exclude") or SCREEN_EXCLUDE_DEFAULT)
    return {k for k in data["elements"] if k not in exclude}


def in_current_pool(metals: tuple[str, ...], pool: set[str]) -> bool:
    return all(m in pool for m in metals)


def load_queue(args: argparse.Namespace, data: dict) -> list[tuple[str, ...]]:
    if args.formulas:
        return [parse_metals_token(tok) for tok in args.formulas.split(",") if tok.strip()]
    seen: list[tuple[str, ...]] = []
    bag: set[tuple[str, ...]] = set()
    pool = pool_set(data)

    def add(metals: tuple[str, ...]) -> None:
        if metals not in bag:
            bag.add(metals)
            seen.append(metals)

    if args.queue_mode == "paper":
        for tok in PAPER_FORMULAS:
            add(parse_metals_token(tok))
        return seen

    # fill: JSON 11-el pool, Ce-lock pentanaries. No Nb/Mo/W/Lu/Tm, no Sn/Ti.
    if not GATE.is_file():
        raise SystemExit(f"Need {GATE} for --queue-mode fill")
    g = pd.read_csv(GATE)
    if "pass_gate" in g.columns:
        g = g[g["pass_gate"].astype(bool)]
    g = g.copy()
    g["_metals_t"] = g["metals"].map(lambda s: parse_metals_token(str(s)))
    g = g[g["_metals_t"].map(lambda t: in_current_pool(t, pool))]
    g = g.sort_values(["n_F", "radius_SD_A"], ascending=[False, True], kind="mergesort")
    if args.head:
        g = g.head(int(args.head))
    for rec in g.to_dict(orient="records"):
        add(rec["_metals_t"])
    print(
        f"Pool fill {len(seen)}  elements={sorted(pool)}  "
        f"exclude={sorted(set(data.get('_screen_exclude') or SCREEN_EXCLUDE_DEFAULT))}",
        flush=True,
    )
    return seen


def rho_weights(long_df: pd.DataFrame, cache: dict, summary_path: Path) -> tuple[float, float, str | None]:
    """w from Dicks (Hf,Sn,Ti,Zr)O2 α-PbO2. Not from XRD. May live only in cache."""
    anchor_key = "-".join(DICKS_ANCHOR) + "|alpha_pbo2"
    if "dH_eV_per_fu" in long_df.columns:
        hit = long_df[(long_df["is_dicks_anchor"] == 1) & (long_df["kind"] == "alpha_pbo2")]
        if hit.empty:
            hit = long_df[long_df["is_dicks_anchor"] == 1]
        if not hit.empty:
            row = hit.sort_values("dH_eV_per_fu").iloc[0]
            w_s, w_h = float(row["sigma_Ei_eV"]), float(row["dH_eV_per_fu"])
            src = f"{row['metals']}|{row['kind']}"
            if w_h <= 0:
                w_h = max(abs(w_h), 1e-4)
                src += "|abs_dH"
            return w_s, w_h, src
    packed = cache.get(anchor_key) or {}
    if packed.get("ok") and packed.get("sigma_Ei_eV") is not None:
        w_s = float(packed["sigma_Ei_eV"])
        w_h = float(packed["dH_eV_per_fu"])
        src = anchor_key
        if w_h <= 0:
            w_h = max(abs(w_h), 1e-4)
            src += "|abs_dH"
        return w_s, w_h, src
    if summary_path.is_file():
        prev = json.loads(summary_path.read_text(encoding="utf-8"))
        if prev.get("w_sigma_eV") and prev.get("w_H_eV_per_fu"):
            return float(prev["w_sigma_eV"]), float(prev["w_H_eV_per_fu"]), str(prev.get("w_source"))
    return float("nan"), float("nan"), None


def rutile_endmember(metal: str, a: float, c: float) -> Structure:
    st = prototype_rutile(a, c)
    species = [metal if s.specie.symbol != "O" else "O" for s in st]
    return Structure(st.lattice, species, [s.frac_coords for s in st])


def build_lattice(
    kind: str,
    metals: tuple[str, ...],
    props: dict,
    cn: int,
    rng: np.random.Generator,
    n_trials: int,
) -> tuple[Structure, dict]:
    v_cat = vegard_volume_per_cation(metals, props, cn)
    if kind == "fluorite":
        proto = scale_volume_per_cation(prototype_fluorite(vegard_a(metals, props, cn)), v_cat)
    elif kind == "rutile":
        proto = scale_volume_per_cation(prototype_rutile(), v_cat)
    elif kind == "alpha_pbo2":
        proto = scale_volume_per_cation(prototype_alpha_pbo2(), v_cat)
    elif kind == "baddeleyite":
        cif = ENDMEMBERS / "Zr_ZrO2.cif"
        proto = scale_volume_per_cation(prototype_baddeleyite(cif), v_cat)
    else:
        raise ValueError(kind)
    n_cat_proto, _ = counts_cat_ox(proto)
    min_cat = 20 if len(metals) >= 5 else 16
    nx, ny, nz = supercell_dims_n(
        n_cat_proto, len(metals), min_each=2, max_cat=48, min_cat=min_cat
    )
    st = proto.copy()
    st.make_supercell([nx, ny, nz])
    cat_idx = [i for i, s in enumerate(st) if s.specie.symbol != "O"]
    n_cat = len(cat_idx)
    pairs = cation_bonds_from_structure(st, cat_idx)
    labels = sample_sqs_labels(metals, n_cat, pairs, rng, n_trials)
    species = [site.specie.symbol for site in st]
    for i, lab in zip(cat_idx, labels):
        species[i] = lab
    structure = Structure(st.lattice, species, [st[i].frac_coords for i in range(len(st))])
    n_ox = sum(1 for s in structure if s.specie.symbol == "O")
    info = {
        "kind": kind,
        "supercell": [nx, ny, nz],
        "n_cations": n_cat,
        "n_oxygen": n_ox,
        "o_per_cation": n_ox / n_cat,
        "sqs_pair_mismatch": pair_mismatch(labels, pairs, metals),
        "cation_counts": {m: labels.count(m) for m in metals},
    }
    if abs(info["o_per_cation"] - 2.0) > 1e-6:
        raise RuntimeError(f"{kind} O/M={info['o_per_cation']} is not AO2")
    return structure, info


def reuse_fluorite_cif(metals: tuple[str, ...]) -> Path | None:
    path = AO2_CIFS / f"{slug(metals)}_sqs_relaxed.cif"
    return path if path.is_file() else None


def load_endmember_index() -> dict:
    if not ENDMEMBER_INDEX.is_file():
        return {}
    return json.loads(ENDMEMBER_INDEX.read_text(encoding="utf-8"))


def binary_structure(metal: str, index: dict) -> Structure:
    rec = index.get(metal)
    if rec and rec.get("cif"):
        path = ENDMEMBERS / rec["cif"]
        if path.is_file():
            return drop_dummy(Structure.from_file(str(path)))
    if metal == "Ti":
        return rutile_endmember("Ti", 4.593, 2.959)
    if metal == "Sn":
        return rutile_endmember("Sn", 4.737, 3.186)
    if metal == "Ge":
        return rutile_endmember("Ge", 4.40, 2.86)
    if metal == "Pb":
        return rutile_endmember("Pb", 4.95, 3.38)
    raise FileNotFoundError(f"No ground-state binary CIF for {metal}")


def ensure_calc(calc, args):
    if calc is not None:
        return calc
    device = resolve_device(args.device)
    print(f"Loading MACE on {device} …", flush=True)
    return get_mace(device, args.model_path, dtype="float64")


def eval_cell(structure: Structure, calc, relax: bool, args) -> dict:
    if relax:
        e, st_r = structure_energy(structure, calc, True, args.fmax, args.max_steps)
        e2, energies, symbols = atom_energies(st_r, calc)
        e_use = e2
    else:
        st_r = structure
        e_use, energies, symbols = atom_energies(st_r, calc)
    sig = sigma_ei_from_atoms(symbols, energies)
    n_cat, n_ox = counts_cat_ox(st_r)
    return {
        "energy_eV": float(e_use),
        "n_cations": n_cat,
        "n_oxygen": n_ox,
        "o_per_cation": n_ox / n_cat if n_cat else float("nan"),
        "e_per_cation_eV": float(e_use) / n_cat if n_cat else float("nan"),
        "sigma_Ei_eV": sig["sigma_Ei_eV"],
        "sigma_Ei_meV": sig["sigma_Ei_meV"],
        "sigma_bond_A": sigma_bond_ao(st_r),
        "per_species_eV": sig["per_species_eV"],
        "n_atoms": len(st_r),
        "structure": st_r,
    }


def main() -> None:
    try:
        sys.stdout.reconfigure(line_buffering=True)
        sys.stderr.reconfigure(line_buffering=True)
    except Exception:  # noqa: BLE001
        pass
    os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
    import warnings

    warnings.filterwarnings("ignore", message="logm result may be inaccurate")
    args = parse_args()
    data = load_data(args.data)
    props = merge_props(data["elements"])
    experimental = data.get("experimental", {})
    lattices = tuple(x.strip() for x in args.lattices.split(",") if x.strip())
    for kind in lattices:
        if kind not in LATTICES:
            raise SystemExit(f"Unknown lattice {kind}")
    queue = load_queue(args, data)
    out = Path(args.out)
    out = out.resolve() if out.is_absolute() else (ROOT / out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    cif_root = out / "cifs"
    cif_root.mkdir(exist_ok=True)
    print(f"Queue {len(queue)} lattices={lattices} -> {out}", flush=True)

    cache_path = out / "energies.json"
    cache: dict = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.is_file() else {}
    n_need = len(queue) * len(lattices)
    n_cached = sum(
        1
        for metals in queue
        for kind in lattices
        if cache.get(f"{'-'.join(metals)}|{kind}", {}).get("ok")
    )
    print(f"cached {n_cached}/{n_need} cells  remaining {n_need - n_cached}", flush=True)
    gs_path = out / "gs_binaries.json"
    gs: dict = json.loads(gs_path.read_text(encoding="utf-8")) if gs_path.is_file() else {}
    calc = None
    index = load_endmember_index()

    metals_needed = sorted({m for combo in queue for m in combo})
    if not args.cifs_only:
        calc = ensure_calc(calc, args)
        if "O2" not in gs:
            print("Relax O2 molecule (Dicks E(O2) reference)", flush=True)
            o2 = o2_molecule()
            packed = eval_cell(o2, calc, True, args)
            CifWriter(packed["structure"]).write_file(str(cif_root / "O2_relaxed.cif"))
            gs["O2"] = {
                "energy_eV": packed["energy_eV"],
                "n_atoms": packed["n_atoms"],
            }
            gs_path.write_text(json.dumps(json_ready(gs), indent=2), encoding="utf-8")
        e_o2 = float(gs["O2"]["energy_eV"])
        for metal in metals_needed:
            if metal in gs and gs[metal].get("ok"):
                continue
            print(f"GS binary {metal}", flush=True)
            st = binary_structure(metal, index)
            packed = eval_cell(st, calc, True, args)
            CifWriter(packed["structure"]).write_file(str(cif_root / f"gs_{metal}_relaxed.cif"))
            n_cat, n_ox = packed["n_cations"], packed["n_oxygen"]
            eps = gs_ao2_per_cation(packed["energy_eV"], n_cat, n_ox, e_o2)
            gs[metal] = {
                "ok": True,
                "energy_eV": packed["energy_eV"],
                "n_cations": n_cat,
                "n_oxygen": n_ox,
                "eps_AO2_eV_per_cation": eps,
            }
            gs_path.write_text(json.dumps(json_ready(gs), indent=2), encoding="utf-8")
            print(f"  {metal}: ε_AO2={1000*eps:.1f} meV/cat (aligned)", flush=True)
    else:
        e_o2 = float(gs.get("O2", {}).get("energy_eV") or 0.0)

    long_rows = []
    for metals in queue:
        key_m = "-".join(metals)
        missing = [m for m in metals if m not in gs or not gs[m].get("ok")]
        if missing and not args.cifs_only:
            raise SystemExit(f"{key_m}: missing GS ε for {missing}")
        x = 1.0 / len(metals)
        e_ref = None
        if not args.cifs_only:
            e_ref = sum(x * float(gs[m]["eps_AO2_eV_per_cation"]) for m in metals)
        for kind in lattices:
            cache_key = f"{key_m}|{kind}"
            rng = np.random.default_rng(stable_seed(args.seed, *metals, kind))
            reused = False
            if kind == "fluorite" and args.reuse_fluorite:
                existing = reuse_fluorite_cif(metals)
                if existing is not None:
                    structure = drop_dummy(Structure.from_file(str(existing)))
                    info = {
                        "kind": kind,
                        "reused_cif": str(existing.relative_to(ROOT)).replace("\\", "/"),
                        "n_cations": counts_cat_ox(structure)[0],
                        "n_oxygen": counts_cat_ox(structure)[1],
                    }
                    reused = True
                else:
                    structure, info = build_lattice(kind, metals, props, args.cn, rng, args.sqs_trials)
            else:
                structure, info = build_lattice(kind, metals, props, args.cn, rng, args.sqs_trials)
            name = f"{slug(metals)}_{kind}"
            init_path = cif_root / f"{name}_init.cif"
            if not reused:
                CifWriter(structure).write_file(str(init_path))
            row = {
                "metals": key_m,
                "kind": kind,
                "n": len(metals),
                "n_F": n_F_of(metals),
                "exp_label": experimental_label(metals, experimental),
                "is_dicks_anchor": int(tuple(metals) == DICKS_ANCHOR),
                "reused_fluorite": int(reused),
                "n_cations": int(info.get("n_cations") or counts_cat_ox(structure)[0]),
                "n_oxygen": int(info.get("n_oxygen") or counts_cat_ox(structure)[1]),
                "sqs_pair_mismatch": info.get("sqs_pair_mismatch"),
            }
            if args.cifs_only:
                long_rows.append(row)
                continue
            if cache_key in cache and cache[cache_key].get("ok"):
                packed = cache[cache_key]
                print(f"cache {cache_key}  ΔH={packed.get('dH_meV_per_fu'):.1f} meV/f.u.", flush=True)
            else:
                calc = ensure_calc(calc, args)
                packed = eval_cell(structure, calc, relax=not reused, args=args)
                st_r = packed.pop("structure")
                rel_path = cif_root / f"{name}_relaxed.cif"
                CifWriter(st_r).write_file(str(rel_path))
                dH = packed["e_per_cation_eV"] - float(e_ref)
                packed.update(
                    {
                        "ok": True,
                        "dH_eV_per_fu": dH,
                        "dH_meV_per_fu": 1000.0 * dH,
                        "e_ref_eV_per_cation": float(e_ref),
                        "cif_relaxed": str(rel_path.relative_to(ROOT)).replace("\\", "/"),
                        "reused_fluorite": int(reused),
                    }
                )
                cache[cache_key] = json_ready(packed)
                cache_path.write_text(json.dumps(json_ready(cache), indent=2), encoding="utf-8")
                print(
                    f"{cache_key}: ΔH={packed['dH_meV_per_fu']:.1f} meV/f.u.  "
                    f"σEi={packed['sigma_Ei_meV']:.1f} meV  reused={int(reused)}",
                    flush=True,
                )
            row.update({k: packed[k] for k in packed if k != "structure"})
            long_rows.append(row)

    long_df = pd.DataFrame(long_rows)
    long_path = out / "ranked_dicks_long.csv"
    long_df.to_csv(long_path, index=False)

    summary = {
        "n_formulas": len(queue),
        "n_rows": int(len(long_df)),
        "lattices": list(lattices),
        "rho_note": (
            "ρ scaled so (Hf,Sn,Ti,Zr)O2 on α-PbO2 has ρ=1 if that cell finished. "
            "XRD singles are hold-out labels, not w_σ / w_H."
        ),
    }
    if args.cifs_only or "dH_eV_per_fu" not in long_df.columns:
        (out / "summary.json").write_text(json.dumps(json_ready(summary), indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Wrote {long_path} (cifs-only)", flush=True)
        return

    w_sigma, w_H, w_src = rho_weights(long_df, cache, out / "summary.json")
    long_df["rho"] = [
        rho_dicks(float(s), float(h), w_sigma, w_H)
        for s, h in zip(long_df["sigma_Ei_eV"], long_df["dH_eV_per_fu"])
    ]
    long_df.to_csv(long_path, index=False)

    wide_rows = []
    for metals_key, sub in long_df.groupby("metals", sort=False):
        sub = sub.sort_values("rho", kind="mergesort")
        best = sub.iloc[0]
        flu = sub[sub["kind"] == "fluorite"]
        wide = {
            "metals": metals_key,
            "n": int(best["n"]),
            "n_F": int(best["n_F"]),
            "exp_label": best["exp_label"],
            "is_dicks_anchor": int(best["is_dicks_anchor"]),
            "best_kind": best["kind"],
            "best_rho": float(best["rho"]) if best["rho"] == best["rho"] else float("nan"),
            "best_dH_meV_per_fu": float(best["dH_meV_per_fu"]),
            "best_sigma_Ei_meV": float(best["sigma_Ei_meV"]),
            "fluorite_is_best": int(best["kind"] == "fluorite"),
        }
        for kind in lattices:
            hit = sub[sub["kind"] == kind]
            if hit.empty:
                continue
            r = hit.iloc[0]
            wide[f"dH_{kind}_meV"] = float(r["dH_meV_per_fu"])
            wide[f"sigma_{kind}_meV"] = float(r["sigma_Ei_meV"])
            wide[f"rho_{kind}"] = float(r["rho"]) if r["rho"] == r["rho"] else float("nan")
        if not flu.empty:
            r = flu.iloc[0]
            wide["fluorite_dH_minus_best_meV"] = float(r["dH_meV_per_fu"] - best["dH_meV_per_fu"])
        by_h = sub.sort_values("dH_eV_per_fu", kind="mergesort").iloc[0]
        wide["best_kind_dH"] = by_h["kind"]
        wide["best_dH_meV"] = float(by_h["dH_meV_per_fu"])
        wide["fluorite_is_lowest_dH"] = int(by_h["kind"] == "fluorite")
        wide_rows.append(wide)
    wide_df = pd.DataFrame(wide_rows)
    if "best_rho" in wide_df.columns:
        wide_df = wide_df.sort_values("best_rho", kind="mergesort").reset_index(drop=True)
        wide_df.insert(0, "rank_rho", np.arange(1, len(wide_df) + 1))
    wide_path = out / "ranked_dicks.csv"
    wide_df.to_csv(wide_path, index=False)
    summary.update(
        {
            "queue_mode": args.queue_mode,
            "pool": sorted(pool_set(data)),
            "w_sigma_eV": w_sigma,
            "w_H_eV_per_fu": w_H,
            "w_source": w_src,
            "n_fluorite_best": int(wide_df["fluorite_is_best"].sum()) if not wide_df.empty else 0,
            "n_fluorite_lowest_dH": int(wide_df["fluorite_is_lowest_dH"].sum())
            if "fluorite_is_lowest_dH" in wide_df.columns
            else 0,
            "n_done_formulas": int(len(wide_df)),
        }
    )
    (out / "summary.json").write_text(json.dumps(json_ready(summary), indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {wide_path}  {summary}", flush=True)


if __name__ == "__main__":
    main()
