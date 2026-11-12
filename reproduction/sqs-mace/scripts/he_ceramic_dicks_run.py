"""Sequential driver: scheme A σ_Ei post-process, then scheme B Dicks search.

Does not touch ComfyUI. Uses matterchat_5080 when that interpreter exists.

    python scripts/he_ceramic_dicks_run.py
    python scripts/he_ceramic_dicks_run.py --sigma-only
    python scripts/he_ceramic_dicks_run.py --search-only
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONDA_PY = Path(r"F:\Users\lzu\anaconda3\envs\matterchat_5080\python.exe")
PY = CONDA_PY if CONDA_PY.is_file() else Path(sys.executable)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sigma-only", action="store_true")
    p.add_argument("--search-only", action="store_true")
    p.add_argument("--sigma-limit", type=int, default=0)
    p.add_argument("--formulas", type=str, default="")
    p.add_argument("--queue-mode", choices=("paper", "fill"), default="paper")
    p.add_argument("--head", type=int, default=0)
    return p.parse_args()


def run(cmd: list[str]) -> None:
    env = os.environ.copy()
    env["KMP_DUPLICATE_LIB_OK"] = "TRUE"
    env["PYTHONUNBUFFERED"] = "1"
    print(" ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=str(ROOT), env=env, check=True)


def main() -> None:
    args = parse_args()
    do_sigma = not args.search_only
    do_search = not args.sigma_only
    if do_sigma:
        cmd = [str(PY), str(ROOT / "scripts" / "he_ceramic_dicks_sigma.py")]
        if args.sigma_limit:
            cmd += ["--limit", str(args.sigma_limit)]
        run(cmd)
    if do_search:
        cmd = [
            str(PY),
            str(ROOT / "scripts" / "he_ceramic_dicks_search.py"),
            "--queue-mode",
            args.queue_mode,
        ]
        if args.formulas:
            cmd += ["--formulas", args.formulas]
        if args.head:
            cmd += ["--head", str(args.head)]
        run(cmd)
    run([str(PY), str(ROOT / "scripts" / "make_he_ceramic_dicks_figures.py")])


if __name__ == "__main__":
    main()
