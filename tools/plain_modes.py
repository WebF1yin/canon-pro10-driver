"""Plain paper's Fast and Grayscale modes, from Canon's fine_ramps captures (batch 02 part C).

Reads three Letter captures of testimages fine_ramps (six ramps: grey, cyan, magenta,
yellow, red, blue, 64 steps each) on plain paper: Standard, Fast, and Standard with
Grayscale Printing ticked. Writes:

- data/canon_plain_gray_ramp.npz: the inks Canon prints for each grey value in
  Grayscale mode (65 values, 0..255; dot levels at 600 dpi). Canon turns colour into
  grey with BT.601 luma (0.299 R + 0.587 G + 0.114 B): every full and half-strength
  colour ramp step prints as the grey ramp step of that luma, within 2 levels.
- data/plain_fast_cube9.npz: a 9^3 RGB -> C, M, Y, K table for Fast (1-bit dots, so
  amounts are dot coverage, 0..1). Derived, not measured: Canon's Fast coverage of each
  ramp patch is fitted as a non-negative linear mix of its Standard ink levels for the
  same patch (about 3% coverage rms), and the fit is applied to Canon's Standard plain
  table (data/canon_plain_std_cube9.npz). Exact black is Canon's Fast black, measured.

Usage: uv run tools/plain_modes.py
"""

from __future__ import annotations

import itertools
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from pro10re import stream, writer  # noqa: E402

CAP = ROOT / "captures/2026-12-21"
STEPS = 64
PITCH = 47.86          # patch pitch in dots at 600 dpi (Edge scaled the page by 0.997)


def runs(mask: np.ndarray, minlen: int) -> list[tuple[int, int]]:
    d = np.diff(np.concatenate([[0], mask.astype(np.int8), [0]]))
    s, e = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
    return [(a, b) for a, b in zip(s, e) if b - a >= minlen]


def measure(path: Path) -> tuple[list[str], np.ndarray]:
    """Mean dot level per ramp, step and channel: [6][64][channels]."""
    job = stream.parse(path.read_bytes())
    P = writer.planes_of(job)
    W = max(p.shape[1] for p in P.values())
    P = {c: np.pad(p, ((0, 0), (0, W - p.shape[1]))).astype(np.float32) for c, p in P.items()}
    ink = sum((p > 0).astype(np.float32) for p in P.values())
    cols = runs(ink.mean(0) > 0.05, 100)
    assert len(cols) == 6, cols
    inside = np.zeros(W, bool)
    for a, b in cols:
        inside[a:b] = True
    rows = runs((ink[:, inside] > 0).mean(1) > 0.3, 10)   # the inked steps; light ones may be missing
    last = rows[-1][0]
    idx = [STEPS - 1 - round((last - a) / PITCH) for a, _ in rows]
    A = np.vstack([np.array(idx, float), np.ones(len(idx))]).T
    k, c0 = np.linalg.lstsq(A, np.array([a for a, _ in rows], float), rcond=None)[0]
    chans = [c for c in job.channel_order if c in P]
    out = np.zeros((len(cols), STEPS, len(chans)))
    for ci, (x0, x1) in enumerate(cols):
        for i in range(STEPS):
            y0 = int(round(c0 + k * i))
            for j, ch in enumerate(chans):
                out[ci, i, j] = P[ch][y0 + 8:y0 + 30, x0 + 40:x1 - 40].mean()
    return chans, out


def nnls(X: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Non-negative least squares, trying every subset of the (few) columns."""
    best, w_best = np.inf, np.zeros(X.shape[1])
    for k in range(1, X.shape[1] + 1):
        for sub in itertools.combinations(range(X.shape[1]), k):
            w, *_ = np.linalg.lstsq(X[:, sub], y, rcond=None)
            if (w >= 0).all():
                r = float(((X[:, sub] @ w - y) ** 2).sum())
                if r < best:
                    best, w_best = r, np.zeros(X.shape[1])
                    w_best[list(sub)] = w
    return w_best


def main() -> int:
    cs, std = measure(CAP / "fine_ramps__plain__std__letter.prn")
    cf, fast = measure(CAP / "fine_ramps__plain__fast__letter.prn")
    cg, gray = measure(CAP / "fine_ramps__plain__std-gray__letter.prn")
    assert cs == cg and cf == ["C", "M", "Y", "K"], (cs, cf, cg)

    # Grayscale: grey value 255 * (1 - step / 64) for steps 1..64, and white.
    values = np.linspace(0, 255, STEPS + 1)
    ramp = np.zeros((STEPS + 1, len(cg)))
    ramp[:STEPS] = gray[0][::-1]                           # value 0 (step 64) first
    np.savez_compressed(ROOT / "data/canon_plain_gray_ramp.npz", levels=values.astype(np.float32),
                        channels=np.array(cg), amount=ramp.astype(np.float32), dpi=600)

    # Fast: coverage of each ink as a mix of the Standard levels of the same patch.
    X, Y = std.reshape(-1, len(cs)), fast.reshape(-1, 4)
    Wt = np.stack([nnls(X, Y[:, j]) for j in range(4)])     # [fast ink][std ink]
    rms = np.sqrt(np.mean((X @ Wt.T - Y) ** 2, 0))
    print("Fast fit rms per ink (coverage):", dict(zip(cf, np.round(rms, 3))))
    d = np.load(ROOT / "data/canon_plain_std_cube9.npz")
    chans = [str(c) for c in d["channels"]]
    lv = d["amount"] * (1200 / int(d["dpi"])) ** 2         # drop units -> 600 dpi levels
    order = [chans.index(c) for c in cs]
    cov = np.clip(lv[..., order] @ Wt.T, 0, 1)
    cov[cov < 0.002] = 0
    black = fast[0, -1]                                    # Canon's Fast black, measured
    np.savez_compressed(ROOT / "data/plain_fast_cube9.npz", levels=d["levels"], channels=np.array(cf),
                        amount=cov.astype(np.float32), black=black.astype(np.float32),
                        top=np.array([1, 1, 1, 1]), dpi=600, unit=1.0, weights=Wt, std_channels=np.array(cs))
    print("Fast black:", dict(zip(cf, np.round(black, 3))))
    print("wrote data/canon_plain_gray_ramp.npz, data/plain_fast_cube9.npz")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
