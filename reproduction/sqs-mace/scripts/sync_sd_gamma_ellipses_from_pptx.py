"""Read hand-tuned ellipses from the editable PPTX and write overlay JSON.

    python scripts/sync_sd_gamma_ellipses_from_pptx.py

Then regenerate PNGs with:

    python scripts/cluster_sd_gamma_figure.py
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from pptx import Presentation
from pptx.util import Emu

ROOT = Path(__file__).resolve().parent.parent
PPTX = ROOT / "docs" / "paper" / "figures" / "dicks" / "dicks_C_sd_vs_gamma_editable.pptx"
OUT = ROOT / "outputs" / "he_ceramic_screen" / "dicks_c_synth" / "sd_gamma_ellipse_overlays.json"

# Must match make_sd_gamma_clusters_pptx.py
PIC_L, PIC_T = 0.40, 0.30
PIC_W, PIC_H = 10.70, 6.40
AX_LEFT, AX_RIGHT = 0.10, 0.98
AX_BOTTOM, AX_TOP = 0.12, 0.96
XLIM = (0.0, 0.165)
YLIM = (-0.004, 0.096)

LABEL_TO_ROLE = {
    "ZrHfCeY+RE": "zrhfce_y",
    "ZrCe+Y": "zrce_y",
    "ZrHfCe+La": "zrhfce_la",
    "Ce+Y": "ce_y",
    "mixed": "mid",
    "Zr+La": "zr_la",
    "HfCe+La": "hfce_la",
    "Ce/HfCe": "ce_hfce",
    "Ce+Sm": "ce_sm",
}


def plot_box() -> tuple[float, float, float, float]:
    left = PIC_L + AX_LEFT * PIC_W
    top = PIC_T + (1.0 - AX_TOP) * PIC_H
    width = (AX_RIGHT - AX_LEFT) * PIC_W
    height = (AX_TOP - AX_BOTTOM) * PIC_H
    return left, top, width, height


def inch_to_data(sx: float, sy: float, box: tuple[float, float, float, float]) -> tuple[float, float]:
    left, top, width, height = box
    x = XLIM[0] + (sx - left) / width * (XLIM[1] - XLIM[0])
    y = YLIM[1] - (sy - top) / height * (YLIM[1] - YLIM[0])
    return float(x), float(y)


def oval_poly_data(
    cx: float, cy: float, a: float, b: float, rot_deg: float, box: tuple[float, float, float, float], n: int = 160
) -> list[list[float]]:
    """PPT OVAL: local (a cos, b sin), clockwise rot in y-down slide coords → data."""
    theta = np.linspace(0, 2 * np.pi, n, endpoint=False)
    rad = np.radians(rot_deg)
    xs = a * np.cos(theta)
    ys = b * np.sin(theta)
    xr = xs * np.cos(rad) - ys * np.sin(rad)
    yr = xs * np.sin(rad) + ys * np.cos(rad)
    out: list[list[float]] = []
    for sx, sy in zip(cx + xr, cy + yr):
        out.append(list(inch_to_data(float(sx), float(sy), box)))
    return out


def main() -> None:
    if not PPTX.is_file():
        raise SystemExit(f"missing {PPTX}")
    box = plot_box()
    prs = Presentation(str(PPTX))
    overlays: dict[str, dict] = {}
    for sh in prs.slides[0].shapes:
        if not sh.name.startswith("ellipse_"):
            continue
        label = sh.name[len("ellipse_") :]
        role = LABEL_TO_ROLE.get(label)
        if role is None:
            print(f"skip unknown label: {label}")
            continue
        left = Emu(sh.left).inches
        top = Emu(sh.top).inches
        w = Emu(sh.width).inches
        h = Emu(sh.height).inches
        rot = float(sh.rotation) % 360.0
        cx = left + w / 2
        cy = top + h / 2
        a, b = w / 2, h / 2
        poly = oval_poly_data(cx, cy, a, b, rot, box)
        cx_d, cy_d = inch_to_data(cx, cy, box)
        overlays[role] = {
            "label": label,
            "center_data": [cx_d, cy_d],
            "slide": {"cx": cx, "cy": cy, "a": a, "b": b, "rot_deg": rot},
            "poly": poly,
        }
        print(f"{label:12s} role={role:10s} a={a:.3f} b={b:.3f} rot={rot:.1f}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "source_pptx": str(PPTX.relative_to(ROOT)).replace("\\", "/"),
        "xlim": list(XLIM),
        "ylim": list(YLIM),
        "overlays": overlays,
    }
    OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Wrote {OUT}  n={len(overlays)}")


if __name__ == "__main__":
    main()
