"""Extract Canon's RGB -> ink table from the rgb_cube9 capture.

The capture is testimages/out/rgb_cube9.png (729 patches, every combination of
R, G, B in LEVELS, r-major) printed by Canon's Windows driver. For each patch we
measure, per channel, the mean dot level over the patch centre: 0 = no ink,
1.0 = a level-1 dot on every pixel, 2.0 = a level-2 dot on every pixel. That
number is "ink amount in level-1 dot units" and is what the table stores.

The cube was printed on Letter in the first exploratory jobs, whose ESC (P media
byte is 0x43: Photo Paper Pro Platinum N (batch 02 part D), not Pro Platinum
(0x33 on every size, batch 02). Its colour inks match Pro Platinum's, but its
Chroma Optimizer (P, Q) table does not. derive_4x6() makes the Pro Platinum table
(fitted on 4x6, and Pro Platinum Letter matches it too):
  - P, Q at every node from a linear fit (Letter P, Q, total colour ink,
    lightness, chroma -> 4x6 P, Q) over the 75 patches of the 4x6 gray_ramp and
    color_ramps captures; about 3% rms error, against 7% uncorrected.
  - Node (0,0,0) extrapolated from the 4x6 gray ramp (13 and 26): Canon prints
    exact black as k only, but every near-black with colour inks plus k, so the
    measured node would make 0..32 interpolate wrongly. Exact black is kept
    separately (key "black") for color.separate to special-case.

Glossy II (rgb_cube9__glossy2, printed on 4x6 at 600 dpi, 4-bit): read in drop
units (level / 4, see planes_drops) so it compares with Pro Platinum directly; no
CO refit needed (same paper size), exact black handled as above. P is packed
(3 pixels of 6 levels per byte); its level is counted the same way.

Usage:  uv run tools/canon_lut.py [CAPTURE.prn]
Output: data/canon_proplat_std_cube9.npz (as measured, Letter, Pro Platinum N) and
        data/canon_proplat_std_4x6.npz (derived): levels (9,), channels (str),
        amount (9,9,9,nch) float32; lvl2 share of inked pixels at level >= 2;
        black (nch,) for exact (0,0,0) in the 4x6 table;
        data/canon_glossy2_std_4x6.npz the same for Glossy II.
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


# Canon 4x6 placement: image pixel (x, y) at 300 ppi -> dot (s*x - 40*s, s*y - 35*s),
# s = dpi / 300 (ESC (p margins 80/70 at 600 dpi): (4x-160, 4y-140) at 1200 dpi.
def place(box, dpi: int):
    """Image box (y0, y1, x0, x1) in 300-ppi pixels -> the same box in dots."""
    s = dpi // 300
    y0, y1, x0, x1 = box
    return s * y0 - 35 * s, s * y1 - 35 * s, s * x0 - 40 * s, s * x1 - 40 * s


def planes_drops(path: Path):
    """A capture's planes in drop units: at 1200 dpi the dot level; at 600 dpi
    the level / 4 (a 600-dpi level counts 1200-dpi drops: Canon's Glossy II
    chart uses 0.99x the ink of its Pro Platinum chart read this way)."""
    job = stream.parse(path.read_bytes())
    P = writer.planes_of(job)
    W = max(p.shape[1] for p in P.values())
    k = (job.resolution[0] / 1200) ** 2
    return job, {c: np.pad(p, ((0, 0), (0, W - p.shape[1]))).astype(np.float32) * k
                 for c, p in P.items()}


def box_mean(P: dict, dpi: int, box) -> dict:
    y0, y1, x0, x1 = place(box, dpi)
    my, mx = (y1 - y0) // 5, (x1 - x0) // 5
    return {ch: float(p[y0 + my:y1 - my, x0 + mx:x1 - mx].mean()) for ch, p in P.items()}


def measure_4x6(name: str, media: str = "proplat"):
    """Patches of a 4x6 capture of testimages make_<name>: [(rgb, {ch: amount})]."""
    import make_testimages as mt
    img = np.asarray(getattr(mt, "make_" + name)())
    job, P = planes_drops(ROOT / f"captures/2026-12-20/{name}__{media}__std__a.prn")
    nonwhite = (img != 255).any(2)
    out = []
    for a, b in runs(nonwhite.any(1), 5):
        for c, d in runs(nonwhite.any(0), 5):
            rgb = img[(a + b) // 2, (c + d) // 2]
            out.append((tuple(int(v) for v in rgb), box_mean(P, job.resolution[0], (a, b, c, d))))
    return out


def extract_4x6_cube(media: str):
    """The cube printed on 4x6 (placement known): (chans, amount[9,9,9,nch])."""
    job, P = planes_drops(ROOT / f"captures/2026-12-20/rgb_cube9__{media}__std__a.prn")
    chans = [c for c in job.channel_order if c in P]
    n = len(LEVELS)
    amount = np.zeros((n, n, n, len(chans)), np.float32)
    for i in range(n ** 3):
        y, x = Y0 + (i // COLS) * (SIZE + GAP), X0 + (i % COLS) * (SIZE + GAP)
        m = box_mean(P, job.resolution[0], (y, y + SIZE, x, x + SIZE))
        amount[i // (n * n), (i // n) % n, i % n] = [m[c] for c in chans]
    return "".join(chans), amount


def fix_black(chans: str, amount: np.ndarray, media: str):
    """Exact black kept apart; node (0,0,0) extrapolated from gray 26 -> 13 -> 0."""
    gray = {p[0][0]: p[1] for p in measure_4x6("gray_ramp", media) if len(set(p[0])) == 1}
    black = np.array([gray[0].get(c, 0) for c in chans], np.float32)
    g13, g26 = (np.array([gray[v].get(c, 0) for c in chans]) for v in (13, 26))
    new = amount.copy()
    new[0, 0, 0] = np.clip(g13 + (g13 - g26), 0, None)
    return new, black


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
    new, black = fix_black(chans, new, "proplat")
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
    g_chans, g_amount = extract_4x6_cube("glossy2")
    g_amount, g_black = fix_black(g_chans, g_amount, "glossy2")
    g_amount[-1, -1, -1] = 0          # Canon puts no ink on paper outside the chart
    outg = ROOT / "data/canon_glossy2_std_4x6.npz"
    np.savez_compressed(outg, levels=np.array(LEVELS), channels=np.array(list(g_chans)),
                        amount=g_amount, black=g_black)
    print(f"Glossy II 4x6 table ({g_chans}, 600 dpi, drop units) -> {outg}")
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
