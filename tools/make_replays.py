#!/usr/bin/env python3
"""Build the replay test jobs that need our own raster writer (replays/LOG.md).

  D  R1's planes re-encoded by pro10re.writer (Canon framing, XML kept),
     moved up 608 rows (38 blocks) so the square's top sits ~2.0 in from the
     leading edge instead of 2.5 in.
  E  Ink map: one row per ESC (L channel, five patches per row
     (level 1/2/3 at 50% checkerboard, level 1/2 solid), labels in k.

Usage: uv run tools/make_replays.py [D] [E]   (default: both) -> replays/*.prn
Deterministic: the same inputs give the same bytes (sha256 in replays/LOG.md).
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pro10re import stream, writer  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
R1 = ROOT / "captures/2026-12-20/single_black__proplat__std__a.prn"
OUT = ROOT / "replays"
FONT = "/usr/share/fonts/liberation/LiberationSans-Bold.ttf"

DPI = 1200
# ESC (p of the 4x6 bordered template: printable area origin on the paper (1/600 in).
LEFT_IN, TOP_IN = 80 / 600, 70 / 600
WIDTH_PX = 2240 * 2  # printable width at 1200 dpi


def dev(x_in: float, y_in: float) -> tuple[int, int]:
    """Paper inches (from the left edge and the leading edge) to device pixels."""
    return round((x_in - LEFT_IN) * DPI), round((y_in - TOP_IN) * DPI)


def test_d(template: bytes) -> bytes:
    planes = writer.planes_of(stream.parse(template))
    shifted = {ch: p[608:] for ch, p in planes.items()}
    return writer.build_job(template, shifted, framing="canon")


def text_mask(size: tuple[int, int], items: list[tuple[float, float, str, int]]) -> np.ndarray:
    """Boolean mask (h, w) with each (x_in, y_in, text, px) drawn at its top-left."""
    img = Image.new("1", (size[1], size[0]), 0)
    d = ImageDraw.Draw(img)
    for x_in, y_in, text, px in items:
        d.text(dev(x_in, y_in), text, fill=1, font=ImageFont.truetype(FONT, px))
    return np.array(img, dtype=bool)


def e_planes(template: bytes) -> dict[str, np.ndarray]:
    job = stream.parse(template)
    order, fmts = job.channel_order, job.formats_for()
    row_y0, row_pitch, patch_h = 0.55, 0.46, 0.38
    col_x0, col_pitch, patch_w = 1.00, 0.53, 0.45
    columns = [(1, True), (2, True), (3, True), (1, False), (2, False)]  # (level, checkerboard)
    height = dev(0, row_y0 + row_pitch * (len(order) - 1) + patch_h)[1] + 1
    planes = {ch: np.zeros((height, WIDTH_PX), np.uint8) for ch in order}
    yy, xx = np.mgrid[0:height, 0:WIDTH_PX]
    checker = (yy + xx) % 2 == 0

    labels = [(0.30, 0.18, "Test E  ink map  (Pro Platinum mode)", 170)]
    for j, (lvl, chk) in enumerate(columns):
        labels.append((col_x0 + col_pitch * j, row_y0 - 0.15, f"L{lvl} {'50%' if chk else 'full'}", 120))
    for i, ch in enumerate(order):
        y_in = row_y0 + row_pitch * i
        labels.append((0.30, y_in + 0.12, f"{i + 1}  {ch}", 150))
        for j, (lvl, chk) in enumerate(columns):
            if lvl > fmts[ch].max_value:
                continue  # P and Q have 3 levels (0-2)
            x0, y0 = dev(col_x0 + col_pitch * j, y_in)
            x1, y1 = dev(col_x0 + col_pitch * j + patch_w, y_in + patch_h)
            region = np.zeros_like(checker)
            region[y0:y1, x0:x1] = True
            planes[ch][region & (checker | (not chk))] = lvl
    planes["k"][text_mask((height, WIDTH_PX), labels)] = 2
    return planes


def check(name: str, data: bytes, expect: dict[str, np.ndarray]) -> None:
    got = writer.planes_of(stream.parse(data))
    for ch in set(expect) | set(got):
        a, b = expect.get(ch), got.get(ch)
        if a is None or not a.any():
            assert b is None or not b.any(), f"{name}: {ch} should be blank"
            continue
        h, w = max(a.shape[0], b.shape[0]), max(a.shape[1], b.shape[1])
        pa = np.pad(a, ((0, h - a.shape[0]), (0, w - a.shape[1])))
        pb = np.pad(b, ((0, h - b.shape[0]), (0, w - b.shape[1])))
        assert np.array_equal(pa, pb), f"{name}: channel {ch} differs after parse"


def main(argv: list[str]) -> int:
    which = argv or ["D", "E"]
    template = R1.read_bytes()
    r1_planes = writer.planes_of(stream.parse(template))
    for t in which:
        if t == "D":
            path, data = OUT / "D_writer_canonN_up0.5in.prn", test_d(template)
            check("D", data, {ch: p[608:] for ch, p in r1_planes.items()})
        elif t == "E":
            planes = e_planes(template)
            path, data = OUT / "E_inkmap_proplat.prn", writer.build_job(template, planes)
            check("E", data, planes)
        else:
            raise SystemExit(f"unknown test {t!r}")
        path.write_bytes(data)
        print(f"{path.relative_to(ROOT)}  {len(data)} bytes  sha256 {hashlib.sha256(data).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
