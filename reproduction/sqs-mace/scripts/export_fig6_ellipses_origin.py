"""Export fig6 ellipses as Origin-ready data-coordinate parameters and outlines.

The drawn curves are the hand-tuned PPT ovals after the slide-to-data map
(different x and y scales, y flipped). Semi-axes below are in the plot units:
x = radius SD (Å), y = Γ_M.

    python scripts/export_fig6_ellipses_origin.py
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "outputs" / "he_ceramic_screen" / "dicks_c_synth" / "sd_gamma_ellipse_overlays.json"
OUT = ROOT / "docs" / "paper" / "tables" / "fig6_sd_vs_gamma_ellipses_origin.xlsx"

# Same slide box as scripts/sync_sd_gamma_ellipses_from_pptx.py
PIC_L, PIC_T = 0.40, 0.30
PIC_W, PIC_H = 10.70, 6.40
AX_LEFT, AX_RIGHT = 0.10, 0.98
AX_BOTTOM, AX_TOP = 0.12, 0.96


def data_scales(xlim: tuple[float, float], ylim: tuple[float, float]) -> tuple[float, float]:
    width = (AX_RIGHT - AX_LEFT) * PIC_W
    height = (AX_TOP - AX_BOTTOM) * PIC_H
    sx = (xlim[1] - xlim[0]) / width
    sy = (ylim[1] - ylim[0]) / height
    return sx, sy


def ellipse_axes(a_in: float, b_in: float, rot_deg: float, sx: float, sy: float) -> tuple[float, float, float]:
    """Return semi-major, semi-minor, and major-axis angle in data coordinates.

    Angle is degrees from the +SD axis, counterclockwise, folded into (-90, 90].
    """
    rad = np.deg2rad(rot_deg)
    rotation = np.array(
        [[np.cos(rad), -np.sin(rad)], [np.sin(rad), np.cos(rad)]],
        dtype=float,
    )
    scale = np.array([[sx, 0.0], [0.0, -sy]], dtype=float)
    linear = scale @ rotation @ np.diag([a_in, b_in])
    left, singular, _right = np.linalg.svd(linear)
    if np.linalg.det(left) < 0:
        left[:, 1] *= -1.0
    order = np.argsort(singular)[::-1]
    singular = singular[order]
    left = left[:, order]
    if np.linalg.det(left) < 0:
        left[:, 1] *= -1.0
    phi_deg = float(np.rad2deg(np.arctan2(left[1, 0], left[0, 0])))
    while phi_deg <= -90.0:
        phi_deg += 180.0
    while phi_deg > 90.0:
        phi_deg -= 180.0
    return float(singular[0]), float(singular[1]), phi_deg


def outline(xc: float, yc: float, semi_major: float, semi_minor: float, angle_deg: float, n: int = 361) -> np.ndarray:
    phi = np.deg2rad(angle_deg)
    theta = np.linspace(0.0, 2.0 * np.pi, n)
    x = xc + semi_major * np.cos(theta) * np.cos(phi) - semi_minor * np.sin(theta) * np.sin(phi)
    y = yc + semi_major * np.cos(theta) * np.sin(phi) + semi_minor * np.sin(theta) * np.cos(phi)
    return np.column_stack((x, y))


def max_gap(poly: np.ndarray, curve: np.ndarray) -> float:
    gaps = []
    for point in poly:
        gaps.append(float(np.hypot(curve[:, 0] - point[0], curve[:, 1] - point[1]).min()))
    return max(gaps)


def main() -> None:
    payload = json.loads(SRC.read_text(encoding="utf-8"))
    xlim = (float(payload["xlim"][0]), float(payload["xlim"][1]))
    ylim = (float(payload["ylim"][0]), float(payload["ylim"][1]))
    sx, sy = data_scales(xlim, ylim)
    params = []
    outlines = []
    for role, entry in payload["overlays"].items():
        slide = entry["slide"]
        semi_major, semi_minor, angle = ellipse_axes(
            float(slide["a"]), float(slide["b"]), float(slide["rot_deg"]), sx, sy
        )
        center = entry["center_data"]
        xc, yc = float(center[0]), float(center[1])
        poly = np.asarray(entry["poly"], dtype=float)
        curve = outline(xc, yc, semi_major, semi_minor, angle, n=4001)
        gap = max_gap(poly, curve)
        params.append(
            {
                "cluster": entry["label"],
                "role": role,
                "xc_SD_A": xc,
                "yc_gamma_M": yc,
                "semi_major": semi_major,
                "semi_minor": semi_minor,
                "angle_deg": angle,
                "max_gap_to_figure": gap,
            }
        )
        closed = outline(xc, yc, semi_major, semi_minor, angle, n=361)
        for i, (x, y) in enumerate(closed):
            outlines.append(
                {
                    "cluster": entry["label"],
                    "i": i,
                    "theta_deg": i,
                    "SD_A": x,
                    "gamma_M": y,
                }
            )
        print(f"{entry['label']:12s}  a={semi_major:.6f}  b={semi_minor:.6f}  ang={angle:7.3f}  gap={gap:.3e}")

    param_df = pd.DataFrame(params).sort_values("yc_gamma_M", ascending=False)
    outline_df = pd.DataFrame(outlines)
    order = param_df["cluster"].tolist()
    outline_df["cluster"] = pd.Categorical(outline_df["cluster"], categories=order, ordered=True)
    outline_df = outline_df.sort_values(["cluster", "i"]).reset_index(drop=True)

    wide = {}
    for label in order:
        sub = outline_df[outline_df["cluster"] == label]
        wide[f"{label}__SD_A"] = sub["SD_A"].to_numpy()
        wide[f"{label}__gamma_M"] = sub["gamma_M"].to_numpy()
    wide_df = pd.DataFrame(wide)

    notes = pd.DataFrame(
        {
            "item": [
                "source",
                "x",
                "y",
                "formula",
                "angle",
                "origin_plot",
                "origin_formula",
                "check",
            ],
            "text": [
                "fig6_sd_vs_gamma_clusters.pdf, hand-tuned ellipses in data coordinates",
                "SD_A: cation-radius sample standard deviation, angstrom",
                "gamma_M: mass disorder, dimensionless",
                "SD = xc + a*cos(t)*cos(phi) - b*sin(t)*sin(phi); gamma_M = yc + a*cos(t)*sin(phi) + b*sin(t)*cos(phi)",
                "phi = angle_deg, degrees from the +SD axis, counterclockwise, in (-90, 90]; t in degrees 0..360",
                "Plot sheet 椭圆轮廓 as Line. Set cluster as the group column. Or plot each SD_A / gamma_M pair on sheet 分列轮廓.",
                "theta = data(0,360,1); col(SD) = xc + semi_major*cos(theta*pi/180)*cos(angle_deg*pi/180) - semi_minor*sin(theta*pi/180)*sin(angle_deg*pi/180)",
                "max_gap_to_figure is the largest distance from a vertex on the drawn ellipse to this parametric curve, in plot units. Values near 1e-5 are the spacing of the check samples, not a shape error.",
            ],
        }
    )

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUT, engine="openpyxl") as writer:
        notes.to_excel(writer, sheet_name="说明", index=False)
        param_df.to_excel(writer, sheet_name="椭圆参数", index=False)
        outline_df.to_excel(writer, sheet_name="椭圆轮廓", index=False)
        wide_df.to_excel(writer, sheet_name="分列轮廓", index=False)
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
