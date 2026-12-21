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
TUNE = {k[5:]: v for k, v in color.HAWKS_TUNE.items() if k.startswith("lift_")}   # the curve only

R30_TABLE = ROOT / "data/hawks_tune_colour_r30.json"   # the table W (R30) was printed with
W_TUNE = {"a": 0.01945, "b": 0.0000756}                 # and its tone curve


def _w(strength):
    return color.colour_correct(color.lift(CC, **W_TUNE), color.load_colour(R30_TABLE), strength,
                                gamut="exact")


# Lifted ColorChecker charts: label, photo, chart key, what each patch was sent.
CHARTS = [
    ("T", "2026-12-20_T", "P", lambda: color.exposure(CC, 0.75)),
    ("T2", "2026-12-20_V-T2", "P", lambda: color.lift(CC, 0.0160)),
    ("W half", "2026-12-20_W", "half", lambda: _w(0.5)),
    ("W full", "2026-12-20_W", "full", lambda: _w(1.0)),
]
SIGMA = 20.0       # degrees, hue smoothing
SIGMA_REL = 0.12   # relative chroma smoothing (deep blue and blue flower share a hue)
KNEE = 0.85        # colour_correct's roll-off start, relative to the cube's surface
REL = np.linspace(0.0, 1.0, 11)
K_RANGE = (0.8, 2.5)
DH_MAX = 20.0


def lab_of(rgb):
    return color.linear_to_lab(color.srgb_to_linear(np.asarray(rgb, float)))


def ch(lab):
    return np.hypot(lab[..., 1], lab[..., 2]), np.degrees(np.arctan2(lab[..., 2], lab[..., 1]))


def wrap(d):
    return (d + 180) % 360 - 180


def needs():
    """Per chart: (label, log chroma gain, hue turn, card chroma) per chromatic
    patch, against what the tone curve alone sends; and per gray (L* sent, the
    a*, b* offset it needs: the offset it was sent with minus printed - card)."""
    tune = lab_of(color.lift(CC, **TUNE))
    C_t, h_t = ch(tune)
    per, grays, cache = [], [], {}
    n = slice(0, 18)                      # chromatic patches (the grays have no hue)
    for label, photo, key, sent in CHARTS:
        if photo not in cache:
            cache[photo] = pc.measure(PHOTOS / f"{photo}.jpg",
                                      json.loads((PHOTOS / f"points/{photo}.json").read_text()))[0]
        lab = cache[photo]
        p, c, s = lab[key], lab["card"], lab_of(sent())
        (Cp, hp), (Cc, hc), (Cs, hs) = ch(p), ch(c), ch(s)
        r, shift = Cp[n] / Cs[n], wrap(hp[n] - hs[n])
        per.append((label, np.log((Cc[n] / r) / C_t[n]), wrap(hc[n] - shift - h_t[n]), Cc[n]))
        for i in range(19, 23):           # n8 .. n3.5 (white: paper; black: flare)
            grays.append((tune[i, 0], *((s[i, 1:] - tune[i, 1:]) - (p[i, 1:] - c[i, 1:]))))
    rel = C_t / np.maximum(color.gamut_chroma(tune[:, 0], np.radians(h_t)), C_t)
    return per, np.array(grays), (C_t, h_t, rel)


def fit(verbose=True):
    per, grays, (C_t, h_t, rel) = needs()
    k = np.mean([q[1] for q in per], 0)
    dh = np.mean([q[2] for q in per], 0)
    w = np.clip(np.mean([q[3] for q in per], 0) / 30, 0.1, 1)
    hue = np.arange(0, 360, 5.0)
    Kh = np.exp(-0.5 * (wrap(hue[:, None] - h_t[None, :18] % 360) / SIGMA) ** 2)      # (hue, patch)
    Kr = np.exp(-0.5 * ((REL[:, None] - rel[None, :18]) / SIGMA_REL) ** 2)            # (rel, patch)
    K = Kh[:, None, :] * Kr[None, :, :] * w                                           # (hue, rel, patch)
    k_tab = np.clip(np.exp((K * k).sum(-1) / K.sum(-1)), *K_RANGE)
    dh_tab = np.clip((K * dh).sum(-1) / K.sum(-1), -DH_MAX, DH_MAX)
    A = np.c_[np.ones(len(grays)), grays[:, 0] - 60]
    ca, *_ = np.linalg.lstsq(A, grays[:, 1], rcond=None)
    cb, *_ = np.linalg.lstsq(A, grays[:, 2], rcond=None)
    lo, hi = grays[:, 0].min(), grays[:, 0].max()     # held outside the measured range
    gL = np.array([0.0, 20, lo, hi, 100])
    Lc = np.clip(gL, lo, hi)
    ga = np.where((gL > 0) & (gL < 100), ca[0] + ca[1] * (Lc - 60), 0)
    gb = np.where((gL > 0) & (gL < 100), cb[0] + cb[1] * (Lc - 60), 0)
    table = {"knee": KNEE, "hue": hue.tolist(), "rel": REL.tolist(), "k": k_tab.round(4).tolist(),
             "dh": dh_tab.round(2).tolist(),
             "gray_L": gL.tolist(), "gray_a": ga.round(2).tolist(), "gray_b": gb.round(2).tolist()}
    if verbose:
        T = {kk: np.asarray(v, float) for kk, v in table.items()}
        hd = h_t[:18] % 360
        tk = color._lookup(T, "k", hd, rel[:18])
        td = color._lookup(T, "dh", hd, rel[:18])
        print(f"{'patch':14} {'hue':>4} {'rel':>4}" + "".join(f"{q[0]:>14}" for q in per)
              + f"{'mean':>14}{'table':>14}")
        for i in range(18):
            print(f"{pc.NAMES[i]:14} {hd[i]:4.0f} {rel[i]:4.2f}"
                  + "".join(f"  x{np.exp(q[1][i]):4.2f} {q[2][i]:+5.1f}" for q in per)
                  + f"  x{np.exp(k[i]):4.2f} {dh[i]:+5.1f}  x{tk[i]:4.2f} {td[i]:+5.1f}")
        print("\ngrays: a*, b* offset needed, at the tone curve's L*:")
        for g in grays:
            print(f"  L* {g[0]:5.1f}: {g[1]:+5.1f} {g[2]:+5.1f}")
        print("gray offset table (L*: da, db):",
              ", ".join(f"{l:.0f}: {a:+.1f} {b:+.1f}" for l, a, b in zip(gL, ga, gb)))
    return table


def main() -> int:
    table = fit()
    # Deeper blues: chosen by eye on W2 (job 57, bottom chart) over the plain fit.
    table = {k: v.tolist() if isinstance(v, np.ndarray) else v
             for k, v in color.blue_boost(table).items()}
    table["about"] = ("Hawk's Tune colour correction for color.colour_correct, from "
                      "tools/colour_fit.py on charts " + ", ".join(c[0] for c in CHARTS)
                      + ", then color.blue_boost() (deeper blues, W2)")
    OUT.write_text(json.dumps(table, indent=1) + "\n")
    print(f"\nwrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
