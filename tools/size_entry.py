#!/usr/bin/env python3
"""Turn Canon's capture of one paper size into the driver's entry for it.

Give it a batch 02 capture of testimages/out/sizes.pdf on one paper size
(captures/<date>/sizes__<media>__std__<size>.prn) and, if there is one, the
borderless capture of the same size (..._<size>-bl.prn). It prints:

  - the page setup Canon sent: paper size, margins (borderless: ink past each
    edge), the ESC (P size and media bytes, ESC (p byte 7;
  - every page-setup command that differs from what rastertopro10 sends (another
    tray, resolution or ink format would need driver work first);
  - which Canon table matches the ink on the chart's 33 patches: the driver's Pro
    Platinum table (measured on 4x6), or the one from the first exploratory Letter
    jobs, whose ESC (P media byte 0x43 came from another paper setting. They differ
    in the Chroma Optimizer (P, Q). Plus Glossy II jobs are matched to its 4x6 table;
  - the line for SIZES in driver/src/rastertopro10.c and the lines for the PPD.

Usage:  uv run tools/size_entry.py BORDERED.prn [BORDERLESS.prn]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from canon_lut import planes_drops  # noqa: E402
from pro10re import color, stream  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
REFERENCE = ROOT / "captures/2026-12-20/primaries__proplat__std__a.prn"   # what the driver sends
GLOSSY2_TABLES = {"glossy2_4x6": ROOT / "data/canon_glossy2_std_4x6.npz"}  # ESC (c 1d: no C table yet
TABLES = {"4x6": ROOT / "data/canon_proplat_std_4x6.npz",          # Pro Platinum, every size so far
          "media43": ROOT / "data/canon_proplat_std_cube9.npz"}     # the 0x43 jobs: paper unknown

# PPD names (Adobe / CUPS, so CUPS maps them to PWG names) for the PRO-10's sizes.
KNOWN = [  # keyword, text, width mm, height mm
    ("3.5x5", "L, 3.5 x 5 in", 89, 127), ("4x6", "4 x 6 in", 101.6, 152.4),
    ("5x7", "5 x 7 in", 127, 177.8), ("8x10", "8 x 10 in", 203.2, 254),
    ("10x12", "10 x 12 in", 254, 304.8), ("Letter", "US Letter", 215.9, 279.4),
    ("Legal", "US Legal", 215.9, 355.6), ("Tabloid", "11 x 17 in", 279.4, 431.8),
    ("14x17", "14 x 17 in", 355.6, 431.8), ("A5", "A5", 148, 210), ("A4", "A4", 210, 297),
    ("A3", "A3", 297, 420), ("SuperB", "A3+, 13 x 19 in", 329, 483),
    ("B5", "B5 (JIS)", 182, 257), ("B4", "B4 (JIS)", 257, 364),
    ("Postcard", "Hagaki, 100 x 148 mm", 100, 148),
    ("DoublePostcardRotated", "Hagaki 2, 200 x 148 mm", 200, 148),
]

# testimages make_sizes: 33 patches on the 9-level table's nodes, 6 columns.
NODES = [(r, g, b) for r in (0, 128, 255) for g in (0, 128, 255) for b in (0, 128, 255)] \
    + [(v, v, v) for v in (32, 64, 96, 160, 192, 224)]
COLS = 6
CHART_W, CHART_H, MARK = 1050, 1500, 36          # chart pixels; ink starts 36 px in (corner marks)
PATCH, PATCH_GAP = 75, 15
PATCH_X0, PATCH_Y0 = (CHART_W - (COLS * PATCH + (COLS - 1) * PATCH_GAP)) // 2, \
    (CHART_H - (COLS * PATCH + (COLS - 1) * PATCH_GAP)) // 2


def setup(path: Path) -> dict[str, bytes]:
    """The first page's ESC ( commands up to the raster: {letter: arguments}."""
    out: dict[str, bytes] = {}
    for t in stream.parse(path.read_bytes()).tokens:
        if t.kind == "esc(" and t.cmd not in out:
            out[t.cmd] = t.data
            if t.cmd == "L":
                break
    return out


def page_setup(cmds: dict[str, bytes]) -> dict:
    p = cmds["p"]
    be = lambda o, n=4: int.from_bytes(p[o:o + n], "big", signed=True)  # noqa: E731
    left, top, area_w, area_h, paper_w, paper_h = (be(o) for o in (14, 18, 22, 26, 38, 42))
    P = cmds["P"]
    return {"paper_w": paper_w, "paper_h": paper_h, "left": left, "top": top,
            "right": paper_w - left - area_w, "bottom": paper_h - top - area_h,
            "area_w": area_w, "area_h": area_h, "byte7": p[7],
            "size_code": P[1], "media_code": P[3], "borderless": left < 0}


def differences(cmds: dict[str, bytes], ref: dict[str, bytes]) -> list[str]:
    """Commands that differ from the driver's own (ESC (p, (P size/media aside)."""
    out = []
    for c in sorted(set(cmds) | set(ref)):
        a, b = cmds.get(c), ref.get(c)
        if c in "pe":                                       # (e: blank lines, picture's
            continue
        if c == "P" and a and b and len(a) == len(b):
            a, b = a[:1] + a[2:3] + a[4:], b[:1] + b[2:3] + b[4:]
        if a != b:
            out.append(f"ESC ({c}: Canon {a.hex(' ') if a is not None else '-'}, "
                       f"driver {b.hex(' ') if b is not None else '-'}")
    return out


def patches(path: Path) -> tuple[str, np.ndarray, dict]:
    """Ink on each of the 33 patches, in drop units: (channels, amount[33, nch], placement).

    The chart is found from its corner marks: all ink lies within them, so the ink's
    bounding box gives position and scale (Edge's "scaled" sizes shrink the chart).
    Landscape papers turn it; the turn that leaves the white patch and the three
    empty grid cells blank wins."""
    job, P = planes_drops(path)
    chans = "".join(c for c in job.channel_order if c in P)
    H = max(p.shape[0] for p in P.values())
    W = max(p.shape[1] for p in P.values())
    P = {c: np.pad(p, ((0, H - p.shape[0]), (0, W - p.shape[1]))) for c, p in P.items()}
    total = sum(P.values())
    ys, xs = np.nonzero(total)
    if not len(xs):
        raise SystemExit(f"{path.name}: no ink")
    x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    cw, ch, m = CHART_W, CHART_H, MARK
    best = None
    for turn in range(4):
        fw, fh = (cw, ch) if turn % 2 == 0 else (ch, cw)       # chart frame after the turn
        sx, sy = (x1 - x0) / (fw - 1 - 2 * m), (y1 - y0) / (fh - 1 - 2 * m)

        def to_dots(x, y):
            rx, ry = [(x, y), (ch - 1 - y, x), (cw - 1 - x, ch - 1 - y), (y, cw - 1 - x)][turn]
            return x0 + (rx - m) * sx, y0 + (ry - m) * sy

        boxes = []
        for i in range(COLS * COLS):
            px = PATCH_X0 + (i % COLS) * (PATCH + PATCH_GAP)
            py = PATCH_Y0 + (i // COLS) * (PATCH + PATCH_GAP)
            a, b = to_dots(px + PATCH * 0.2, py + PATCH * 0.2)
            c, d = to_dots(px + PATCH * 0.8, py + PATCH * 0.8)
            xa, xb, ya, yb = (int(round(v)) for v in (min(a, c), max(a, c), min(b, d), max(b, d)))
            boxes.append((ya, yb, xa, xb))
        mean = np.array([total[ya:yb, xa:xb].mean() if yb > ya and xb > xa else 0 for ya, yb, xa, xb in boxes])
        blank = [26, 33, 34, 35]                                 # white patch, empty cells
        inked = [i for i in range(len(NODES)) if i not in blank]
        score = mean[inked].min() - mean[blank].max()
        if best is None or score > best[0]:
            best = (score, turn, boxes, (sx + sy) / 2 / (job.resolution[0] / 300))
    score, turn, boxes, scale = best
    if score <= 0:
        raise SystemExit(f"{path.name}: can't find the 33 patches: is this the sizes chart?")
    amount = np.zeros((len(NODES), len(chans)), np.float32)
    for i in range(len(NODES)):
        ya, yb, xa, xb = boxes[i]
        amount[i] = [P[c][ya:yb, xa:xb].mean() for c in chans]
    return chans, amount, {"turn": turn * 90, "scale": scale}


def match_table(chans: str, amount: np.ndarray, tables=None) -> dict[str, tuple[float, float]]:
    """RMS difference (drop units) to each table: (colour inks, Chroma Optimizer P+Q).
    The exact black patch is left out: Canon prints it as k only (tables keep it apart)."""
    rgb = np.array(NODES[1:], np.float32)
    got = amount[1:]
    out = {}
    for name, path in (tables or TABLES).items():
        levels, tchans, table, _ = color.load_lut(path)
        pred = color.tetra(rgb, levels, table)
        idx = [(chans.index(c), tchans.index(c)) for c in tchans if c in chans]
        co = [(i, j) for i, j in idx if tchans[j] in "PQ"]
        col = [(i, j) for i, j in idx if tchans[j] not in "PQ"]
        rms = lambda pairs: float(np.sqrt(np.mean([(got[:, i] - pred[:, j]) ** 2  # noqa: E731
                                                   for i, j in pairs])))
        out[name] = (rms(col), rms(co))
    return out


def ppd_name(paper_w: int, paper_h: int) -> tuple[str, str]:
    mm = lambda v: v / 600 * 25.4  # noqa: E731
    best = min(KNOWN, key=lambda k: abs(k[2] - mm(paper_w)) + abs(k[3] - mm(paper_h)))
    if abs(best[2] - mm(paper_w)) + abs(best[3] - mm(paper_h)) > 2:
        return "Custom", f"{mm(paper_w):.0f} x {mm(paper_h):.0f} mm"
    return best[0], best[1]


def pt(v: int) -> str:
    return f"{v * 72 / 600:.2f}".rstrip("0").rstrip(".")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("bordered", type=Path)
    ap.add_argument("borderless", type=Path, nargs="?")
    ns = ap.parse_args()
    ref = setup(REFERENCE)

    a_cmds = setup(ns.bordered)
    a = page_setup(a_cmds)
    if a["borderless"]:
        raise SystemExit(f"{ns.bordered.name} is a borderless capture: give the bordered one first")
    kw, text = ppd_name(a["paper_w"], a["paper_h"])
    w_pt, h_pt = round(a["paper_w"] * 72 / 600), round(a["paper_h"] * 72 / 600)
    print(f"== {ns.bordered.name}: {kw} ({text})")
    print(f"paper {a['paper_w']} x {a['paper_h']} (1/600 in) = {a['paper_w'] / 600 * 25.4:.1f} x "
          f"{a['paper_h'] / 600 * 25.4:.1f} mm = {w_pt} x {h_pt} pt")
    print(f"margins (1/600 in): left {a['left']}, right {a['right']}, top {a['top']}, "
          f"bottom {a['bottom']};  ESC (P size 0x{a['size_code']:02x}, media 0x{a['media_code']:02x};"
          f"  ESC (p byte 7: 0x{a['byte7']:02x}")
    diff = differences(a_cmds, ref)
    for d in diff:
        print("  DIFFERS:", d)

    bl = (0, 0, 0, 0)
    if ns.borderless:
        b_cmds = setup(ns.borderless)
        b = page_setup(b_cmds)
        if (b["paper_w"], b["paper_h"]) != (a["paper_w"], a["paper_h"]):
            raise SystemExit(f"{ns.borderless.name}: another paper size ({b['paper_w']} x {b['paper_h']})")
        bl = (-b["left"], -b["right"], -b["top"], -b["bottom"])
        print(f"borderless, ink past the edges (1/600 in): left {bl[0]}, right {bl[1]}, top {bl[2]}, "
              f"bottom {bl[3]};  ESC (P size 0x{b['size_code']:02x}, media 0x{b['media_code']:02x}")
        if (b["size_code"], b["media_code"]) != (a["size_code"], a["media_code"]):
            print("  DIFFERS: borderless ESC (P codes differ from bordered: the driver needs a field")
        for d in differences(b_cmds, ref):
            print("  DIFFERS (borderless):", d)

    chans, amount, place = patches(ns.bordered)
    if place["turn"] or abs(place["scale"] - 1) > 0.03:
        print(f"chart turned {place['turn']} deg, scale {place['scale']:.3f}")
    glossy2 = a_cmds["c"][1] == 0x1d
    fit = match_table(chans, amount, GLOSSY2_TABLES if glossy2 else TABLES)
    for name, (col, co) in fit.items():
        print(f"table {name:6s}: rms colour inks {col:.3f}, Chroma Optimizer {co:.3f} (drop units)")
    best = min(fit, key=lambda k: sum(fit[k]))
    if sum(fit[best]) > 0.15:
        print("  neither table fits well: this size needs its own table (rgb_cube9 on this size)")
    elif not glossy2 and best != "4x6":
        print(f"  closest to the {best} table, not the driver's: check the media type of this job")

    if glossy2:
        print("  (Plus Glossy II: the driver has no writer or table for it yet; the line below is for reference)")
    print("\n/* driver/src/rastertopro10.c, SIZES */")
    print(f'  {{"{kw}", {w_pt}, {h_pt}, {a["paper_w"]}, {a["paper_h"]}, 0x{a["size_code"]:02x}, '
          f'0x{a["media_code"]:02x}, 0x{a["byte7"]:02x}, {a["left"]}, {a["right"]}, {a["top"]}, '
          f'{a["bottom"]}, {bl[0]}, {bl[1]}, {bl[2]}, {bl[3]},\n   pro10_lut_4x6, pro10_black_4x6}},')
    area = f'"{pt(a["left"])} {pt(a["bottom"])} {pt(a["paper_w"] - a["right"])} {pt(a["paper_h"] - a["top"])}"'
    print("\n*% driver/ppd/canon-pro10.ppd")
    for key in ("PageSize", "PageRegion"):
        print(f'*{key} {kw}/{text}: "<</PageSize[{w_pt} {h_pt}]/ImagingBBox null>>setpagedevice"')
        if ns.borderless:
            print(f'*{key} {kw}.Fullbleed/{text} (Borderless): '
                  f'"<</PageSize[{w_pt} {h_pt}]/ImagingBBox null>>setpagedevice"')
    print(f"*ImageableArea {kw}/{text}: {area}")
    if ns.borderless:
        print(f'*ImageableArea {kw}.Fullbleed/{text} (Borderless): "0 0 {w_pt} {h_pt}"')
    print(f'*PaperDimension {kw}/{text}: "{w_pt} {h_pt}"')
    if ns.borderless:
        print(f'*PaperDimension {kw}.Fullbleed/{text} (Borderless): "{w_pt} {h_pt}"')
    return 1 if diff else 0


if __name__ == "__main__":
    raise SystemExit(main())
