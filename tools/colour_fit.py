"""Fit the colour part of the "Hawk's Tune" profile to photos of lifted ColorChecker prints.

The tone curve (tools/tone_fit.py) puts the grays on the card; the colours then
still miss: less chroma than the card, some hues turned. For every chromatic
patch of every lifted chart photographed next to the card:

  1. The printer's transfer from what it was sent to what printed, in CIELab:
     chroma ratio r = C_printed / C_sent, hue shift s = h_printed - h_sent.
  2. What it must be sent to print the card's colour: C = C_card / r,
     h = h_card - s.
  3. Against what Hawk's Tune's tone curve alone sends for that patch: chroma
     gain k = C / C_tune and hue turn dh = h - h_tune.

Gains are pooled per patch (geometric mean over photos), then smoothed over hue
with a Gaussian kernel (each patch weighted by its chroma: the hue of a dull
patch says little), and tabulated every 5 degrees. The grays' a*, b* error
(printed - card) is fitted linear in L* over the measured grays and tabulated
as the opposite offset, held outside that range, faded to zero at paper white
and at black.

Photos measure chroma low: glossy prints catch room reflections the matte card
does not, and the camera is fitted on the card's pigments, not on inks. So the
correction is applied at a strength (color.colour_correct) chosen by eye.

Usage: uv run tools/colour_fit.py   -> prints the per-patch needs and the table,
                                       writes data/hawks_tune_colour.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import photo_check as pc  # noqa: E402
from make_testimages import COLORCHECKER  # noqa: E402
from pro10re import color  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PHOTOS = ROOT / "replays/photos"
OUT = ROOT / "data/hawks_tune_colour.json"
CC = np.array(COLORCHECKER, float)
TUNE = {k[5:]: v for k, v in color.HAWKS_TUNE.items() if k.startswith("lift_")}

# Lifted ColorChecker charts: photo, chart key, what each patch was sent.
CHARTS = [
    ("2026-12-20_T", "P", color.exposure(CC, 0.75)),
    ("2026-12-20_V-T2", "P", color.lift(CC, 0.0160)),
]
SIGMA = 25.0     # degrees, hue smoothing
K_RANGE = (0.8, 2.5)
DH_MAX = 20.0


def lab_of(rgb):
    return color.linear_to_lab(color.srgb_to_linear(np.asarray(rgb, float)))


def ch(lab):
    return np.hypot(lab[..., 1], lab[..., 2]), np.degrees(np.arctan2(lab[..., 2], lab[..., 1]))


def wrap(d):
    return (d + 180) % 360 - 180


def needs():
    """Per photo: (log chroma gain, hue turn, card chroma) per chromatic patch,
    and the grays' (L* sent, a*, b* printed - card)."""
    C_t, h_t = ch(lab_of(color.lift(CC, **TUNE)))
    per, grays = [], []
    for photo, key, sent in CHARTS:
        lab, _ = pc.measure(PHOTOS / f"{photo}.jpg", json.loads((PHOTOS / f"points/{photo}.json").read_text()))
        p, c, s = lab[key], lab["card"], lab_of(sent)
        (Cp, hp), (Cc, hc), (Cs, hs) = ch(p), ch(c), ch(s)
        n = slice(0, 18)                  # chromatic patches (the grays have no hue)
        r, shift = Cp[n] / Cs[n], wrap(hp[n] - hs[n])
        k = np.log((Cc[n] / r) / C_t[n])
        dh = wrap(hc[n] - shift - h_t[n])
        per.append((photo, k, dh, Cc[n]))
        L_tune = lab_of(color.lift(CC, **TUNE))[:, 0]
        for i in range(19, 23):           # n8 .. n3.5 (white: paper; black: flare)
            grays.append((L_tune[i], *(p[i, 1:] - c[i, 1:])))
    return per, np.array(grays), ch(lab_of(color.lift(CC, **TUNE)))


def fit(verbose=True):
    per, grays, (C_t, h_t) = needs()
    k = np.mean([q[1] for q in per], 0)
    dh = np.mean([q[2] for q in per], 0)
    w = np.clip(np.mean([q[3] for q in per], 0) / 30, 0.1, 1)
    hue = np.arange(0, 360, 5.0)
    K = np.exp(-0.5 * (wrap(hue[:, None] - h_t[None, :18] % 360) / SIGMA) ** 2) * w
    k_tab = np.clip(np.exp((K * k).sum(1) / K.sum(1)), *K_RANGE)
    dh_tab = np.clip((K * dh).sum(1) / K.sum(1), -DH_MAX, DH_MAX)
    A = np.c_[np.ones(len(grays)), grays[:, 0] - 60]
    ca, *_ = np.linalg.lstsq(A, grays[:, 1], rcond=None)
    cb, *_ = np.linalg.lstsq(A, grays[:, 2], rcond=None)
    lo, hi = grays[:, 0].min(), grays[:, 0].max()     # held outside the measured range
    gL = np.array([0.0, 20, lo, hi, 100])
    Lc = np.clip(gL, lo, hi)
    ga = np.where((gL > 0) & (gL < 100), -(ca[0] + ca[1] * (Lc - 60)), 0)
    gb = np.where((gL > 0) & (gL < 100), -(cb[0] + cb[1] * (Lc - 60)), 0)
    table = {"hue": hue.tolist(), "k": k_tab.round(4).tolist(), "dh": dh_tab.round(2).tolist(),
             "gray_L": gL.tolist(), "gray_a": ga.round(2).tolist(), "gray_b": gb.round(2).tolist()}
    if verbose:
        print(f"{'patch':14} {'hue':>5} {'C':>5}" + "".join(f"{q[0][11:]:>16}" for q in per)
              + f"{'mean':>14}{'table':>14}")
        hd = h_t[:18] % 360
        tk = np.interp(hd, np.r_[hue - 360, hue, hue + 360], np.tile(k_tab, 3))
        td = np.interp(hd, np.r_[hue - 360, hue, hue + 360], np.tile(dh_tab, 3))
        for i in range(18):
            print(f"{pc.NAMES[i]:14} {hd[i]:5.0f} {C_t[i]:5.1f}"
                  + "".join(f"  x{np.exp(q[1][i]):4.2f} {q[2][i]:+5.1f}d" for q in per)
                  + f"  x{np.exp(k[i]):4.2f} {dh[i]:+5.1f}d  x{tk[i]:4.2f} {td[i]:+5.1f}d")
        print("\ngrays, printed - card (a*, b*) at the tone curve's L*:")
        for g in grays:
            print(f"  L* {g[0]:5.1f}: {g[1]:+5.1f} {g[2]:+5.1f}")
        print("gray offset table (L*: da, db):",
              ", ".join(f"{l:.0f}: {a:+.1f} {b:+.1f}" for l, a, b in zip(gL, ga, gb)))
    return table


def main() -> int:
    table = fit()
    table["about"] = ("Hawk's Tune colour correction for color.colour_correct, from "
                      "tools/colour_fit.py on photos " + ", ".join(c[0] for c in CHARTS))
    OUT.write_text(json.dumps(table, indent=1) + "\n")
    print(f"\nwrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
