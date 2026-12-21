"""Extract Canon's RGB -> ink table from the rgb_cube9 capture.

The capture is testimages/out/rgb_cube9.png (729 patches, every combination of
R, G, B in LEVELS, r-major) printed by Canon's Windows driver. For each patch we
measure, per channel, the mean dot level over the patch centre: 0 = no ink,
1.0 = a level-1 dot on every pixel, 2.0 = a level-2 dot on every pixel. That
number is "ink amount in level-1 dot units" and is what the table stores.

The cube was printed on Letter. Canon's colour inks are the same on 4x6, but
its Chroma Optimizer (P, Q) table is not (Letter jobs carry media byte 0x43,
4x6 jobs 0x33). derive_4x6() makes the 4x6 table:
  - P, Q at every node from a linear fit (Letter P, Q, total colour ink,
    lightness, chroma -> 4x6 P, Q) over the 75 patches of the 4x6 gray_ramp and
    color_ramps captures; about 3% rms error, against 7% uncorrected.
  - Node (0,0,0) extrapolated from the 4x6 gray ramp (13 and 26): Canon prints
    exact black as k only, but every near-black with colour inks plus k, so the
    measured node would make 0..32 interpolate wrongly. Exact black is kept
    separately (key "black") for color.separate to special-case.

Usage:  uv run tools/canon_lut.py [CAPTURE.prn]
Output: data/canon_proplat_std_cube9.npz (as measured, Letter) and
        data/canon_proplat_std_4x6.npz (derived): levels (9,), channels (str),
        amount (9,9,9,nch) float32; lvl2 share of inked pixels at level >= 2;
        black (nch,) for exact (0,0,0) in the 4x6 table.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

from pro10re import stream, writer

ROOT = Path(__file__).resolve().parent.parent
CAPTURE = ROOT / "captures/2026-12-20/rgb_cube9__proplat__std__png-letter-hdr.prn"
LEVELS = [0, 32, 64, 96, 128, 160, 192, 224, 255]
# make_testimages.make_rgb_cube9 layout, in image pixels at 300 ppi
SIZE, GAP, COLS, X0, Y0 = 30, 4, 30, 75, 75


def runs(mask: np.ndarray, minlen: int) -> list[tuple[int, int]]:
    d = np.diff(np.concatenate([[0], mask.astype(np.int8), [0]]))
    s, e = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
    return [(a, b) for a, b in zip(s, e) if b - a >= minlen]


def extract(path: Path):
    job = stream.parse(path.read_bytes())
    P = writer.planes_of(job)
    W = max(p.shape[1] for p in P.values())
    P = {ch: np.pad(p, ((0, 0), (0, W - p.shape[1]))) for ch, p in P.items()}
    chans = [c for c in job.channel_order if c in P]
    # Locate the grid from the colour inks only (k and Q also print the browser
    # header/footer). Every patch row and column holds some inked patch.
    ink = np.zeros_like(next(iter(P.values())), bool)
    for ch in chans:
        if ch not in "kQP":
            ink |= P[ch] > 0
    rows, cols = runs(ink.mean(1) > 0.02, 50), runs(ink.mean(0) > 0.02, 50)
    assert len(cols) == COLS, (len(cols), cols[:3])
    assert len(rows) == -(-len(LEVELS) ** 3 // COLS), (len(rows), rows[:3])
    n = len(LEVELS)
    amount = np.zeros((n, n, n, len(chans)), np.float32)
    lvl2 = np.zeros_like(amount)
    for i in range(n ** 3):
        (y0, y1), (x0, x1) = rows[i // COLS], cols[i % COLS]
        my, mx = (y1 - y0) // 5, (x1 - x0) // 5
        r, g, b = i // (n * n), (i // n) % n, i % n
        for j, ch in enumerate(chans):
            a = P[ch][y0 + my:y1 - my, x0 + mx:x1 - mx].astype(np.float32)
            amount[r, g, b, j] = a.mean()
            inked = (a > 0).sum()
            lvl2[r, g, b, j] = (a >= 2).sum() / inked if inked else 0
    return chans, amount, lvl2, job.resolution, rows, cols


COLOUR_INKS = "CMYcmRkH"


def measure_4x6(name: str):
    """Patches of a 4x6 capture of testimages make_<name>: [(rgb, {ch: amount})]."""
    import make_testimages as mt
    img = np.asarray(getattr(mt, "make_" + name)())
    job = stream.parse((ROOT / f"captures/2026-12-20/{name}__proplat__std__a.prn").read_bytes())
    P = writer.planes_of(job)
    W = max(p.shape[1] for p in P.values())
    P = {c: np.pad(p, ((0, 0), (0, W - p.shape[1]))).astype(np.float32) for c, p in P.items()}
    nonwhite = (img != 255).any(2)
    out = []
    for a, b in runs(nonwhite.any(1), 5):
        for c, d in runs(nonwhite.any(0), 5):
            rgb = img[(a + b) // 2, (c + d) // 2]
            # Canon 4x6 placement: image pixel (x, y) at 300 ppi -> dot (4x - 160, 4y - 140)
            y0, y1, x0, x1 = 4 * a - 140, 4 * b - 140, 4 * c - 160, 4 * d - 160
            my, mx = (y1 - y0) // 5, (x1 - x0) // 5
            out.append((tuple(int(v) for v in rgb),
                        {ch: float(p[y0 + my:y1 - my, x0 + mx:x1 - mx].mean()) for ch, p in P.items()}))
    return out


def _co_features(rgb: np.ndarray, amt: np.ndarray, chans: str) -> np.ndarray:
    rgb = rgb.reshape(-1, 3) / 255
    amt = amt.reshape(-1, amt.shape[-1])
    colour = amt[:, [chans.index(c) for c in COLOUR_INKS]].sum(1)
    return np.c_[np.ones(len(rgb)), amt[:, chans.index("P")], amt[:, chans.index("Q")],
                 colour, rgb.mean(1), rgb.max(1) - rgb.min(1)]


def derive_4x6(levels, chans: str, amount: np.ndarray):
    from pro10re.color import tetra
    lv = np.asarray(levels, np.float32)
    pts = [p for p in measure_4x6("gray_ramp") + measure_4x6("color_ramps") if p[0] != (255, 255, 255)]
    rgb = np.array([p[0] for p in pts], np.float32)
    target = np.array([[p[1].get("P", 0), p[1].get("Q", 0)] for p in pts])
    X = _co_features(rgb, tetra(rgb, lv, amount), chans)
    coef, *_ = np.linalg.lstsq(X, target, rcond=None)
    rms = np.sqrt(((X @ coef - target) ** 2).mean(0))
    n = len(lv)
    grid = np.stack(np.meshgrid(lv, lv, lv, indexing="ij"), -1)
    new = amount.copy()
    co = np.clip(_co_features(grid, amount, chans) @ coef, 0, None).reshape(n, n, n, 2)
    new[..., chans.index("P")], new[..., chans.index("Q")] = co[..., 0], co[..., 1]
    new[-1, -1, -1] = 0                                   # paper white stays bare
    gray = {p[0][0]: p[1] for p in pts if len(set(p[0])) == 1}
    black = np.array([gray[0].get(c, 0) for c in chans], np.float32)
    g13, g26 = (np.array([gray[v].get(c, 0) for c in chans]) for v in (13, 26))
    new[0, 0, 0] = np.clip(g13 + (g13 - g26), 0, None)    # extrapolate 26 -> 13 -> 0
    return new, black, rms


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("capture", nargs="?", type=Path, default=CAPTURE)
    ns = ap.parse_args()
    chans, amount, lvl2, res, rows, cols = extract(ns.capture)
    out = ROOT / "data/canon_proplat_std_cube9.npz"
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out, levels=np.array(LEVELS), channels=np.array(list(chans)),
                        amount=amount, lvl2=lvl2)
    print(f"resolution {res}, patch ~{cols[0][1]-cols[0][0]}x{rows[0][1]-rows[0][0]} dots,"
          f" channels {''.join(chans)} -> {out}")
    chans = "".join(chans)
    a4, black, rms = derive_4x6(LEVELS, chans, amount)
    out4 = ROOT / "data/canon_proplat_std_4x6.npz"
    np.savez_compressed(out4, levels=np.array(LEVELS), channels=np.array(list(chans)),
                        amount=a4, lvl2=lvl2, black=black)
    print(f"4x6 table -> {out4} (CO fit rms P {rms[0]*100:.1f}%, Q {rms[1]*100:.1f}%)")
    L = LEVELS
    def show(name, r, g, b):
        a = amount[L.index(r), L.index(g), L.index(b)]
        print(f"{name:>8} ({r:3},{g:3},{b:3}) " + " ".join(
            f"{c}{v*100:5.1f}" for c, v in zip(chans, a) if v > 0.005))
    for name, rgb in [("white", (255, 255, 255)), ("black", (0, 0, 0)), ("red", (255, 0, 0)),
                      ("green", (0, 255, 0)), ("blue", (0, 0, 255)), ("cyan", (0, 255, 255)),
                      ("magenta", (255, 0, 255)), ("yellow", (255, 255, 0)),
                      ("gray192", (192,) * 3), ("gray128", (128,) * 3), ("gray64", (64,) * 3),
                      ("skin", (224, 160, 128))]:
        show(name, *rgb)


if __name__ == "__main__":
    main()
