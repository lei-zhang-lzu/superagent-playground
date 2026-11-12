"""铪酸盐管线：252 描述符 → δ_r 梯子 SQS/MACE。不杀 ComfyUI。

    python scripts/a2b2o7_hafnate_run.py
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs" / "a2b2o7_hafnate"
PY = Path(sys.executable)


def run(cmd: list[str]) -> None:
    print(" ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=str(ROOT), check=True)


def main() -> None:
    os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
    os.environ.setdefault("PYTHONUNBUFFERED", "1")
    run([str(PY), str(ROOT / "scripts" / "a2b2o7_hafnate_screen.py")])
    run(
        [
            str(PY),
            str(ROOT / "scripts" / "a2b2o7_hafnate.py"),
            "--queue",
            str(OUT / "queue_ladder.csv"),
            "--out",
            str(OUT),
            "--device",
            "cuda",
        ]
    )


if __name__ == "__main__":
    main()
