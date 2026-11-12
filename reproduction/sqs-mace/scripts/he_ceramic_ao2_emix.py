"""满氧萤石五元混合焓：E_mix = E(SQS AO2) − Σ x_i Φ_i^F。

电荷补偿空位、烧绿石样 / δ 样 / 竞相不进本层。端元用 Pitike 已算的
萤石 AO2 ``e_fluorite_eV_per_cation``（同格子，含 Yb 可排序）。

队列默认：Γ_M 合并表头 + XRD 核对组成 + 半径 SD 队首。不把 1287 条一次算完。

    python scripts/he_ceramic_ao2_emix.py
    python scripts/he_ceramic_ao2_emix.py --head 20 --sd-head 8
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from pymatgen.io.cif import CifWriter

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from he_ceramic_compete_sqs import (  # noqa: E402
    apply_delta_fluorite,
    build_fluorite_host,
    n_fluorite_formers,
    stable_seed,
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
    T_SINTER_K,
    experimental_label,
    load_data,
)

KAPPA = ROOT / "outputs" / "he_ceramic_screen" / "kappa" / "ranked_kappa_n5.csv"
GATE = ROOT / "outputs" / "he_ceramic_screen" / "full_c15_n5" / "ranked_n5_cn8.csv"
PITIKE = ROOT / "outputs" / "he_ceramic_screen" / "pitike" / "pair_dH.json"
DEFAULT_OUT = ROOT / "outputs" / "he_ceramic_screen" / "fluorite_sqs_ao2"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=DEFAULT_DATA)
    p.add_argument("--kappa", type=Path, default=KAPPA)
    p.add_argument("--gate", type=Path, default=GATE)
    p.add_argument("--pitike", type=Path, default=PITIKE)
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument("--head", type=int, default=20, help="Γ_M merged-table head.")
    p.add_argument("--sd-head", type=int, default=8, help="radius_SD queue head.")
    p.add_argument("--plus-xrd", action="store_true", default=True)
    p.add_argument("--no-xrd", action="store_true")
    p.add_argument("--queue", type=Path, default=None, help="Override auto queue.")
    p.add_argument("--cn", type=int, default=8)
    p.add_argument("--sqs-trials", type=int, default=400)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--fmax", type=float, default=0.05)
    p.add_argument("--max-steps", type=int, default=80)
    p.add_argument("--device", type=str, default="auto", choices=("auto", "cuda", "cpu"))
    p.add_argument("--model-path", type=Path, default=None)
    p.add_argument("--t-sinter", type=float, default=T_SINTER_K)
    p.add_argument("--cifs-only", action="store_true")
    return p.parse_args()


def phi_fluorite(pitike_path: Path) -> dict[str, float]:
    blob = json.loads(Path(pitike_path).read_text(encoding="utf-8"))
    em = blob["endmembers"]
    return {m: float(v["e_fluorite_eV_per_cation"]) for m, v in em.items()}


def build_queue(args: argparse.Namespace) -> pd.DataFrame:
    if args.queue is not None:
        return pd.read_csv(args.queue)
    parts = []
    if Path(args.kappa).is_file():
        k = pd.read_csv(args.kappa)
        parts.append(k.sort_values("rank_kappa").head(int(args.head)))
        if args.plus_xrd and not args.no_xrd and "exp_label" in k.columns:
            parts.append(k[k["exp_label"].isin(("single_phase", "multi_phase"))])
    if Path(args.gate).is_file():
        g = pd.read_csv(args.gate)
        parts.append(g.head(int(args.sd_head)))
    if not parts:
        raise SystemExit("Need kappa or gate CSV, or --queue")
    df = pd.concat(parts, ignore_index=True)
    df["metals"] = df["metals"].astype(str)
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
    data = load_data(args.data)
    props = data["elements"]
    experimental = data.get("experimental", {})
    phi = phi_fluorite(args.pitike)
    out = Path(args.out)
    out = out.resolve() if out.is_absolute() else (ROOT / out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    cif_root = out / "cifs"
    cif_root.mkdir(exist_ok=True)
    queue = build_queue(args)
    qpath = out / "queue.csv"
    queue.to_csv(qpath, index=False)
    print(f"Queue {len(queue)} -> {qpath}", flush=True)

    cache_path = out / "energies.json"
    cache: dict = {}
    if cache_path.is_file():
        cache = json.loads(cache_path.read_text(encoding="utf-8"))

    calc = None
    device = resolve_device(args.device)
    if not args.cifs_only:
        print(f"Loading MACE on {device} …", flush=True)
        calc = get_mace(device, args.model_path, dtype="float64")

    rows = []
    for rec in queue.to_dict(orient="records"):
        metals = parse_metals_token(str(rec["metals"]))
        key = "-".join(metals)
        name = slug(metals)
        rng = np.random.default_rng(stable_seed(args.seed, *metals, "ao2-sqs"))
        host, info = build_fluorite_host(metals, props, args.cn, rng, args.sqs_trials)
        rng_d = np.random.default_rng(stable_seed(args.seed, *metals, "d0"))
        structure, info = apply_delta_fluorite(host, info, 0.0, rng_d)
        init_path = cif_root / f"{name}_sqs_init.cif"
        CifWriter(structure).write_file(str(init_path))
        n_cat = int(info["n_cations"])
        counts = info["cation_counts"]
        missing_phi = [m for m in metals if m not in phi]
        if missing_phi:
            raise SystemExit(f"{key}: no Pitike fluorite Φ for {missing_phi}")
        e_ref = sum(int(counts[m]) * phi[m] for m in metals)
        try:
            n_f = int(rec.get("n_F"))
        except (TypeError, ValueError):
            n_f = n_fluorite_formers(metals)
        row = {
            "queue_rank": rec.get("queue_rank"),
            "metals": key,
            "formula": rec.get("formula") or "(" + "".join(metals) + ")O2",
            "n": len(metals),
            "n_F": n_f,
            "rank_kappa": rec.get("rank_kappa"),
            "exp_label": experimental_label(metals, experimental),
            "n_cations": n_cat,
            "n_oxygen": int(info["n_oxygen"]),
            "n_vacancy": int(info["n_vacancy"]),
            "sqs_pair_mismatch": float(info["sqs_pair_mismatch"]),
            "cif_init": str(init_path.relative_to(ROOT)).replace("\\", "/"),
            "e_ref_eV": float(e_ref),
        }
        if args.cifs_only:
            rows.append(row)
            continue
        if key in cache and cache[key].get("relaxed"):
            row.update(cache[key])
            row.pop("pass_emix", None)
            rows.append(row)
            print(f"cache {key}  E_mix={row['E_mix_meV_per_cation']:.1f} meV/cat", flush=True)
            continue
        e, st_r = structure_energy(structure, calc, True, args.fmax, args.max_steps)
        n_at = len(st_r)
        rel_path = cif_root / f"{name}_sqs_relaxed.cif"
        CifWriter(st_r).write_file(str(rel_path))
        e_mix = e - e_ref
        packed = {
            "energy_eV": float(e),
            "E_mix_eV": float(e_mix),
            "E_mix_meV_per_cation": 1000.0 * e_mix / n_cat,
            "E_mix_meV_per_atom": 1000.0 * e_mix / n_at,
            "relaxed": True,
            "n_atoms_relaxed": n_at,
            "cif_relaxed": str(rel_path.relative_to(ROOT)).replace("\\", "/"),
        }
        row.update(packed)
        cache[key] = {**packed, "e_ref_eV": float(e_ref)}
        cache_path.write_text(json.dumps(cache, indent=2), encoding="utf-8")
        rows.append(row)
        print(
            f"{key}: E_mix={packed['E_mix_meV_per_cation']:.1f} meV/cat",
            flush=True,
        )

    df = pd.DataFrame(rows)
    if "E_mix_meV_per_cation" in df.columns:
        df = df.sort_values("E_mix_meV_per_cation", kind="mergesort").reset_index(drop=True)
        df.insert(0, "rank_Emix", np.arange(1, len(df) + 1))
    path = out / "ranked_emix.csv"
    df.to_csv(path, index=False)
    summary = {
        "delta_O": 0.0,
        "reference": "Pitike fluorite AO2 e_fluorite_eV_per_cation",
        "n_queue": int(len(queue)),
        "n_done": int(df["E_mix_meV_per_cation"].notna().sum())
        if "E_mix_meV_per_cation" in df.columns
        else 0,
        "note": (
            "Same-lattice pentanary mix on full-oxygen fluorite. "
            "Descriptor only: no E_mix threshold. Not GS E_mix, not vacancy compete/pyro/delta."
        ),
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {path}  {summary}", flush=True)


if __name__ == "__main__":
    main()
