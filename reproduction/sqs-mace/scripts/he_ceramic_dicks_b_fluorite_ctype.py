"""改方案 B：同一补偿 δ 上萤石 vs 同组成 C 型，ρ 用 kT 与池内 σ 中位数。

不是原文四格子，不用 (Hf,Sn,Ti,Zr)O2 α-PbO2 当权重，不用 XRD 标定。
ΔE = E(萤石) − E(C 型)（每阳离子）；负值 = 萤石更低。
ρ 的焓项铰链：max(ΔE, 0)，萤石已经更低时不平方惩罚。
排序量仍是 radius_SD_A。Yb 算 ρ，不进 ρ 名次。不改 pass_gate。

    python scripts/he_ceramic_dicks_b_fluorite_ctype.py
    python scripts/he_ceramic_dicks_b_fluorite_ctype.py --n-f 3
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from pymatgen.core import Structure
from pymatgen.io.cif import CifWriter

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from he_ceramic_compete_sqs import enumerate_cells  # noqa: E402
from he_ceramic_dicks_common import (  # noqa: E402
    atom_energies,
    counts_cat_ox,
    drop_dummy,
    json_ready,
    rho_dicks,
    sigma_bond_ao,
    sigma_ei_from_atoms,
)
from he_ceramic_fluorite_sqs import (  # noqa: E402
    get_mace,
    parse_metals_token,
    resolve_device,
    slug,
    structure_energy,
)
from he_ceramic_screen import (  # noqa: E402
    DEFAULT_DATA,
    FLUORITE_FORMERS,
    RANK_COL,
    SCREEN_EXCLUDE_DEFAULT,
    experimental_label,
    kT_sinter_meV,
    load_data,
)

GATE = ROOT / "outputs" / "he_ceramic_screen" / "full_c15_n5" / "ranked_n5_cn8.csv"
DELTA_CIFS = ROOT / "outputs" / "he_ceramic_screen" / "fluorite_delta_pyro_ctype" / "cifs"
SIGMA_CSV = ROOT / "outputs" / "he_ceramic_screen" / "dicks_sigma" / "ranked_sigma_ei.csv"
SCREEN_CSV = ROOT / "outputs" / "he_ceramic_screen" / "dicks_fluorite_screen" / "ranked_pool.csv"
DEFAULT_OUT = ROOT / "outputs" / "he_ceramic_screen" / "dicks_b_fluorite_ctype"
COMPETE_DIRS = (
    ROOT / "outputs" / "he_ceramic_screen" / "compete_sqs_c16_nf3" / "cifs",
    ROOT / "outputs" / "he_ceramic_screen" / "compete_sqs" / "cifs",
)
CIF_NAME = re.compile(r"^(.*)_(fluorite|ctype)_d0p(\d+)_(init|relaxed)\.cif$")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=DEFAULT_DATA)
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument("--formulas", type=str, default="")
    p.add_argument("--n-f", type=int, default=0, help="Keep only this n_F (0 = all).")
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--sqs-trials", type=int, default=400)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--cn", type=int, default=8)
    p.add_argument("--fmax", type=float, default=0.05)
    p.add_argument("--max-steps", type=int, default=80)
    p.add_argument("--device", type=str, default="auto", choices=("auto", "cuda", "cpu"))
    p.add_argument("--model-path", type=Path, default=None)
    p.add_argument("--cifs-only", action="store_true")
    return p.parse_args()


def n_F_of(metals: tuple[str, ...]) -> int:
    return sum(1 for m in metals if m in FLUORITE_FORMERS)


def compensating_delta(metals: tuple[str, ...]) -> float:
    n = len(metals)
    return 0.5 * (n - n_F_of(metals)) / n


def pool_set(data: dict) -> set[str]:
    exclude = set(data.get("_screen_exclude") or SCREEN_EXCLUDE_DEFAULT)
    return {k for k in data["elements"] if k not in exclude}


def load_queue(args: argparse.Namespace, data: dict) -> list[tuple[str, ...]]:
    if args.formulas:
        return [parse_metals_token(tok) for tok in args.formulas.split(",") if tok.strip()]
    pool = pool_set(data)
    if not GATE.is_file():
        raise SystemExit(f"Need {GATE}")
    g = pd.read_csv(GATE)
    g = g[g["pass_gate"].astype(bool)].copy()
    g["_t"] = g["metals"].map(lambda s: parse_metals_token(str(s)))
    g = g[g["_t"].map(lambda t: all(m in pool for m in t))]
    if args.n_f:
        g = g[g["_t"].map(n_F_of) == int(args.n_f)]
    g = g.sort_values(["n_F", RANK_COL], ascending=[False, True], kind="mergesort")
    if args.limit:
        g = g.head(int(args.limit))
    queue = [rec["_t"] for rec in g.to_dict(orient="records")]
    print(
        f"Queue {len(queue)}  pool={sorted(pool)}  n_F={args.n_f or 'all'}",
        flush=True,
    )
    return queue


def descriptor_map() -> dict[str, dict]:
    out: dict[str, dict] = {}
    if GATE.is_file():
        for rec in pd.read_csv(GATE).to_dict(orient="records"):
            out[str(rec.get("metals") or "")] = rec
    return out


def screen_map() -> dict[str, dict]:
    if not SCREEN_CSV.is_file():
        return {}
    return {str(r["metals"]): r for r in pd.read_csv(SCREEN_CSV).to_dict(orient="records")}


def w_sigma_from_scheme_a(queue: list[tuple[str, ...]]) -> float:
    if not SIGMA_CSV.is_file():
        return float("nan")
    df = pd.read_csv(SIGMA_CSV)
    df = df[df["source"] == "delta_fluorite"]
    keys = {"-".join(m) for m in queue}
    hit = df[df["metals"].isin(keys)]["sigma_Ei_meV"].dropna()
    if hit.empty:
        hit = df["sigma_Ei_meV"].dropna()
    return float(hit.median()) if len(hit) else float("nan")


def actual_delta(structure: Structure) -> float:
    n_cat, n_ox = counts_cat_ox(structure)
    if n_cat < 1:
        return float("nan")
    return 2.0 - n_ox / n_cat


def delta_close(got: float, want: float, tol: float = 0.03) -> bool:
    return got == got and abs(float(got) - float(want)) <= tol


def find_compete_cif(metals: tuple[str, ...], proto: str, want: float, stage: str) -> Path | None:
    name = slug(metals)
    hits: list[tuple[float, Path]] = []
    for folder in COMPETE_DIRS:
        if not folder.is_dir():
            continue
        for path in folder.glob(f"{name}_{proto}_d0p*_{stage}.cif"):
            mm = CIF_NAME.match(path.name)
            if not mm:
                continue
            dtag = int(mm.group(3)) / 100.0
            if delta_close(dtag, want):
                hits.append((abs(dtag - want), path))
    if not hits:
        return None
    hits.sort(key=lambda t: t[0])
    return hits[0][1]


def find_fluorite_cif(metals: tuple[str, ...], want: float, relaxed: bool) -> Path | None:
    stage = "relaxed" if relaxed else "init"
    found = find_compete_cif(metals, "fluorite", want, stage)
    if found is not None:
        return found
    path = DELTA_CIFS / f"{slug(metals)}_sqs_{stage}.cif"
    if not path.is_file():
        return None
    if relaxed:
        st = drop_dummy(Structure.from_file(str(path)))
        if not delta_close(actual_delta(st), want):
            return None
    return path


def find_ctype_cif(metals: tuple[str, ...], want: float, relaxed: bool) -> Path | None:
    return find_compete_cif(metals, "ctype", want, "relaxed" if relaxed else "init")


def build_cell(
    metals: tuple[str, ...],
    proto: str,
    delta: float,
    props: dict,
    args: argparse.Namespace,
) -> Structure:
    rec = {"metals": "-".join(metals), "formula": "(" + "".join(metals) + ")O2-d"}
    batch = enumerate_cells(
        rec, props, (proto,), (delta,), args.cn, args.seed, args.sqs_trials
    )
    if not batch:
        raise RuntimeError(f"No {proto} cell for {metals} δ={delta}")
    return drop_dummy(batch[0][1])


def eval_structure(structure: Structure, calc, relax: bool, args) -> dict:
    st = drop_dummy(structure)
    if relax:
        _e, st = structure_energy(st, calc, True, args.fmax, args.max_steps)
    e_use, energies, symbols = atom_energies(st, calc)
    sig = sigma_ei_from_atoms(symbols, energies)
    n_cat, n_ox = counts_cat_ox(st)
    return {
        "ok": True,
        "energy_eV": float(e_use),
        "n_cations": n_cat,
        "n_oxygen": n_ox,
        "o_per_cation": n_ox / n_cat if n_cat else float("nan"),
        "delta_O": 2.0 - n_ox / n_cat if n_cat else float("nan"),
        "e_per_cation_eV": float(e_use) / n_cat if n_cat else float("nan"),
        "sigma_Ei_eV": sig["sigma_Ei_eV"],
        "sigma_Ei_meV": sig["sigma_Ei_meV"],
        "sigma_bond_A": sigma_bond_ao(st),
        "per_species_eV": sig["per_species_eV"],
        "n_atoms": len(st),
        "structure": st,
    }


def attach_wide(long_df: pd.DataFrame, desc: dict, experimental: dict, scr: dict, w_sigma: float, w_H: float) -> pd.DataFrame:
    rows = []
    for metals_key, sub in long_df.groupby("metals", sort=False):
        by_p = {str(r["kind"]): r for _, r in sub.iterrows()}
        flu = by_p.get("fluorite")
        cty = by_p.get("ctype")
        metals = parse_metals_token(str(metals_key))
        gate = desc.get(str(metals_key), {})
        screen = scr.get(str(metals_key), {})
        e_f = float(flu["e_per_cation_eV"]) if flu is not None and flu.get("e_per_cation_eV") == flu.get("e_per_cation_eV") else float("nan")
        e_c = float(cty["e_per_cation_eV"]) if cty is not None and cty.get("e_per_cation_eV") == cty.get("e_per_cation_eV") else float("nan")
        d_e = e_f - e_c if e_f == e_f and e_c == e_c else float("nan")
        s_f = float(flu["sigma_Ei_eV"]) if flu is not None and flu.get("sigma_Ei_eV") == flu.get("sigma_Ei_eV") else float("nan")
        s_c = float(cty["sigma_Ei_eV"]) if cty is not None and cty.get("sigma_Ei_eV") == cty.get("sigma_Ei_eV") else float("nan")
        d_f = max(d_e, 0.0) if d_e == d_e else float("nan")
        d_c = max(-d_e, 0.0) if d_e == d_e else float("nan")
        rho_f = rho_dicks(s_f, d_f, w_sigma, w_H)
        rho_c = rho_dicks(s_c, d_c, w_sigma, w_H)
        if rho_f == rho_f and rho_c == rho_c:
            winner_rho = "fluorite" if rho_f < rho_c else ("ctype" if rho_c < rho_f else "tie")
        else:
            winner_rho = ""
        if d_e == d_e:
            winner_e = "fluorite" if d_e < 0 else ("ctype" if d_e > 0 else "tie")
        else:
            winner_e = ""
        rec = {
            "metals": metals_key,
            "n": len(metals),
            "n_F": n_F_of(metals),
            "radius_SD_A": gate.get("radius_SD_A"),
            "delta_r_pct": gate.get("delta_r_pct"),
            "exp_label": experimental_label(metals, experimental),
            "has_Yb": int("Yb" in metals),
            "rank_eligible": "Yb" not in metals,
            "delta_O": compensating_delta(metals),
            "e_fluorite_eV_per_cation": e_f,
            "e_ctype_eV_per_cation": e_c,
            "deltaE_F_minus_C_meV_per_cation": 1000.0 * d_e if d_e == d_e else float("nan"),
            "sigma_fluorite_meV": 1000.0 * s_f if s_f == s_f else float("nan"),
            "sigma_ctype_meV": 1000.0 * s_c if s_c == s_c else float("nan"),
            "dE_threat_fluorite_meV": 1000.0 * d_f if d_f == d_f else float("nan"),
            "dE_threat_ctype_meV": 1000.0 * d_c if d_c == d_c else float("nan"),
            "rho_fluorite": rho_f,
            "rho_ctype": rho_c,
            "winner_energy": winner_e,
            "winner_rho": winner_rho,
            "fluorite_wins_rho": int(winner_rho == "fluorite") if winner_rho else float("nan"),
            "pass_energy": screen.get("pass_energy"),
            "w_sigma_eV": w_sigma,
            "w_H_eV": w_H,
            "paired": int(flu is not None and cty is not None and e_f == e_f and e_c == e_c),
        }
        rows.append(rec)
    wide = pd.DataFrame(rows)
    if wide.empty:
        return wide
    wide = wide.sort_values(
        ["paired", RANK_COL],
        ascending=[False, True],
        kind="mergesort",
    ).reset_index(drop=True)
    wide.insert(0, "rank_SD", np.arange(1, len(wide) + 1))
    rho_ok = wide[wide["rank_eligible"] & wide["paired"].astype(bool)].sort_values(
        "rho_fluorite", kind="mergesort"
    )
    rho_map = {m: i for i, m in enumerate(rho_ok["metals"].tolist(), start=1)}
    wide["rank_rho_F"] = wide["metals"].map(rho_map)
    return wide


def write_tables(
    out: Path,
    long_rows: list[dict],
    desc: dict,
    experimental: dict,
    scr: dict,
    w_sigma: float,
    w_H: float,
) -> pd.DataFrame:
    long_df = pd.DataFrame(long_rows)
    slim = long_df.drop(columns=["per_species_eV"], errors="ignore")
    slim.to_csv(out / "ranked_b2_long.csv", index=False)
    wide = attach_wide(long_df, desc, experimental, scr, w_sigma, w_H)
    if not wide.empty:
        wide.to_csv(out / "ranked_b2.csv", index=False)
        paired = wide[wide["paired"].astype(bool)]
        xrd = paired[paired["exp_label"].isin(("single_phase", "multi_phase"))]
        if not xrd.empty:
            xrd.to_csv(out / "xrd_holdout.csv", index=False)
    return wide


def main() -> None:
    try:
        sys.stdout.reconfigure(line_buffering=True)
        sys.stderr.reconfigure(line_buffering=True)
    except Exception:  # noqa: BLE001
        pass
    os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
    warnings.filterwarnings("ignore", message="logm result may be inaccurate")
    args = parse_args()
    data = load_data(args.data)
    props = data["elements"]
    experimental = data.get("experimental", {})
    desc = descriptor_map()
    scr = screen_map()
    queue = load_queue(args, data)
    out = Path(args.out)
    out = out.resolve() if out.is_absolute() else (ROOT / out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    cif_root = out / "cifs"
    cif_root.mkdir(exist_ok=True)

    w_H = kT_sinter_meV() / 1000.0
    w_sigma = w_sigma_from_scheme_a(queue) / 1000.0
    print(
        f"w_H={1000*w_H:.1f} meV (1000 C hold)  "
        f"w_σ={1000*w_sigma:.1f} meV (pool compensating-δ fluorite median)",
        flush=True,
    )

    cache_path = out / "energies.json"
    cache: dict = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.is_file() else {}
    n_need = len(queue) * 2
    n_cached = sum(
        1
        for metals in queue
        for kind in ("fluorite", "ctype")
        if cache.get(f"{'-'.join(metals)}|{kind}", {}).get("ok")
    )
    print(f"cached {n_cached}/{n_need} cells  remaining {n_need - n_cached}", flush=True)

    calc = None
    long_rows: list[dict] = []

    def ensure_calc():
        nonlocal calc
        if calc is None:
            device = resolve_device(args.device)
            print(f"Loading MACE on {device} …", flush=True)
            calc = get_mace(device, args.model_path, dtype="float64")
        return calc

    for i, metals in enumerate(queue, start=1):
        key_m = "-".join(metals)
        want = compensating_delta(metals)
        meta = desc.get(key_m, {})
        for kind in ("fluorite", "ctype"):
            cache_key = f"{key_m}|{kind}"
            name = f"{slug(metals)}_{kind}_d{want:.2f}".replace(".", "p")
            row = {
                "metals": key_m,
                "kind": kind,
                "n": len(metals),
                "n_F": n_F_of(metals),
                "radius_SD_A": meta.get("radius_SD_A"),
                "exp_label": experimental_label(metals, experimental),
                "has_Yb": int("Yb" in metals),
                "rank_eligible": int("Yb" not in metals),
                "delta_O_nominal": want,
            }
            if cache_key in cache and cache[cache_key].get("ok"):
                packed = dict(cache[cache_key])
                row.update({k: packed[k] for k in packed if k != "structure"})
                long_rows.append(row)
                if i == 1 or i % 20 == 0:
                    print(f"cache {i}/{len(queue)} {cache_key}", flush=True)
                continue
            relaxed_cif = (
                find_fluorite_cif(metals, want, True)
                if kind == "fluorite"
                else find_ctype_cif(metals, want, True)
            )
            init_cif = (
                find_fluorite_cif(metals, want, False)
                if kind == "fluorite"
                else find_ctype_cif(metals, want, False)
            )
            if args.cifs_only:
                if relaxed_cif is None and init_cif is None:
                    st = build_cell(metals, kind, want, props, args)
                    CifWriter(st).write_file(str(cif_root / f"{name}_init.cif"))
                    print(f"init {name}  {len(st)} atoms", flush=True)
                long_rows.append(row)
                continue
            need_relax = relaxed_cif is None
            if relaxed_cif is not None:
                st = drop_dummy(Structure.from_file(str(relaxed_cif)))
                src = str(relaxed_cif.relative_to(ROOT)).replace("\\", "/")
            elif init_cif is not None:
                st = drop_dummy(Structure.from_file(str(init_cif)))
                src = str(init_cif.relative_to(ROOT)).replace("\\", "/")
            else:
                st = build_cell(metals, kind, want, props, args)
                init_path = cif_root / f"{name}_init.cif"
                CifWriter(st).write_file(str(init_path))
                src = str(init_path.relative_to(ROOT)).replace("\\", "/")
            if not delta_close(actual_delta(st), want) and not need_relax:
                print(f"skip O/M {src} δ={actual_delta(st):.3f} want={want:.3f}", flush=True)
                long_rows.append(row)
                continue
            calc = ensure_calc()
            packed = eval_structure(st, calc, relax=need_relax, args=args)
            st_r = packed.pop("structure")
            rel_path = cif_root / f"{name}_relaxed.cif"
            CifWriter(st_r).write_file(str(rel_path))
            packed.update(
                {
                    "ok": True,
                    "kind": kind,
                    "metals": key_m,
                    "reused_relaxed": int(not need_relax),
                    "cif_src": src,
                    "cif_relaxed": str(rel_path.relative_to(ROOT)).replace("\\", "/"),
                }
            )
            cache[cache_key] = json_ready(packed)
            cache_path.write_text(json.dumps(json_ready(cache), indent=2), encoding="utf-8")
            row.update({k: packed[k] for k in packed if k != "structure"})
            long_rows.append(row)
            print(
                f"{i}/{len(queue)} {cache_key}  "
                f"σ={packed['sigma_Ei_meV']:.1f} meV  "
                f"O/M={packed['o_per_cation']:.2f}  "
                f"{'SP' if not need_relax else 'relax'}  {packed['n_atoms']} at",
                flush=True,
            )
            write_tables(out, long_rows, desc, experimental, scr, w_sigma, w_H)

        if i % 5 == 0 or i == len(queue):
            write_tables(out, long_rows, desc, experimental, scr, w_sigma, w_H)

    wide = write_tables(out, long_rows, desc, experimental, scr, w_sigma, w_H)
    n_pair = int(wide["paired"].sum()) if not wide.empty else 0
    n_f_win = int((wide["winner_energy"] == "fluorite").sum()) if not wide.empty else 0
    n_rho_f = int((wide["winner_rho"] == "fluorite").sum()) if not wide.empty else 0
    summary = {
        "n_queue": len(queue),
        "n_cells": int(len(long_rows)),
        "n_paired": n_pair,
        "n_winner_energy_fluorite": n_f_win,
        "n_winner_rho_fluorite": n_rho_f,
        "kT_meV": 1000.0 * w_H,
        "w_sigma_meV": 1000.0 * w_sigma,
        "w_note": (
            "w_H = k_B T at 1000 C hold. "
            "w_σ = median compensating-δ fluorite σ_Ei in the 11-el pool (scheme A). "
            "Not fitted to XRD. ΔE_threat = max(E_self - E_other, 0) per cation. "
            "Lattices: same-composition defect fluorite vs C-type at compensating δ. "
            "Unmix-to-RE2O3 is not this ρ. Four-lattice Dicks remains in dicks_search/."
        ),
        "rank": f"Primary: {RANK_COL} ascending. Secondary: ρ_fluorite, Yb excluded.",
        "not_rewriting_pass_gate": True,
        "xrd_holdout": True,
    }
    (out / "summary.json").write_text(
        json.dumps(json_ready(summary), indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(json_ready(summary), indent=2, ensure_ascii=True), flush=True)
    print(f"Wrote {out}", flush=True)


if __name__ == "__main__":
    main()
