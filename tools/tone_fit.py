"""Fit the tone curve of the "Hawk's Tune" profile to photos of printed grays next to the card.

Every printed gray in the photos (ladder columns, ColorChecker charts) was sent
to Canon's table as some value v' (the input v after whatever lift that test
used) and photographed next to the card's same gray. From each we estimate the
lift the input v needs so the print matches the card:

  1. Pool all grays into the printer's tone response: printed L* against the
     nominal L* of the value sent (a cubic over the reliable range; below printed
     L* 30 photos lose shadow detail to flare, so the slope is taken as 1 there).
  2. For each patch, needed nominal L* = sent L* + (card L* - printed L*) / slope;
     needed lift = log2(Y(needed) / Y(v)) stops.
  3. Fit lift(L) = a*d - b*d^2, d = 100 - max(L, L_FLOOR), over all estimates, weighting
     patches by how close they already were (a near miss constrains best).
     The card's white (paper-limited) and black (camera fit off at black) are
     left out.

The lift is in stops as a function of the input's lightness: zero at white,
growing into the shadows (bending over when b > 0), held constant below L_FLOOR (no data).

Usage: uv run tools/tone_fit.py   -> prints the estimates and the fitted a, b
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import photo_check as pc  # noqa: E402
from make_testimages import COLORCHECKER, LADDER  # noqa: E402
from pro10re import color  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PHOTOS = ROOT / "replays/photos"
L_FLOOR = color.LIFT_L_FLOOR


def _exp(ev):
    return lambda v: color.exposure(np.array([v], float), ev)[0]


def _lift(a):
    return lambda v: color.lift(np.array([v], float), a)[0]


A_PRINTED = 0.0160  # the a that T2 and V were printed with


# What each photographed test sent for an input gray v: {photo: {chart: [fn per column]}}
SENT = {
    "2026-12-20_U": {"ladder": [_exp(0), _exp(0.5), _exp(0.75), _exp(1.0)]},
    "2026-12-20_T": {"P": [_exp(0.75)]},
    # T2 and V photographed together; their single-sheet photos are unusable
    # (camera fit misses the card's own black by 23-25 dE00: phone tone mapping)
    "2026-12-20_V-T2": {"ladder": [_exp(0.75), _lift(0.8 * A_PRINTED), _lift(A_PRINTED),
                                   _lift(1.2 * A_PRINTED)],
                        "P": [_lift(A_PRINTED)]},
    # W: the refit curve (a d - b d^2) under the colour correction, which keeps L*
    "2026-12-20_W": {"half": [lambda v: color.lift(np.array([v], float), 0.01945, 0.0000756)[0]],
                     "full": [lambda v: color.lift(np.array([v], float), 0.01945, 0.0000756)[0]]},
}


def nominal_L(v):
    return 116 * np.cbrt(pc.srgb_to_lin(v)) - 16


def L_to_Y(L):
    f = (np.asarray(L, float) + 16) / 116
    return np.where(f > 6 / 29, f ** 3, 3 * (6 / 29) ** 2 * (f - 4 / 29))


def points():
    """(photo, input gray v, sent v', printed L*, card L* or None)."""
    card_idx = {c[0]: j for j, c in enumerate(COLORCHECKER) if len(set(c[:2])) == 1}
    out = []
    for photo, charts in SENT.items():
        corners = json.loads((PHOTOS / f"points/{photo}.json").read_text())
        lab, _ = pc.measure(PHOTOS / f"{photo}.jpg", corners)
        for chart, cols in charts.items():
            if chart.startswith("ladder"):
                L = lab[chart][:, 0].reshape(len(cols), len(LADDER))
                grays = [(i, rgb[0]) for i, rgb in enumerate(LADDER) if len(set(rgb[:2])) == 1]
            else:
                L = lab[chart][:, 0].reshape(1, 24)
                grays = [(j, COLORCHECKER[j][0]) for j in range(18, 24)]
            for c, fn in enumerate(cols):
                for i, v in grays:
                    j = card_idx.get(v)
                    out.append((photo, v, float(fn(v)), float(L[c, i]),
                                None if j is None else float(lab["card"][j, 0])))
    return out


def fit(pts, verbose=True):
    Ls = np.array([nominal_L(p[2]) for p in pts])
    Lp = np.array([p[3] for p in pts])
    ok = Lp >= 30
    F = np.polynomial.Polynomial.fit(Ls[ok], Lp[ok], 3)
    dF = F.deriv()
    lo = Ls[ok].min()
    est = []
    for p, ls, lp in zip(pts, Ls, Lp):
        photo, v, vp, _, lc = p
        if lc is None or v in (COLORCHECKER[18][0], COLORCHECKER[23][0]):
            continue
        slope = float(dF(ls)) if ls >= lo else 1.0
        need = ls + (lc - lp) / max(slope, 0.3)
        lift = np.log2(L_to_Y(need) / pc.srgb_to_lin(v))
        w = 1 / (1 + ((lc - lp) / 3) ** 2)
        est.append((photo, v, vp, lp - lc, float(lift), w))
    Lin = np.array([nominal_L(e[1]) for e in est])
    d = 100 - np.maximum(Lin, L_FLOOR)
    y, w = np.array([e[4] for e in est]), np.array([e[5] for e in est])
    a_lin = float((w * d * y).sum() / (w * d * d).sum())
    X = np.c_[d, -d * d] * np.sqrt(w)[:, None]
    (a, b), *_ = np.linalg.lstsq(X, y * np.sqrt(w), rcond=None)
    a, b = float(a), float(b)
    def rms(pred):
        return float(np.sqrt((w * (y - pred) ** 2).sum() / w.sum()))
    if verbose:
        print("printer response (printed L* vs nominal L* sent), cubic over printed L* >= 30:")
        print("  " + "  ".join(f"{s:.0f}->{F(s):.1f}" for s in (50, 60, 70, 80, 90, 95, 99)))
        print(f"\n{'photo':16} {'gray':>4} {'sent':>6} {'miss L*':>8} {'needs':>7} {'weight':>6}")
        for photo, v, vp, miss, lift, wt in est:
            print(f"{photo:16} {v:4d} {vp:6.1f} {miss:+8.1f} {lift:+6.2f}st {wt:6.2f}")
        print("\nweighted mean need per gray, per photo and pooled; then the two fits:")
        grays = sorted({e[1] for e in est}, reverse=True)
        print(f"  {'':16}" + "".join(f"{f'{v} (L*{nominal_L(v):.0f})':>13}" for v in grays))
        def mean(sel):
            return sum(e[4] * e[5] for e in sel) / sum(e[5] for e in sel) if sel else float("nan")
        for ph in list(SENT) + [None]:
            row = [mean([e for e in est if e[1] == v and ph in (None, e[0])]) for v in grays]
            print(f"  {ph or 'pooled':16}" + "".join(f"{m:+12.2f} " for m in row))
        dd = np.array([100 - max(nominal_L(v), L_FLOOR) for v in grays])
        print(f"  {'linear fit':16}" + "".join(f"{m:+12.2f} " for m in a_lin * dd))
        print(f"  {'curved fit':16}" + "".join(f"{m:+12.2f} " for m in a * dd - b * dd * dd))
        print(f"\nlinear: lift = {a_lin:.5f}*d  (weighted rms {rms(a_lin * d):.3f} stop)")
        print(f"curved: lift = {a:.5f}*d - {b:.7f}*d^2, d = 100 - max(L*, {L_FLOOR:g})"
              f"  (weighted rms {rms(a * d - b * d * d):.3f} stop)")
        print(f"        shadows {a * 64 - b * 64 * 64:.2f} stop, mid gray {a * 50 - b * 2500:.2f};"
              f" tone slope at white {1 - np.log(2) * a * 116 / 3:.2f}")
    return a, b


def main() -> int:
    fit(points())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
