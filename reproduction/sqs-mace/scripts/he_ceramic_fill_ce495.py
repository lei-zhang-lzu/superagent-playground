"""Fill Ce-lock passers: full-oxygen AO2 E_mix, then compensating-δ pyro/C-type.

Hard gate is currently 210 (C(11,5) pool; Nb, Mo, W, Lu, Tm excluded). Existing E_mix
tables cover these 495 passers. QUEUE filename is historical.

Caches in the two --out directories make the job resumable. Does not touch ComfyUI.

    python scripts/he_ceramic_fill_ce495.py
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
SCREEN = ROOT / "outputs" / "he_ceramic_screen"
GATE = SCREEN / "full_c15_n5" / "passed_n5_cn8.csv"
QUEUE = SCREEN / "queue_gate715.csv"
EMIX_OUT = SCREEN / "fluorite_sqs_ao2"
OU_OUT = SCREEN / "fluorite_delta_pyro_ctype"
CONDA_PY = Path(r"F:\Users\lzu\anaconda3\envs\matterchat_5080\python.exe")
PY = CONDA_PY if CONDA_PY.is_file() else Path(sys.executable)


def write_queue() -> Path:
    df = pd.read_csv(GATE)
    if "pass_gate" in df.columns:
        df = df[df["pass_gate"].astype(bool)].copy()
    df = df.sort_values(["n_F", "radius_SD_A"], ascending=[False, True]).reset_index(drop=True)
    df["queue_rank"] = range(1, len(df) + 1)
    QUEUE.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(QUEUE, index=False)
    n_f = df["n_F"].value_counts().sort_index().to_dict()
    n_nb = int(df["metals"].map(lambda s: "Nb" in str(s).split("-")).sum())
    print(f"Queue {len(df)} -> {QUEUE}  n_F={n_f}  n_Nb={n_nb}", flush=True)
    return QUEUE


def run(cmd: list[str]) -> None:
    print(" ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=str(ROOT), check=True)


def main() -> None:
    os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
    os.environ.setdefault("PYTHONUNBUFFERED", "1")
    q = write_queue()
    run(
        [
            str(PY),
            str(ROOT / "scripts" / "he_ceramic_ao2_emix.py"),
            "--queue",
            str(q),
            "--out",
            str(EMIX_OUT),
        ]
    )
    ou = [
        str(PY),
        str(ROOT / "scripts" / "he_ceramic_order_unmix.py"),
        "--queue",
        str(q),
        "--out",
        str(OU_OUT),
        "--skip-delta-like",
        "--reuse-compete",
        "--cache-from",
        str(SCREEN / "order_unmix"),
        "--cache-from",
        str(SCREEN / "order_unmix_c16_nf2"),
        "--cache-from",
        str(SCREEN / "order_unmix_c16_nf3"),
        "--cache-from",
        str(SCREEN / "order_unmix_holdout"),
    ]
    run(ou)


if __name__ == "__main__":
    main()
