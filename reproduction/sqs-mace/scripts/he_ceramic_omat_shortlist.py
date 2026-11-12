"""第二势短名单：MACE-OMAT-0 对照满氧 E_mix，不替换生产表。

生产库仍是 MACE-MPA-0 medium（硬门 495 条，无 Nb）。本脚本只对
XRD 核对 + Γ_M 前十做第二势短名单，用同一套 init CIF 在
medium-omat-0 上重新全胞弛豫端元 Φ^F 与 SQS，比较符号和量级。

不重跑生产库，不换 CHGNet，不停 ComfyUI。

    python scripts/he_ceramic_omat_shortlist.py
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from pymatgen.core import Structure
from pymatgen.io.cif import CifWriter

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from he_ceramic_fluorite_sqs import (  # noqa: E402
    get_mace,
    parse_metals_token,
    resolve_device,
    slug,
    structure_energy,
)
from he_ceramic_screen import T_SINTER_K  # noqa: E402

KAPPA = ROOT / "outputs" / "he_ceramic_screen" / "kappa" / "ranked_kappa_n5.csv"
EMIX = ROOT / "outputs" / "he_ceramic_screen" / "fluorite_sqs_ao2" / "ranked_emix.csv"
SQS_CIFS = ROOT / "outputs" / "he_ceramic_screen" / "fluorite_sqs_ao2" / "cifs"
PITIKE_CIFS = ROOT / "outputs" / "he_ceramic_screen" / "pitike" / "cifs"
DEFAULT_OUT = ROOT / "outputs" / "he_ceramic_screen" / "omat_shortlist"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--kappa", type=Path, default=KAPPA)
    p.add_argument("--emix", type=Path, default=EMIX)
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument("--gamma-head", type=int, default=10)
    p.add_argument("--nb-floor", type=int, default=5)
    p.add_argument("--model", type=str, default="medium-omat-0")
    p.add_argument("--fmax", type=float, default=0.05)
    p.add_argument("--max-steps", type=int, default=80)
    p.add_argument("--device", type=str, default="auto", choices=("auto", "cuda", "cpu"))
    p.add_argument("--t-sinter", type=float, default=T_SINTER_K)
    return p.parse_args()


def cation_counts(st: Structure) -> tuple[int, dict[str, int]]:
    cats = [s.specie.symbol for s in st if s.specie.symbol != "O"]
    return len(cats), dict(Counter(cats))


def build_shortlist(kappa: Path, emix: Path, gamma_head: int, nb_floor: int) -> pd.DataFrame:
    k = pd.read_csv(kappa)
    e = pd.read_csv(emix)
    e["metals"] = e["metals"].astype(str)
    k["metals"] = k["metals"].astype(str)
    m = k.merge(
        e[["metals", "E_mix_meV_per_cation", "cif_init", "n_cations"]],
        on="metals",
        how="left",
    )
    chunks = []
    chunks.append(m.sort_values("rank_kappa").head(int(gamma_head)).assign(role="gamma_head"))
    xrd = m[m["exp_label"].isin(("single_phase", "multi_phase"))].copy()
    xrd["role"] = np.where(xrd["exp_label"] == "single_phase", "xrd_single", "xrd_multi")
    chunks.append(xrd)
    nb = m[m["metals"].str.contains("Nb")].sort_values("E_mix_meV_per_cation").head(int(nb_floor))
    chunks.append(nb.assign(role="nb_emix_floor"))
    df = pd.concat(chunks, ignore_index=True)
    df["role"] = df.groupby("metals")["role"].transform(lambda s: "+".join(dict.fromkeys(s)))
    df = df.drop_duplicates("metals", keep="first").reset_index(drop=True)
    df["queue_rank"] = np.arange(1, len(df) + 1)
    return df


def main() -> None:
    try:
        sys.stdout.reconfigure(line_buffering=True)
        sys.stderr.reconfigure(line_buffering=True)
    except Exception:  # noqa: BLE001
        pass
    os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
    args = parse_args()
    out = Path(args.out)
    out = out.resolve() if out.is_absolute() else (ROOT / out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    cif_root = out / "cifs"
    cif_root.mkdir(exist_ok=True)

    queue = build_shortlist(args.kappa, args.emix, args.gamma_head, args.nb_floor)
    queue.to_csv(out / "queue.csv", index=False)
    metals_needed: list[str] = sorted({m for rec in queue.to_dict("records") for m in parse_metals_token(str(rec["metals"]))})
    print(f"Shortlist {len(queue)} formulas, {len(metals_needed)} endmembers -> {out}", flush=True)

    cache_path = out / "energies.json"
    cache: dict = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.is_file() else {}
    phi_cache: dict = dict(cache.get("phi_fluorite") or {})

    device = resolve_device(args.device)
    print(f"Loading {args.model} on {device} (production MPA-0 table is not overwritten)", flush=True)
    calc = get_mace(device, model_path=None, dtype="float64", model=args.model)

    phi: dict[str, float] = {}
    for metal in metals_needed:
        if metal in phi_cache and phi_cache[metal].get("relaxed"):
            phi[metal] = float(phi_cache[metal]["e_fluorite_eV_per_cation"])
            print(f"cache Φ {metal} = {phi[metal]:.6f} eV/cat", flush=True)
            continue
        init = PITIKE_CIFS / f"endmember_{metal}_fluorite.cif"
        if not init.is_file():
            raise SystemExit(f"Missing Pitike fluorite init CIF: {init}")
        st = Structure.from_file(str(init))
        n_cat, _ = cation_counts(st)
        e, st_r = structure_energy(st, calc, True, args.fmax, args.max_steps)
        CifWriter(st_r).write_file(str(cif_root / f"endmember_{metal}_fluorite_omat.cif"))
        eps = float(e / n_cat)
        phi[metal] = eps
        phi_cache[metal] = {
            "e_fluorite_eV_per_cation": eps,
            "energy_eV": float(e),
            "n_cations": n_cat,
            "relaxed": True,
        }
        cache["phi_fluorite"] = phi_cache
        cache_path.write_text(json.dumps(cache, indent=2), encoding="utf-8")
        print(f"Φ^F {metal} = {eps:.6f} eV/cat  ({args.model})", flush=True)

    rows = []
    for rec in queue.to_dict(orient="records"):
        metals = parse_metals_token(str(rec["metals"]))
        key = "-".join(metals)
        name = slug(metals)
        packed_key = f"sqs:{key}"
        mpa = rec.get("E_mix_meV_per_cation")
        row = {
            "queue_rank": rec.get("queue_rank"),
            "role": rec.get("role"),
            "metals": key,
            "formula": rec.get("formula"),
            "n_F": rec.get("n_F"),
            "rank_kappa": rec.get("rank_kappa"),
            "exp_label": rec.get("exp_label"),
            "E_mix_mpa_meV_per_cation": float(mpa) if pd.notna(mpa) else None,
            "has_Yb": int("Yb" in metals),
            "has_Nb": int("Nb" in metals),
        }
        if packed_key in cache and cache[packed_key].get("relaxed"):
            row.update(cache[packed_key])
            rows.append(row)
            print(f"cache {key}  OMAT E_mix={row['E_mix_omat_meV_per_cation']:.1f}", flush=True)
            continue
        init = SQS_CIFS / f"{name}_sqs_init.cif"
        if not init.is_file():
            raise SystemExit(f"Missing SQS init CIF: {init}")
        st = Structure.from_file(str(init))
        n_cat, counts = cation_counts(st)
        e_ref = sum(int(counts[m]) * phi[m] for m in metals)
        e, st_r = structure_energy(st, calc, True, args.fmax, args.max_steps)
        rel = cif_root / f"{name}_sqs_omat.cif"
        CifWriter(st_r).write_file(str(rel))
        e_mix = e - e_ref
        omat = 1000.0 * e_mix / n_cat
        packed = {
            "n_cations": n_cat,
            "energy_eV": float(e),
            "e_ref_eV": float(e_ref),
            "E_mix_omat_meV_per_cation": float(omat),
            "relaxed": True,
            "cif_omat": str(rel.relative_to(ROOT)).replace("\\", "/"),
            "model": args.model,
        }
        if row["E_mix_mpa_meV_per_cation"] is not None:
            packed["delta_omat_minus_mpa_meV"] = float(omat - row["E_mix_mpa_meV_per_cation"])
        row.update(packed)
        cache[packed_key] = packed
        cache_path.write_text(json.dumps(cache, indent=2), encoding="utf-8")
        rows.append(row)
        print(
            f"{key}: MPA {row['E_mix_mpa_meV_per_cation']:.1f}  "
            f"OMAT {omat:.1f} meV/cat  Δ={packed.get('delta_omat_minus_mpa_meV', float('nan')):.1f}",
            flush=True,
        )

    df = pd.DataFrame(rows)
    df.to_csv(out / "compare_emix.csv", index=False)
    nb = df[df["has_Nb"] == 1] if "has_Nb" in df.columns else df.iloc[0:0]
    no = df[df["has_Nb"] == 0] if "has_Nb" in df.columns else df
    summary = {
        "production_model": "medium-mpa-0",
        "check_model": args.model,
        "license_note": "MACE-OMAT-0 is ASL; this folder is a check, not a replacement table.",
        "n_formulas": int(len(df)),
        "n_endmembers": len(metals_needed),
        "n_done": int(df["E_mix_omat_meV_per_cation"].notna().sum())
        if "E_mix_omat_meV_per_cation" in df.columns
        else 0,
        "nb_omat_median_meV": float(nb["E_mix_omat_meV_per_cation"].median()) if len(nb) else None,
        "noNb_omat_median_meV": float(no["E_mix_omat_meV_per_cation"].median()) if len(no) else None,
        "note": (
            "Same init CIFs as MPA production. Φ^F and SQS re-relaxed on OMAT. "
            "Does not overwrite ranked_emix.csv. Yb still not used for ranking."
        ),
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {out / 'compare_emix.csv'}  {summary}", flush=True)


if __name__ == "__main__":
    main()
