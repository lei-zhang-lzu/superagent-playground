"""Two-part flow: computational funnel, then oxide-aerogel fabrication.

The left panel is the supplied screening graphic with its title cropped.
The right panel is metal-oxychloride sol–gel, polymer-assisted spinning,
and heat treatment to an oxide aerogel. No panel title is added.

    python scripts/compose_screening_triptych.py
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
LEFT = Path(
    r"C:\Users\lzu\.cursor\projects\f-cursor-project-cursor-project-SQS-MACE\assets"
    r"\c__Users_lzu_AppData_Roaming_Cursor_User_workspaceStorage_6033751052edf92999f15a431ad22b7c_images"
    r"___1-244815e6-6f24-47e0-abd7-47ab45171538.png"
)
RIGHT = Path(
    r"C:\Users\lzu\.cursor\projects\f-cursor-project-cursor-project-SQS-MACE\assets"
    r"\c__Users_lzu_AppData_Roaming_Cursor_User_workspaceStorage_6033751052edf92999f15a431ad22b7c_images"
    r"_Materials_Research_Workflow_Infographic-66e8a3a1-a6b9-4f17-8b92-debc7c57daa3.jpg"
)
OUT = ROOT / "docs" / "paper" / "figures" / "fig_screening_flow_triptych.png"
NAVY = "#0F2C4C"


def crop_funnel(path: Path) -> Image.Image:
    """Drop the graphic's own title so the three parts stay untitled."""
    image = Image.open(path).convert("RGB")
    return image.crop((0, 70, image.width, image.height))


def render_fabrication(path: Path) -> Image.Image:
    """Oxychloride sol–gel, polymer-assisted spinning, then oxide aerogel."""
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 12,
            "axes.unicode_minus": False,
            "figure.dpi": 160,
            "savefig.dpi": 220,
            "savefig.bbox": "tight",
            "savefig.pad_inches": 0.06,
        }
    )
    fig, ax = plt.subplots(figsize=(6.4, 7.2))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    fig.patch.set_facecolor("white")

    steps = (
        (0.70, 0.24, "#E7F2FA", "Metal oxychloride sol–gel", "Oxychloride precursors"),
        (0.38, 0.24, "#E7F6D9", "Polymer-assisted spinning", ""),
        (0.06, 0.24, "#FFF6CC", "Heat treatment", "Oxide aerogel"),
    )

    def card(x, y, w, h, face) -> None:
        ax.add_patch(
            FancyBboxPatch(
                (x, y),
                w,
                h,
                boxstyle="round,pad=0.012,rounding_size=0.02",
                facecolor=face,
                edgecolor=NAVY,
                linewidth=1.15,
                mutation_aspect=0.55,
            )
        )

    for y, h, face, title, detail in steps:
        card(0.08, y, 0.84, h, face)
        title_y = y + (0.14 if detail else 0.12)
        ax.text(0.50, title_y, title, ha="center", va="center", fontsize=15, color=INK)
        if detail:
            ax.text(0.50, y + 0.07, detail, ha="center", va="center", fontsize=12, color=NAVY)

    for y0, y1 in ((0.70, 0.64), (0.38, 0.32)):
        ax.add_patch(
            FancyArrowPatch(
                (0.50, y0),
                (0.50, y1),
                arrowstyle="-|>",
                mutation_scale=16,
                linewidth=1.4,
                color=NAVY,
                shrinkA=0,
                shrinkB=0,
            )
        )

    fig.savefig(path, facecolor="white")
    plt.close(fig)
    image = Image.open(path).convert("RGB")
    image.load()
    return image


def trim(image: Image.Image) -> Image.Image:
    """Cut each panel to its ink so the later gutter is the only space between parts."""
    arr = np.asarray(image.convert("RGB"))
    ink = np.any(arr < 248, axis=2)
    rows = np.flatnonzero(ink.any(axis=1))
    cols = np.flatnonzero(ink.any(axis=0))
    return image.crop((int(cols[0]), int(rows[0]), int(cols[-1]) + 1, int(rows[-1]) + 1))


def fit_height(image: Image.Image, height: int) -> Image.Image:
    width = int(round(image.width * height / image.height))
    return image.resize((width, height), Image.Resampling.LANCZOS)


def arrow_between(draw, x0: int, x1: int, y: int) -> None:
    """Arrow strictly inside the gutter, clear of both pictures."""
    inset = 18
    start = x0 + inset
    end = x1 - inset
    draw.line([(start, y), (end - 20, y)], fill=NAVY, width=5)
    draw.polygon([(end, y), (end - 22, y - 14), (end - 22, y + 14)], fill=NAVY)


def main() -> None:
    import PIL.ImageDraw as ImageDraw

    work = OUT.parent / "_triptych_parts"
    work.mkdir(parents=True, exist_ok=True)
    left = trim(crop_funnel(LEFT))
    right = trim(render_fabrication(work / "fabrication.png"))

    height = 1500
    panels = [fit_height(image, height) for image in (left, right)]
    gap = 160
    width = sum(panel.width for panel in panels) + gap * (len(panels) - 1)
    canvas = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(canvas)
    x = 0
    gutters = []
    for panel in panels:
        canvas.paste(panel, (x, 0))
        gutters.append((x + panel.width, x + panel.width + gap))
        x += panel.width + gap
    for x0, x1 in gutters[:-1]:
        arrow_between(draw, x0, x1, height // 2)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(OUT, quality=95)
    canvas.save(OUT.with_suffix(".pdf"), "PDF", resolution=150)
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
