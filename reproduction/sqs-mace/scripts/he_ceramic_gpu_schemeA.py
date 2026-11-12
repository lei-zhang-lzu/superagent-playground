"""Scheme A GPU fill: SD-ranked cheap-gate passers still missing same-cell ΔE.

n_F=0 (pure RE) cannot run order_unmix (no Zr/Hf/Ce host). Those 252 stay
missing_energy. This driver does n_F=1,2,3 in that order so the SD queue
head among computable formulas goes first.

Caches in each --out dir (energies.json) make the job resumable.

Vacancy-based fill is withdrawn: screening is full-oxygen fluorite AO2
(Pitike dH_mix at δ=0). Do not resume this driver.

    python scripts/he_ceramic_gpu_schemeA.py
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
SCREEN = ROOT / "outputs" / "he_ceramic_screen"
RANKED = SCREEN / "full_c15_n5" / "ranked_n5_cn8.csv"
ENERGY = SCREEN / "energy_gate" / "ranked_energy.csv"
QUEUE_DIR = SCREEN / "full_c15_n5"
DELTA = {1: 0.40, 2: 0.30, 3: 0.20}


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--n-F",
        dest="n_F",
        type=int,
        nargs="*",
        default=[1, 2, 3],
        help="Fluorite-former counts to run, SD-head first (default 1 2 3).",
    )
    p.add_argument("--python", type=Path, default=Path(sys.executable))
    return p.parse_args()


def write_queues() -> dict[int, Path]:
    ranked = pd.read_csv(RANKED)
    energy = pd.read_csv(ENERGY)
    miss = set(energy.loc[energy["energy_fail"] == "missing_energy", "metals"])
    work = ranked[ranked["metals"].isin(miss)].copy()
    QUEUE_DIR.mkdir(parents=True, exist_ok=True)
    skipped = work[work["n_F"] == 0].sort_values("radius_SD_A")
    skip_path = QUEUE_DIR / "energy_skip_nf0.csv"
    skipped.to_csv(skip_path, index=False)
    print(f"Skip n_F=0 (no host for pyro/delta): {len(skipped)} -> {skip_path}")
    paths: dict[int, Path] = {}
    for n_f, delta in DELTA.items():
        sub = work[work["n_F"] == n_f].sort_values("radius_SD_A").copy()
        sub["queue_rank"] = range(1, len(sub) + 1)
        path = QUEUE_DIR / f"energy_queue_nf{n_f}.csv"
        sub.to_csv(path, index=False)
        paths[n_f] = path
        print(f"n_F={n_f}  delta={delta:.2f}  missing={len(sub)}  {path}")
    note = {
        "ranked": str(RANKED),
        "n_missing_energy": int(len(miss)),
        "n_skip_nf0": int(len(skipped)),
        "n_by_n_F": {str(k): int(len(pd.read_csv(v))) for k, v in paths.items()},
        "note": (
            "GPU fills n_F>=1 at charge-compensating delta. "
            "n_F=0 cannot decorate pyrochlore-like / delta-like."
        ),
    }
    (QUEUE_DIR / "energy_queue_meta.json").write_text(
        json.dumps(note, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return paths


def run(cmd: list[str]) -> None:
    env = os.environ.copy()
    env["KMP_DUPLICATE_LIB_OK"] = "TRUE"
    env["PYTHONUNBUFFERED"] = "1"
    print(" ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=ROOT, env=env, check=True)


def fill_n_f(py: Path, n_f: int, queue: Path) -> None:
    if not queue.is_file():
        raise SystemExit(f"Queue missing: {queue}")
    n = int(len(pd.read_csv(queue)))
    if n == 0:
        print(f"n_F={n_f}: nothing to run")
        return
    delta = DELTA[n_f]
    compete_out = SCREEN / f"compete_sqs_c16_nf{n_f}_schemeA"
    order_out = SCREEN / f"order_unmix_c16_nf{n_f}_schemeA"
    print(f"=== GPU n_F={n_f}  {n} formulas  delta={delta:.2f} ===", flush=True)
    run(
        [
            str(py),
            "scripts/he_ceramic_compete_sqs.py",
            "--queue",
            str(queue),
            "--deltas",
            f"{delta:.2f}",
            "--out",
            str(compete_out),
        ]
    )
    run(
        [
            str(py),
            "scripts/he_ceramic_order_unmix.py",
            "--queue",
            str(queue),
            "--reuse-compete",
            "--compete",
            str(compete_out),
            "--out",
            str(order_out),
        ]
    )
    run(
        [
            str(py),
            "scripts/he_ceramic_paper_checks.py",
            "--merge-holdout",
            "--holdout-compete",
            str(compete_out / "deltaE_vs_delta.csv"),
            "--holdout-order",
            str(order_out / "order_unmix.csv"),
        ]
    )
    run(
        [
            str(py),
            "scripts/he_ceramic_energy_gate.py",
            "--queue",
            str(RANKED),
        ]
    )
    run([str(py), "scripts/he_ceramic_kappa.py"])
    print(f"=== done n_F={n_f} ===", flush=True)


def main() -> None:
    raise SystemExit(
        "Vacancy GPU fill withdrawn. Screening uses full-oxygen AO2 "
        "(he_ceramic_pitike.py dH_mix, mu_mix <= kT). "
        "charge-compensating δ / compete / pyro / delta-like are off the gate."
    )
    args = parse_args()
    py = Path(args.python)
    paths = write_queues()
    for n_f in args.n_F:
        if n_f not in DELTA:
            raise SystemExit(f"n_F={n_f} not in {sorted(DELTA)}")
        fill_n_f(py, int(n_f), paths[int(n_f)])
    print("Scheme A GPU fill finished.", flush=True)


if __name__ == "__main__":
    main()
