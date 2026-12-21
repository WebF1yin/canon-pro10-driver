#!/usr/bin/env python3
"""Generate the test images used for driver captures.

Every image is a 4x6 inch page at 300 ppi (1200x1800 px, sRGB, white paper)
written as both PNG and PDF, except `sizes` (3.5x5 in, the smallest photo size). Print the PDF at "Actual size" (no scaling) so
pixels map predictably. Patches are kept small to save ink on real test prints.

  uv run tools/make_testimages.py [--outdir testimages/out]

  blank            all white: shows the job skeleton with no ink
  primaries        W K R G B C M Y + greys: which inks each colour uses
  gray_ramp        21 neutral steps: PBK/MBK/GY usage and levels
  color_ramps      white->full ramps of C M Y R G B: ink separation curves
  geometry         isolated dots, 1px lines, corner marks: margins, offsets, registration
  rgb_cube9        9x9x9 RGB cube (729 patches): sampling the driver's separation
  single_<colour>  one 1x1 inch patch of that colour: smallest possible print test
  sizes            3.5x5 in: corner marks and 33 patches on the driver table's nodes
                   (RGB 0/128/255 cube + the 9 greys), for capturing every paper size
  fine_ramps       6 ramps (grey, cyan, magenta, yellow, red, blue), 64 steps each from
                   near-white to full: for decoding Canon's packed ink format (24 00 06)
  edges            borderless check: 8 mm colour bands on every edge (top red, bottom
                   blue, left green, right magenta) with a 2 px white hairline at the
                   very edge, black lines 5 mm and 10 mm in from every edge, a centre cross
"""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw

PPI = 300
W, H = 4 * PPI, 6 * PPI  # portrait 4x6
MARGIN = PPI // 2  # keep patches 0.5 in from every edge (works bordered and borderless)
WHITE = (255, 255, 255)

PRIMARIES = {
    "white": (255, 255, 255), "black": (0, 0, 0),
    "red": (255, 0, 0), "green": (0, 255, 0), "blue": (0, 0, 255),
    "cyan": (0, 255, 255), "magenta": (255, 0, 255), "yellow": (255, 255, 0),
    "gray25": (191, 191, 191), "gray50": (128, 128, 128), "gray75": (64, 64, 64),
    "skin": (224, 172, 140),
}


def page() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    im = Image.new("RGB", (W, H), WHITE)
    return im, ImageDraw.Draw(im)


def grid(d: ImageDraw.ImageDraw, colours, cols: int, size: int, gap: int, x0=MARGIN, y0=MARGIN):
    for i, c in enumerate(colours):
        x = x0 + (i % cols) * (size + gap)
        y = y0 + (i // cols) * (size + gap)
        d.rectangle([x, y, x + size - 1, y + size - 1], fill=tuple(c))


def make_blank():
    return page()[0]


def make_primaries():
    im, d = page()
    grid(d, PRIMARIES.values(), cols=4, size=PPI * 2 // 3, gap=PPI // 10)
    return im


def make_gray_ramp():
    im, d = page()
    steps = [round(255 * i / 20) for i in range(21)]
    grid(d, [(v, v, v) for v in reversed(steps)], cols=7, size=PPI * 4 // 10, gap=PPI // 20)
    return im


def make_color_ramps():
    im, d = page()
    targets = [(0, 255, 255), (255, 0, 255), (255, 255, 0),
               (255, 0, 0), (0, 255, 0), (0, 0, 255)]
    steps = 9
    size, gap = PPI * 3 // 10, PPI // 30
    for row, t in enumerate(targets):
        cols = []
        for s in range(1, steps + 1):
            f = s / steps
            cols.append(tuple(round(255 + (tc - 255) * f) for tc in t))
        grid(d, cols, cols=steps, size=size, gap=gap, y0=MARGIN + row * (size + gap))
    return im


def make_geometry():
    im, d = page()
    px = im.load()
    # Isolated single pixels on a 1/4 inch lattice inside the safe area.
    for y in range(MARGIN, H - MARGIN + 1, PPI // 4):
        for x in range(MARGIN, W - MARGIN + 1, PPI // 4):
            px[x, y] = (0, 0, 0)
    # 1 px horizontal and vertical lines through the centre.
    d.line([(MARGIN, H // 2), (W - MARGIN, H // 2)], fill=(0, 0, 0))
    d.line([(W // 2, MARGIN), (W // 2, H - MARGIN)], fill=(0, 0, 0))
    # Corner marks at exactly 1/8 inch from each edge (tests margins).
    e, L = PPI // 8, PPI // 4
    for cx, cy, sx, sy in [(e, e, 1, 1), (W - 1 - e, e, -1, 1),
                           (e, H - 1 - e, 1, -1), (W - 1 - e, H - 1 - e, -1, -1)]:
        d.line([(cx, cy), (cx + sx * L, cy)], fill=(0, 0, 0))
        d.line([(cx, cy), (cx, cy + sy * L)], fill=(0, 0, 0))
    return im


def make_sizes():
    """Small enough to print at actual size on every paper; the patches sit on the
    nodes of Canon's 9-level RGB table, so each capture shows which table the
    driver uses for that size."""
    w, h = PPI * 7 // 2, PPI * 5
    im = Image.new("RGB", (w, h), WHITE)
    d = ImageDraw.Draw(im)
    e, L = PPI // 8, PPI // 4
    for cx, cy, sx, sy in [(e, e, 1, 1), (w - 1 - e, e, -1, 1),
                           (e, h - 1 - e, 1, -1), (w - 1 - e, h - 1 - e, -1, -1)]:
        d.line([(cx, cy), (cx + sx * L, cy)], fill=(0, 0, 0), width=3)
        d.line([(cx, cy), (cx, cy + sy * L)], fill=(0, 0, 0), width=3)
    lv = (0, 128, 255)
    colours = [(r, g, b) for r in lv for g in lv for b in lv]
    colours += [(v, v, v) for v in (32, 64, 96, 160, 192, 224)]
    size, gap, cols = PPI // 4, PPI // 20, 6
    span = cols * size + (cols - 1) * gap
    grid(d, colours, cols=cols, size=size, gap=gap, x0=(w - span) // 2, y0=(h - span) // 2)
    return im


def make_rgb_cube9():
    im, d = page()
    lv = [0, 32, 64, 96, 128, 160, 192, 224, 255]
    colours = [(r, g, b) for r in lv for g in lv for b in lv]
    size, gap = 30, 4
    cols = (W - 2 * (PPI // 4)) // (size + gap)
    grid(d, colours, cols=cols, size=size, gap=gap, x0=PPI // 4, y0=PPI // 4)
    return im


# X-Rite ColorChecker Classic, sRGB (D65) values as published by X-Rite for the
# post-2014 formulation, in chart order (row by row, dark skin first).
COLORCHECKER = [
    (115, 82, 68), (194, 150, 130), (98, 122, 157), (87, 108, 67), (133, 128, 177), (103, 189, 170),
    (214, 126, 44), (80, 91, 166), (193, 90, 99), (94, 60, 108), (157, 188, 64), (224, 163, 46),
    (56, 61, 150), (70, 148, 73), (175, 54, 60), (231, 199, 31), (187, 86, 149), (8, 133, 161),
    (243, 243, 242), (200, 200, 200), (160, 160, 160), (122, 122, 121), (85, 85, 85), (52, 52, 52),
]


def make_colorchecker(frame: int = 0):
    """The 24 ColorChecker patches, 6 x 4 as on the card, 0.65 in each.

    Drawn landscape, then turned a quarter turn anticlockwise onto the portrait
    page: turn the print a quarter turn clockwise to lay it out like the card.
    frame > 0: black gaps and a black border `frame` pixels wide, like the
    card's own frame, so print and card patches are seen against the same
    surround.
    """
    size, gap = PPI * 65 // 100, PPI // 10
    land = Image.new("RGB", (H, W), WHITE)
    d = ImageDraw.Draw(land)
    x0 = (H - (6 * size + 5 * gap)) // 2
    y0 = (W - (4 * size + 3 * gap)) // 2
    if frame:
        d.rectangle([x0 - frame, y0 - frame, x0 + 6 * size + 5 * gap + frame - 1,
                     y0 + 4 * size + 3 * gap + frame - 1], fill=(0, 0, 0))
    grid(d, COLORCHECKER, cols=6, size=size, gap=gap, x0=x0, y0=y0)
    return land.rotate(90, expand=True)


PAIR_Y0 = (0.5, 2.95)  # inches: top edge of the upper and lower chart


def make_colorchecker_pair():
    """Two ColorCheckers, 6 x 4 across the portrait page as on the card held
    landscape, 0.45 in patches: one in the top half of the page, one in the
    bottom half, for comparing two treatments of the same chart on one sheet."""
    im, d = page()
    size, gap = PPI * 45 // 100, PPI * 7 // 100
    x0 = (W - (6 * size + 5 * gap)) // 2
    for y in PAIR_Y0:
        grid(d, COLORCHECKER, cols=6, size=size, gap=gap, x0=x0, y0=int(y * PPI))
    return im


LADDER = [(243, 243, 242), (220, 220, 220), (200, 200, 200), (160, 160, 160),
          (122, 122, 121), (85, 85, 85), (52, 52, 52),
          (115, 82, 68), (194, 150, 130), (98, 122, 157), (87, 108, 67),
          (214, 126, 44), (193, 90, 99)]
LADDER_COLS = 4


def make_exposure_ladder():
    """Four identical columns of 13 patches (ColorChecker grays plus skin, sky,
    foliage, orange, red). The printer test lifts each column by a different
    exposure; this unmodified image is the on-screen reference."""
    im, d = page()
    w, gap, h, vgap = PPI * 3 // 4, PPI * 8 // 100, PPI // 3, PPI * 4 // 100
    x0 = (W - (LADDER_COLS * w + (LADDER_COLS - 1) * gap)) // 2
    y0 = PPI // 2
    for c in range(LADDER_COLS):
        for r, rgb in enumerate(LADDER):
            x, y = x0 + c * (w + gap), y0 + r * (h + vgap)
            d.rectangle([x, y, x + w - 1, y + h - 1], fill=rgb)
    return im


def make_fine_ramps():
    """64 steps per ramp, so every dot level Canon uses shows up in a patch of its own
    (plain paper sends all inks, and Glossy II its Chroma Optimizer, in the packed
    3-pixel format whose codes above 26 are not decoded yet). Small black squares mark
    the grid's corners."""
    im, d = page()
    targets = [(0, 0, 0), (0, 255, 255), (255, 0, 255), (255, 255, 0), (255, 0, 0), (0, 0, 255)]
    steps, w, gap_x, h, gap_y = 64, PPI // 2, PPI * 2 // 25, PPI // 15, PPI // 75
    x0 = (W - (len(targets) * w + (len(targets) - 1) * gap_x)) // 2
    y0 = (H - steps * (h + gap_y)) // 2
    for col, t in enumerate(targets):
        x = x0 + col * (w + gap_x)
        for i in range(steps):
            f = (i + 1) / steps                                      # 1/64 .. full
            rgb = tuple(round(255 + (tc - 255) * f) for tc in t)
            y = y0 + i * (h + gap_y)
            d.rectangle([x, y, x + w - 1, y + h - 1], fill=rgb)
    x1, y1 = x0 + len(targets) * (w + gap_x) - gap_x, y0 + steps * (h + gap_y) - gap_y
    for cx, cy in [(x0 - 20, y0 - 20), (x1 + 8, y0 - 20), (x0 - 20, y1 + 8), (x1 + 8, y1 + 8)]:
        d.rectangle([cx, cy, cx + 11, cy + 11], fill=(0, 0, 0))
    return im


def make_edges():
    """Print borderless: no white may show at any paper edge, though the page's own
    outermost 2 px are white (as some programs leave them). The lines measure the
    driver's enlargement and the paper's offset: with Canon's 3.5% they land 3.4 and
    8.6 mm from the side edges, 2.5 and 7.7 mm from the top and bottom."""
    im, d = page()
    mm = PPI / 25.4
    band = round(8 * mm)
    d.rectangle([0, 0, W - 1, band - 1], fill=(220, 40, 40))           # top
    d.rectangle([0, H - band, W - 1, H - 1], fill=(40, 70, 200))       # bottom
    d.rectangle([0, 0, band - 1, H - 1], fill=(40, 160, 70))           # left
    d.rectangle([W - band, 0, W - 1, H - 1], fill=(200, 40, 190))      # right
    for dist in (5, 10):
        c = round(dist * mm)
        for a, b in ((c - 2, c + 1), (W - 1 - c - 1, W - 1 - c + 2)):
            d.rectangle([a, 0, b, H - 1], fill=(0, 0, 0))
        for a, b in ((c - 2, c + 1), (H - 1 - c - 1, H - 1 - c + 2)):
            d.rectangle([0, a, W - 1, b], fill=(0, 0, 0))
    d.rectangle([W // 2 - 2, H // 2 - 150, W // 2 + 1, H // 2 + 149], fill=(0, 0, 0))
    d.rectangle([W // 2 - 150, H // 2 - 2, W // 2 + 149, H // 2 + 1], fill=(0, 0, 0))
    d.rectangle([0, 0, W - 1, 1], fill=WHITE)
    d.rectangle([0, H - 2, W - 1, H - 1], fill=WHITE)
    d.rectangle([0, 0, 1, H - 1], fill=WHITE)
    d.rectangle([W - 2, 0, W - 1, H - 1], fill=WHITE)
    return im


def make_single(rgb):
    im, d = page()
    x0, y0 = (W - PPI) // 2, (H - PPI) // 2
    d.rectangle([x0, y0, x0 + PPI - 1, y0 + PPI - 1], fill=rgb)
    return im


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--outdir", type=Path,
                    default=Path(__file__).resolve().parent.parent / "testimages" / "out")
    ns = ap.parse_args()
    ns.outdir.mkdir(parents=True, exist_ok=True)

    images = {
        "blank": make_blank(),
        "primaries": make_primaries(),
        "gray_ramp": make_gray_ramp(),
        "color_ramps": make_color_ramps(),
        "geometry": make_geometry(),
        "rgb_cube9": make_rgb_cube9(),
        "colorchecker": make_colorchecker(),
        "colorchecker_black": make_colorchecker(frame=PPI // 4),
        "exposure_ladder": make_exposure_ladder(),
        "colorchecker_pair": make_colorchecker_pair(),
        "sizes": make_sizes(),
        "fine_ramps": make_fine_ramps(),
        "edges": make_edges(),
    }
    for name in ("black", "cyan", "magenta", "yellow", "red", "gray50"):
        images[f"single_{name}"] = make_single(PRIMARIES[name])

    for name, im in images.items():
        im.save(ns.outdir / f"{name}.png", dpi=(PPI, PPI))
        im.save(ns.outdir / f"{name}.pdf", resolution=PPI)
        print(f"wrote {name}.png/.pdf")


if __name__ == "__main__":
    main()
