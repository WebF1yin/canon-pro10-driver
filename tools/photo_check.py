"""Measure printed ColorChecker charts in a photo, using the real card in the
same photo as the colour reference.

The photo shows the physical X-Rite ColorChecker (24 patches) and one or more
prints of testimages make_colorchecker. For each chart we give the centres of
its four corner patches (in chart order: 1 dark skin, 6 bluish green, 19 white,
24 black); the other centres are interpolated, so a print may be rotated
relative to the card.

Camera model: decode the JPEG's sRGB curve, then fit linear camera RGB -> XYZ
with a 3x3 matrix plus offset over the card's 24 patches (their published
sRGB values -> XYZ, D65). Every chart is measured through that model, and each
printed patch is compared with the card's same patch (both measured, so
uniform camera errors cancel) and with the target value, as CIEDE2000.

Lighting: phone photos of a desk are rarely evenly lit (a 4x6 sheet can fall
off 30% from one end to the other) and phones tone-map large white areas
differently from small patches. If "<chart>_paper" lists points on the blank
paper around a print, the paper's brightness is fitted (a + bx + cy + dxy, per
channel, linear light) and each patch is divided by the paper at its own
position, then scaled so paper white equals the card's white patch. The result
is media-relative: it judges the ink, assuming the paper is about as white as
the card's patch 19 (L* 96).

Usage: uv run tools/photo_check.py PHOTO.jpg CORNERS.json
CORNERS.json: {"card": [[x,y]*4], "P": [[x,y]*4], "P_paper": [[x,y], ...], ...}
              (pixel coords; charts by patches 1, 6, 19, 24)
A chart named "ladder..." is the 13 x 4 exposure ladder (testimages
make_exposure_ladder): corners are the centres of patch 1 and patch 13 of the
first column, then of the last column; patches are listed column by column.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_testimages import COLORCHECKER  # noqa: E402

NAMES = ["dark skin", "light skin", "blue sky", "foliage", "blue flower", "bluish green",
         "orange", "purplish blue", "moderate red", "purple", "yellow green", "orange yellow",
         "blue", "green", "red", "yellow", "magenta", "cyan",
         "white", "neutral 8", "neutral 6.5", "neutral 5", "neutral 3.5", "black"]
M_SRGB = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
WHITE = M_SRGB.sum(1)


def srgb_to_lin(v):
    v = np.asarray(v, np.float64) / 255
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


def xyz_to_lab(xyz):
    t = xyz / WHITE
    f = np.where(t > (6 / 29) ** 3, np.cbrt(t), t / (3 * (6 / 29) ** 2) + 4 / 29)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def de2000(a, b):
    L1, a1, b1 = a[..., 0], a[..., 1], a[..., 2]
    L2, a2, b2 = b[..., 0], b[..., 1], b[..., 2]
    C1, C2 = np.hypot(a1, b1), np.hypot(a2, b2)
    Cm = (C1 + C2) / 2
    G = 0.5 * (1 - np.sqrt(Cm ** 7 / (Cm ** 7 + 25 ** 7)))
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    C1p, C2p = np.hypot(a1p, b1), np.hypot(a2p, b2)
    h1p, h2p = np.degrees(np.arctan2(b1, a1p)) % 360, np.degrees(np.arctan2(b2, a2p)) % 360
    dL, dC = L2 - L1, C2p - C1p
    dh = h2p - h1p
    dh = np.where(C1p * C2p == 0, 0, np.where(dh > 180, dh - 360, np.where(dh < -180, dh + 360, dh)))
    dH = 2 * np.sqrt(C1p * C2p) * np.sin(np.radians(dh / 2))
    Lm, Cmp = (L1 + L2) / 2, (C1p + C2p) / 2
    hs = h1p + h2p
    hm = np.where(C1p * C2p == 0, hs, np.where(abs(h1p - h2p) <= 180, hs / 2,
                                               np.where(hs < 360, (hs + 360) / 2, (hs - 360) / 2)))
    T = (1 - 0.17 * np.cos(np.radians(hm - 30)) + 0.24 * np.cos(np.radians(2 * hm))
         + 0.32 * np.cos(np.radians(3 * hm + 6)) - 0.20 * np.cos(np.radians(4 * hm - 63)))
    SL = 1 + 0.015 * (Lm - 50) ** 2 / np.sqrt(20 + (Lm - 50) ** 2)
    SC, SH = 1 + 0.045 * Cmp, 1 + 0.015 * Cmp * T
    RT = (-2 * np.sqrt(Cmp ** 7 / (Cmp ** 7 + 25 ** 7))
          * np.sin(np.radians(60 * np.exp(-(((hm - 275) / 25) ** 2)))))
    return np.sqrt((dL / SL) ** 2 + (dC / SC) ** 2 + (dH / SH) ** 2 + RT * (dC / SC) * (dH / SH))


def grid(corners, nx: int, ny: int) -> np.ndarray:
    """nx * ny centres, row by row, bilinear from the four corner centres
    (first row first, last; last row first, last)."""
    p1, p2, p3, p4 = (np.asarray(c, float) for c in corners)
    out = []
    for r in range(ny):
        v = r / (ny - 1)
        for c in range(nx):
            u = c / (nx - 1)
            out.append((1 - u) * (1 - v) * p1 + u * (1 - v) * p2 + (1 - u) * v * p3 + u * v * p4)
    return np.array(out)


def centres(corners) -> np.ndarray:
    """24 patch centres from the centres of patches 1, 6, 19, 24 (bilinear)."""
    return grid(corners, 6, 4)


def chart_centres(name: str, corners) -> np.ndarray:
    return grid(corners, 13, 4) if name.startswith("ladder") else centres(corners)


def sample(img: np.ndarray, pts: np.ndarray) -> np.ndarray:
    """Median RGB in a box a quarter of the patch pitch wide around each centre."""
    pitch = np.linalg.norm(pts[1] - pts[0])
    r = max(2, int(pitch * 0.18))
    return np.array([np.median(img[int(y) - r:int(y) + r, int(x) - r:int(x) + r].reshape(-1, 3), 0)
                     for x, y in pts])


def measure(photo: Path, corners: dict) -> tuple[dict, np.ndarray]:
    """Lab of every chart (and of the card, key "card") through the camera model
    fitted on the card; charts lighting-corrected when "<chart>_paper" is given
    (their uncorrected values under "<chart> raw"). Also returns the card fit dE00."""
    img = np.asarray(Image.open(photo).convert("RGB"))
    target_xyz = srgb_to_lin(COLORCHECKER) @ M_SRGB.T
    charts = {k: v for k, v in corners.items() if not k.endswith("_paper") and k != "heads"}
    at = {k: chart_centres(k, v) for k, v in charts.items()}
    lin = {k: srgb_to_lin(sample(img, at[k])) for k in charts}
    for k in list(charts):
        paper = corners.get(k + "_paper")
        if not paper:
            continue
        pp = np.asarray(paper, float)
        pv = srgb_to_lin(np.array([np.median(img[int(y) - 10:int(y) + 10, int(x) - 10:int(x) + 10]
                                             .reshape(-1, 3), 0) for x, y in pp]))
        def basis(q):
            return np.c_[np.ones(len(q)), q[:, 0], q[:, 1], q[:, 0] * q[:, 1]]
        coef, *_ = np.linalg.lstsq(basis(pp), pv, rcond=None)
        Y = pv @ [0.2126, 0.7152, 0.0722]
        print(f"{k}: paper brightness varies {Y.min() / Y.max():.2f}x across the sheet;"
              f" paper / card white {Y.mean() / (lin['card'][18] @ [0.2126, 0.7152, 0.0722]):.2f}")
        lin[k + " raw"] = lin[k]
        lin[k] = lin[k] / (basis(at[k]) @ coef) * lin["card"][18]
    M, *_ = np.linalg.lstsq(np.c_[lin["card"], np.ones(24)], target_xyz, rcond=None)
    lab = {k: xyz_to_lab(np.c_[v, np.ones(len(v))] @ M) for k, v in lin.items()}
    return lab, de2000(lab["card"], xyz_to_lab(target_xyz))


def report_ladder(k: str, lab: np.ndarray, card: np.ndarray, heads: list[str]) -> None:
    from make_testimages import LADDER
    lab = lab.reshape(4, 13, 3)
    print(f"\n{k}: dL* (dE00) against the card's same patch, per column")
    print(f"  {'patch':14}" + "".join(f"{h:>12}" for h in heads))
    idx = {tuple(c): j for j, c in enumerate(COLORCHECKER)}
    for i, rgb in enumerate(LADDER):
        j = idx.get(tuple(rgb))
        if j is None:
            print(f"  {'gray ' + str(rgb[0]):14}" + "".join(f"{lab[r, i, 0]:8.1f} L* " for r in range(4)))
            continue
        dE = de2000(lab[:, i], np.repeat(card[j:j + 1], 4, 0))
        print(f"  {NAMES[j]:14}" + "".join(f"{lab[r, i, 0] - card[j, 0]:+7.1f} ({dE[r]:4.1f})" for r in range(4)))
    js = [idx.get(tuple(rgb)) for rgb in LADDER]
    on = [i for i, j in enumerate(js) if j is not None]
    gray = [i for i in on if js[i] >= 18]
    dL = np.abs(lab[:, gray, 0] - card[[js[i] for i in gray], 0])
    dE = np.array([de2000(lab[r, on], card[[js[i] for i in on]]) for r in range(4)])
    print(f"  {'grays mean|dL|':14}" + "".join(f"{v:12.1f}" for v in dL.mean(1)))
    print(f"  {'all mean dE00':14}" + "".join(f"{v:12.1f}" for v in dE.mean(1)))


def main() -> int:
    photo, corners = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text())
    lab, fit = measure(photo, corners)
    target_lab = xyz_to_lab(srgb_to_lin(COLORCHECKER) @ M_SRGB.T)
    print(f"camera fit on the card: mean dE00 {fit.mean():.2f}, max {fit.max():.2f} ({NAMES[fit.argmax()]})")
    for k in lab:
        if k == "card" or k.endswith(" raw") and k.startswith("ladder"):
            continue
        if k.startswith("ladder"):
            report_ladder(k, lab[k], lab["card"], corners.get("heads", ["Canon", "+1/2", "+3/4", "+1"]))
            continue
        d_card, d_tgt = de2000(lab[k], lab["card"]), de2000(lab[k], target_lab)
        dL = (lab[k] - lab["card"])[:, 0]
        print(f"\n{k}: mean dE00 vs card {d_card.mean():.2f} (max {d_card.max():.2f}),"
              f" vs target {d_tgt.mean():.2f}; mean dL* {dL.mean():+.1f}")
        if k.endswith(" raw"):
            continue
        print(f"  {'patch':14} {'L* a* b* print':>20} {'card':>20}  dE  dL   dC")
        for i, n in enumerate(NAMES):
            pl, cl = lab[k][i], lab["card"][i]
            dc = np.hypot(*pl[1:]) - np.hypot(*cl[1:])
            print(f"  {n:14} {pl[0]:6.1f}{pl[1]:7.1f}{pl[2]:7.1f} {cl[0]:6.1f}{cl[1]:7.1f}{cl[2]:7.1f}"
                  f" {d_card[i]:4.1f} {pl[0]-cl[0]:+4.1f} {dc:+5.1f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
