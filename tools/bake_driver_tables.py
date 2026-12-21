"""Bake the colour data the C filter (driver/src/rastertopro10.c) compiles in.

Writes driver/src/pro10-tables.h and data/hawks_tune_grid33.npz:

- Canon's RGB -> ink tables (9^3 x 11 inks, in dot levels at the paper's resolution:
  the tables are in drop units, and a 600 dpi level holds 4 drops), with the recipe
  for exact black and the highest dot level per ink: Pro Platinum
  (data/canon_proplat_std_4x6.npz; every size uses it, batch 02), Plus Glossy II
  Standard (data/canon_glossy2_std_4x6.npz) and the papers of batch 02 part G
  (data/canon_<paper>_cube9.npz, tools/canon_lut.py --paper).
- Hawk's Tune as a 33^3 sRGB -> sRGB grid: lift() then colour_correct(), which are
  too slow per pixel. Values in 1/256 sRGB steps (exact in float32). The filter
  looks the grid up first, then Canon's table: color.separate(grid=load_grid())
  does the same, and is the reference the filter is tested against.
- The blue-noise threshold tile as ranks: threshold = (rank + 0.5) / 16384.

Usage: uv run tools/bake_driver_tables.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pro10re import color  # noqa: E402

ROOT = color.ROOT
# name in the C filter, Canon table, what uses it
PAPERS = [
    ("proplat", "canon_proplat_std_4x6.npz", "Photo Paper Pro Platinum (and Hawk's Tune)"),
    ("proplatn", "canon_proplatn_std_cube9.npz", "Photo Paper Pro Platinum N"),
    ("glossy2", "canon_glossy2_std_4x6.npz", "Photo Paper Plus Glossy II, Standard"),
    ("glossy2_high", "canon_glossy2_high_cube9.npz", "Photo Paper Plus Glossy II, High"),
    ("luster", "canon_proluster_std_cube9.npz", "Photo Paper Pro Luster and Plus Semi-gloss"),
    ("matte", "canon_matte_std_cube9.npz", "Matte Photo Paper"),
    ("otherglossy", "canon_otherglossy_high_cube9.npz", "Other Glossy Paper (both)"),
    ("museumetching", "canon_museumetching_std_cube9.npz", 'Fine Art "Museum Etching", Other Fine Art Paper 1'),
    ("canvas", "canon_canvas_high_cube9.npz", "Canvas, Other Fine Art Paper 2"),
    ("plain", "canon_plain_std_cube9.npz", "Plain Paper"),
]
INKS = "CMYKcmRkHPQ"
OLD_DPI = {"canon_proplat_std_4x6.npz": 1200, "canon_glossy2_std_4x6.npz": 600}   # no dpi stored
HEADER = ROOT / "driver/src/pro10-tables.h"
N = 33


def bake_hawks_tune(n: int = N):
    lv = np.linspace(0, 255, n).astype(np.float32)
    g = np.stack(np.meshgrid(lv, lv, lv, indexing="ij"), -1).reshape(-1, 3).astype(np.float64)
    H = color.HAWKS_TUNE
    out = color.colour_correct(color.lift(g, H["lift_a"], H["lift_b"]),
                               color.load_colour(H["colour"]), H["colour_strength"])
    q = np.round(np.clip(out.astype(np.float64), 0, 255) * 256).astype(np.uint16)
    return lv, q.reshape(n, n, n, 3)


def check_grid(lv, q):
    """How far the baked grid is from the exact profile, in sRGB units and ink."""
    rng = np.random.default_rng(1)
    x = rng.integers(0, 256, (20000, 3)).astype(np.float64)
    H = color.HAWKS_TUNE
    exact = color.colour_correct(color.lift(x, H["lift_a"], H["lift_b"]),
                                 color.load_colour(H["colour"]), 1.0).astype(np.float64)
    approx = color.tetra(x, lv, (q.astype(np.float32) / 256).astype(np.float32))
    e = np.abs(approx - exact)
    levels, _, table, _ = color.load_lut()
    ei = np.abs(color.tetra(approx, levels, table) - color.tetra(exact, levels, table))
    print(f"grid {len(lv)}^3: sRGB error mean {e.mean():.3f} p99 {np.percentile(e, 99):.2f} "
          f"max {e.max():.2f}; ink p99 {np.percentile(ei, 99):.4f} max {ei.max():.3f}")


def c_floats(a) -> str:
    vals = [np.format_float_positional(np.float32(v), unique=True, trim="0") + "f"
            for v in np.asarray(a, np.float32).ravel()]
    return ",\n".join(", ".join(vals[i:i + 10]) for i in range(0, len(vals), 10))


def c_ints(a, per=16) -> str:
    vals = [str(int(v)) for v in np.asarray(a).ravel()]
    return ",\n".join(", ".join(vals[i:i + per]) for i in range(0, len(vals), per))


def main() -> int:
    lv, q = bake_hawks_tune()
    check_grid(lv, q)
    np.savez_compressed(color.HAWKS_TUNE_GRID, levels=lv, q=q)

    tabs = {}
    for name, file, use in PAPERS:
        path = ROOT / "data" / file
        d = np.load(path)
        levels, chans, amount, black = color.load_lut(path)
        if black is None:                       # measured on that size: the corner is it
            black = amount[0, 0, 0]
        dpi = int(d["dpi"]) if "dpi" in d else OLD_DPI[file]
        units = (1200 / dpi) ** 2               # drops per dot level; x 4 is exact in float32
        if "top" in d:
            top = dict(zip(chans, d["top"].tolist()))
        else:                                   # the format's usual top
            top = {c: 2 if dpi == 1200 else 4 if c == "P" else 8 for c in chans}
        full = np.zeros(amount.shape[:3] + (len(INKS),), np.float32)
        fblack = np.zeros(len(INKS), np.float32)
        for j, c in enumerate(chans):
            full[..., INKS.index(c)] = amount[..., j] * units
            fblack[INKS.index(c)] = black[j] * units
        tops = [top.get(c, 0) for c in INKS]
        assert all(full[..., i].max() <= t and fblack[i] <= t for i, t in enumerate(tops)), name
        assert np.array_equal(levels, tabs[next(iter(tabs))][0]) if tabs else True
        tabs[name] = (levels, full, fblack, tops, file, use, dpi)
    noise = color.noise_tile().astype(np.float64)
    ranks = np.round(noise * 16384 - 0.5).astype(np.int64)
    assert np.array_equal(((ranks + 0.5) / 16384).astype(np.float32), color.noise_tile())

    src = [
        "/* SPDX-License-Identifier: GPL-2.0-or-later */",
        "/* Generated by tools/bake_driver_tables.py from the tables in data/: do not edit. */",
        "#ifndef PRO10_TABLES_H", "#define PRO10_TABLES_H", "",
        "#define PRO10_LUT_N 9      /* grid points per axis */",
        "#define PRO10_LUT_INKS 11  /* inks per entry, in PRO10_LUT_CHANNELS order */",
        f'#define PRO10_LUT_CHANNELS "{INKS}"',
        f"#define PRO10_HAWK_N {N}",
        "",
        "static const float pro10_lut_levels[PRO10_LUT_N] = {" + c_floats(tabs["proplat"][0]) + "};",
    ]
    for name, (levels, amount, black, tops, file, use, dpi) in tabs.items():
        src += ["",
                f"/* {use} ({file}): ink amounts in dot levels at {dpi} dpi, [r][g][b][ink]; "
                "exact black; the highest level per ink. */",
                f"static const float pro10_lut_{name}[PRO10_LUT_N * PRO10_LUT_N * PRO10_LUT_N"
                " * PRO10_LUT_INKS] = {", c_floats(amount), "};",
                f"static const float pro10_black_{name}[PRO10_LUT_INKS] = {{{c_floats(black)}}};",
                f"static const unsigned char pro10_top_{name}[PRO10_LUT_INKS] = {{{c_ints(tops)}}};"]
    src += ["",
            "/* Hawk's Tune: sRGB -> sRGB on a PRO10_HAWK_N^3 grid ([r][g][b][3]), x 256. */",
            "static const unsigned short pro10_hawk_grid[PRO10_HAWK_N * PRO10_HAWK_N"
            " * PRO10_HAWK_N * 3] = {", c_ints(q, 18), "};",
            "",
            "/* Blue-noise threshold tile, 128 x 128 ranks: threshold = (rank + 0.5) / 16384. */",
            "static const unsigned short pro10_noise[128 * 128] = {", c_ints(ranks, 16), "};",
            "", "#endif", ""]
    HEADER.write_text("\n".join(src))
    print(f"wrote {HEADER.relative_to(ROOT)} ({HEADER.stat().st_size // 1024} KiB), "
          f"{color.HAWKS_TUNE_GRID.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
