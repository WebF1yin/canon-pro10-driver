"""RGB -> PRO-10 ink planes using Canon's own ink table (tools/canon_lut.py).

Prototype of Canon's colour pipeline, outside Gutenprint:
  1. RGB -> ink amount per channel by tetrahedral interpolation of the 9x9x9
     table measured from Canon's driver (amount = mean dot level: 1.0 = a level-1
     dot on every pixel, 1.66 = every pixel inked, two thirds at level 2).
  2. Amount -> dot levels by an ordered blue-noise dither. Like Canon, level 1
     fills first; level 2 replaces level-1 dots only above 100%.
Each channel uses the same blue-noise tile at a different offset, so dots of
different inks overlap about as often as chance (what Canon does for most pairs).

Profiles: Canon's table can be fed a brightened image first (lift(), or
exposure() in early tests): "Hawk's Tune", the less-ink profile for papers that
print Canon's recipe too dark.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
LUT = ROOT / "data/canon_proplat_std_4x6.npz"
NOISE = ROOT / "data/bluenoise128.npy"


# The user's papers (Canon budget 4x6 glossy, 8x10 matte, 11x14 semi-gloss) print
# Canon's recipe dark: the user has always raised exposure about 3/4 stop before
# printing, with any driver, and photos next to the card agree (R24, S). Tests T and
# U lifted 3/4 stop with exposure(); tools/tone_fit.py then fitted lift(), which
# lifts the shadows more and the light grays less: the "Hawk's Tune" profile.
# First fit (T + U) a straight line, a = 0.0160 (printed as T2, V); with the V-T2
# photo added the needs bend: 0.36/0.60/0.73/0.95 stop at n8..n3.5, fitted by
# a*d - b*d^2 to 0.35/0.58/0.77/0.93 (weighted rms 0.081 stop, line 0.092); W
# printed with that (a 0.01945, b 0.0000756). With W: needs 0.37/0.60/0.72/0.91,
# fit 0.36/0.58/0.76/0.89 (rms 0.084). Then the colour correction (colour_fit.py,
# full strength: the user's pick on W).
LIFT_L_FLOOR = 36.0   # ColorChecker neutral 3.5: the darkest gray the photos measure
HAWKS_TUNE_COLOUR = ROOT / "data/hawks_tune_colour.json"
GAMUT = ROOT / "data/srgb_gamut_chroma.npz"
HAWKS_TUNE_GRID = ROOT / "data/hawks_tune_grid33.npz"   # baked for the C filter   # smoothed max_chroma table (gamut_chroma)
HAWKS_TUNE = {"lift_a": 0.02051, "lift_b": 0.0001031,     # tone_fit on photos T, U, V-T2, W
              "colour": HAWKS_TUNE_COLOUR, "colour_strength": 1.0}
# Profiles: keyword args for render(). Shipped names (user's choice, 2026-12-20):
# "Hawk's Tune" for the lifted profile, for papers that print Canon's recipe dark.
PROFILES = {"canon": {}, "hawks_tune": HAWKS_TUNE}
PROFILE_NAMES = {"canon": "Canon", "hawks_tune": "Hawk's Tune"}


def srgb_to_linear(v: np.ndarray) -> np.ndarray:
    v = np.asarray(v, np.float64) / 255
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0, 1)
    return 255 * np.where(x <= 0.0031308, 12.92 * x, 1.055 * x ** (1 / 2.4) - 0.055)


def exposure(rgb: np.ndarray, ev: float, knee: float = 0.5) -> np.ndarray:
    """sRGB 0-255 (any shape) -> sRGB float, `ev` stops brighter, highlights rolled off.

    Per channel in linear light, like an editor's exposure slider: x * 2**ev up to
    the output `knee`, then a Reinhard shoulder that reaches white exactly, with the
    gain's slope at the knee and a slope of 0.3 (ev 0.75) at white, so highlights
    keep their separation instead of clipping. ev <= 0 returns the input.
    """
    if ev <= 0:
        return np.asarray(rgb, np.float32)
    g = 2.0 ** ev
    t = knee / g                                   # input where the shoulder starts
    a = g * (1 - t) / (1 - knee)                   # shoulder slope at its start, scaled
    x = srgb_to_linear(rgb)
    u = np.clip((x - t) / (1 - t), 0, 1)
    y = np.where(x <= t, g * x, knee + (1 - knee) * a * u / (1 + (a - 1) * u))
    return linear_to_srgb(y).astype(np.float32)


def lift(rgb: np.ndarray, a: float, b: float = 0.0, floor: float = LIFT_L_FLOOR) -> np.ndarray:
    """sRGB 0-255 -> sRGB float: each channel x -> x * 2**(a*d - b*d**2) in linear
    light, d = 100 - L, L the channel's own lightness (L*) held at `floor` below
    it (smoothly).

    So the lift is 0 at white, grows with darkness (bending over when b > 0), and
    is a constant gain in the deep shadows; black stays black. Monotone while
    a > 2*b*(100 - floor) and a < 3/(116 ln 2) (the slope at white stays
    positive). Hawk's Tune's a, b come from tools/tone_fit.py.
    """
    x = srgb_to_linear(rgb)
    L = 116 * np.cbrt(x) - 16
    Lm = 2.0 * np.logaddexp(L / 2.0, floor / 2.0)     # smooth max(L, floor)
    d = np.clip(100 - Lm, 0, None)
    return linear_to_srgb(x * 2.0 ** (a * d - b * d * d)).astype(np.float32)


# sRGB (D65) <-> CIELab, for the colour correction.
_M = np.array([[0.4124564, 0.3575761, 0.1804375],
               [0.2126729, 0.7151522, 0.0721750],
               [0.0193339, 0.1191920, 0.9503041]])
_M_INV = np.linalg.inv(_M)
_WHITE = _M.sum(1)


def _f(t):
    return np.where(t > (6 / 29) ** 3, np.cbrt(t), t / (3 * (6 / 29) ** 2) + 4 / 29)


def _finv(f):
    return np.where(f > 6 / 29, f ** 3, 3 * (6 / 29) ** 2 * (f - 4 / 29))


def linear_to_lab(x: np.ndarray) -> np.ndarray:
    f = _f((x @ _M.T) / _WHITE)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]),
                     200 * (f[..., 1] - f[..., 2])], -1)


def lab_to_linear(lab: np.ndarray) -> np.ndarray:
    fy = (lab[..., 0] + 16) / 116
    xyz = np.stack([_finv(fy + lab[..., 1] / 500), _finv(fy), _finv(fy - lab[..., 2] / 200)], -1)
    return (xyz * _WHITE) @ _M_INV.T


def max_chroma(L: np.ndarray, h: np.ndarray, step: float = 1.0, top: float = 200.0,
               iters: int = 12, chunk: int = 16384) -> np.ndarray:
    """Largest CIELab chroma inside the sRGB cube at lightness L, hue h (radians).

    The outermost one: near yellow a constant-hue line leaves the cube and comes
    back in at the corner, so this scans outward in `step`s for the last inside
    point, then bisects to the edge after it. (An island narrower than `step` can
    be missed; colour_correct guards with the input's own chroma.)
    """
    L, h = np.broadcast_arrays(np.asarray(L, float), np.asarray(h, float))
    Lf, hf = L.ravel(), h.ravel()
    out = np.empty(Lf.size)
    grid = np.arange(0.0, top + step, step)
    def inside(l, c, s, cc):
        x = lab_to_linear(np.stack(np.broadcast_arrays(l, cc * c, cc * s), -1))
        return ((x >= -1e-9) & (x <= 1 + 1e-9)).all(-1)
    for i in range(0, Lf.size, chunk):
        l = Lf[i:i + chunk, None]
        c, s = np.cos(hf[i:i + chunk])[:, None], np.sin(hf[i:i + chunk])[:, None]
        ok = inside(l, c, s, grid[None, :])
        lo = grid[ok.shape[1] - 1 - np.argmax(ok[:, ::-1], 1)]
        hi = lo + step
        for _ in range(iters):
            mid = (lo + hi) / 2
            m = inside(l[:, 0], c[:, 0], s[:, 0], mid)
            lo, hi = np.where(m, mid, lo), np.where(m, hi, mid)
        out[i:i + chunk] = lo
    return out.reshape(L.shape)


def build_gamut(dL: float = 0.5, dh: float = 0.25, sL: float = 1.0, sh: float = 2.0,
                path: Path = GAMUT) -> None:
    """Tabulate max_chroma over L* x hue and smooth it (Gaussian, sL in L*, sh degrees).

    The exact largest chroma jumps with hue where the cube's surface runs along a
    hue line (yellow and cyan at high L*: 66 -> 93 within 0.14 degrees at L* 93),
    and a correction keyed to it jumps with it. Smoothed, it ramps instead.
    """
    Ls, hs = np.arange(0, 100 + dL / 2, dL), np.arange(0, 360, dh)
    LL, HH = np.meshgrid(Ls, hs, indexing="ij")
    raw = max_chroma(LL, np.radians(HH))

    def kern(s, d):
        r = int(np.ceil(3 * s / d))
        k = np.exp(-0.5 * (np.arange(-r, r + 1) * d / s) ** 2)
        return k / k.sum(), r
    kh, rh = kern(sh, dh)
    sm = sum(w * np.roll(raw, j - rh, axis=1) for j, w in enumerate(kh))      # hue: periodic
    kl, rl = kern(sL, dL)
    pad = np.pad(sm, ((rl, rl), (0, 0)), mode="edge")
    out = sum(w * pad[j:j + raw.shape[0]] for j, w in enumerate(kl))
    out[0] = out[-1] = 0                                                       # black, white
    np.savez_compressed(path, L=Ls, hue=hs, chroma=out.astype(np.float32),
                        about=f"max_chroma smoothed: sigma {sL} L*, {sh} deg hue")


_GAMUT_TAB = None


def gamut_chroma(L: np.ndarray, h: np.ndarray) -> np.ndarray:
    """Smoothed largest chroma in the sRGB cube at L*, hue h (radians): bilinear in
    the build_gamut table (built and saved on first use)."""
    global _GAMUT_TAB
    if _GAMUT_TAB is None:
        if not GAMUT.exists():
            build_gamut()
        d = np.load(GAMUT)
        _GAMUT_TAB = (d["L"], d["hue"], d["chroma"].astype(np.float64))
    Ls, hs, tab = _GAMUT_TAB
    L, h = np.broadcast_arrays(np.asarray(L, float), np.asarray(h, float))
    fl = np.clip(L / (Ls[1] - Ls[0]), 0, len(Ls) - 1 - 1e-9)
    fh = (np.degrees(h) % 360) / (hs[1] - hs[0])
    i, j = fl.astype(int), fh.astype(int) % len(hs)
    tl, th = fl - i, fh - np.floor(fh)
    j1 = (j + 1) % len(hs)
    return ((1 - tl) * ((1 - th) * tab[i, j] + th * tab[i, j1])
            + tl * ((1 - th) * tab[i + 1, j] + th * tab[i + 1, j1]))


def load_colour(path: Path) -> dict:
    import json
    return {k: np.asarray(v, float) for k, v in json.loads(Path(path).read_text()).items()
            if isinstance(v, (list, int, float))}


def blue_boost(table: dict, k_gain: float = 1.15, dh: float = 5.0, centre: float = 290.0,
               width: float = 25.0, rel_lo: float = 0.45, rel_hi: float = 0.6) -> dict:
    """A copy of a hue x rel colour table with deep blues (Lab hue near `centre`,
    rel above rel_lo..rel_hi) given `k_gain` more chroma and turned `dh` degrees
    toward purple; pale blues (blue sky, blue flower: rel < 0.45) untouched."""
    t = {k: np.array(v, float) for k, v in table.items()}
    wh = np.exp(-0.5 * (((t["hue"] - centre + 180) % 360 - 180) / width) ** 2)
    x = np.clip((t["rel"] - rel_lo) / (rel_hi - rel_lo), 0, 1)
    w = wh[:, None] * (x * x * (3 - 2 * x))[None, :]
    t["k"] = t["k"] * k_gain ** w
    t["dh"] = t["dh"] + dh * w
    return t


def _lookup(table: dict, key: str, hd: np.ndarray, rel: np.ndarray) -> np.ndarray:
    """table[key] over hue (degrees, periodic) or over hue x table["rel"] (linear)."""
    hue, v = table["hue"], np.asarray(table[key], float)
    hp = np.r_[hue - 360, hue, hue + 360]
    if v.ndim == 1:
        return np.interp(hd, hp, np.tile(v, 3))
    cols = np.stack([np.interp(hd, hp, np.tile(v[:, j], 3)) for j in range(v.shape[1])], -1)
    r = table["rel"]
    j = np.clip(np.searchsorted(r, rel) - 1, 0, len(r) - 2)
    t = np.clip((rel - r[j]) / (r[j + 1] - r[j]), 0, 1)
    lo = np.take_along_axis(cols, j[..., None], -1)[..., 0]
    hi = np.take_along_axis(cols, j[..., None] + 1, -1)[..., 0]
    return lo + t * (hi - lo)


def colour_correct(rgb: np.ndarray, table: dict, strength: float = 1.0,
                   knee: float = 0.8, gamut: str = "smooth") -> np.ndarray:
    """sRGB 0-255 (..., 3) -> sRGB float: a profile's colour correction, after its tone curve.

    In CIELab of the input: chroma times k**strength, hue turned by strength * dh,
    k and dh tabulated in `table` (tools/colour_fit.py) over hue, or over hue and
    rel (chroma relative to the largest at that L and hue: blue and blue flower
    share a hue but not a correction),
    then a*, b* shifted by strength * (da(L), db(L)) to balance the grays. Lightness
    is kept. Near the sRGB cube's surface the chroma gain rolls off: relative to
    the largest chroma at that L and the new hue, chroma follows the gain up to
    `knee`, then a Reinhard shoulder that puts the surface back on the surface, so
    the most saturated inputs stay the most saturated and nothing clips. The hue
    turn fades out toward the surface (by 1 - rel**4, rel = chroma / largest
    chroma) and the gray offset fades with saturation (by (1 - rel)**2), so the
    cube's surface, its corners (pure primaries) included, maps onto itself.

    gamut: "smooth" measures the surface with gamut_chroma (continuous); "exact"
    with max_chroma, as charts W and W2 were printed (it has seams near yellow
    and cyan, see build_gamut).
    """
    surface = {"smooth": gamut_chroma, "exact": max_chroma}[gamut]
    if "knee" in table:
        knee = float(table["knee"])
    rgb = np.asarray(rgb, np.float64)
    lab = linear_to_lab(srgb_to_linear(rgb))
    L = np.clip(lab[..., 0], 0, 100)
    C, h = np.hypot(lab[..., 1], lab[..., 2]), np.arctan2(lab[..., 2], lab[..., 1])
    hd = np.degrees(h) % 360
    cm = np.maximum(surface(L, h), C)                   # the input itself is inside
    rel = np.clip(C / np.maximum(cm, 1e-6), 0, 1)       # 1 on the cube's surface
    k = _lookup(table, "k", hd, rel) ** strength
    fade = 1 - rel ** 4
    h2 = h + fade * np.radians(strength * _lookup(table, "dh", hd, rel))
    cm2 = np.maximum(surface(L, h2), np.maximum((1 - fade) * cm, 1e-6))
    q = k * C / cm2                      # asked-for chroma, relative to the surface
    top = k * cm / cm2                   # what the surface itself is asked for
    a = (top - knee) / (1 - knee)
    u = np.clip((q - knee) / np.maximum(top - knee, 1e-9), 0, 1)
    shoulder = knee + (1 - knee) * a * u / (1 + (a - 1) * u)
    q = np.where((top > 1) & (q > knee), shoulder, q)
    C2 = q * cm2
    da = strength * (1 - rel) ** 2 * np.interp(L, table["gray_L"], table["gray_a"])
    db = strength * (1 - rel) ** 2 * np.interp(L, table["gray_L"], table["gray_b"])
    out = np.stack([L, C2 * np.cos(h2) + da, C2 * np.sin(h2) + db], -1)
    return linear_to_srgb(lab_to_linear(out)).astype(np.float32)


def load_lut(path: Path = LUT):
    d = np.load(path)
    return d["levels"].astype(np.float32), "".join(d["channels"]), d["amount"], d.get("black")


def tetra(rgb: np.ndarray, levels: np.ndarray, table: np.ndarray) -> np.ndarray:
    """Tetrahedral interpolation. rgb (..., 3) 0-255, table (n, n, n, C) -> (..., C)."""
    n = len(levels)
    v = rgb.reshape(-1, 3).astype(np.float32)
    i = np.clip(np.searchsorted(levels, v, side="right") - 1, 0, n - 2)
    f = (v - levels[i]) / (levels[i + 1] - levels[i])
    order = np.argsort(-f, axis=1)                     # walk the axes, largest fraction first
    fs = np.take_along_axis(f, order, axis=1)
    w = np.stack([1 - fs[:, 0], fs[:, 0] - fs[:, 1], fs[:, 1] - fs[:, 2], fs[:, 2]], axis=1)
    out = np.zeros((len(v), table.shape[-1]), np.float32)
    idx = i.copy()
    out += w[:, :1] * table[idx[:, 0], idx[:, 1], idx[:, 2]]
    rows = np.arange(len(v))
    for k in range(3):
        idx[rows, order[:, k]] += 1
        out += w[:, k + 1:k + 2] * table[idx[:, 0], idx[:, 1], idx[:, 2]]
    return out.reshape(*rgb.shape[:-1], table.shape[-1])


def blue_noise(size: int = 128, sigma: float = 1.5, seed: int = 1) -> np.ndarray:
    """Void-and-cluster threshold tile, ranks scaled to (0, 1)."""
    rng = np.random.default_rng(seed)
    yy, xx = np.meshgrid(np.arange(size), np.arange(size), indexing="ij")
    dy, dx = np.minimum(yy, size - yy), np.minimum(xx, size - xx)
    kern = np.exp(-(dy ** 2 + dx ** 2) / (2 * sigma ** 2)).astype(np.float64)
    K = np.fft.fft2(kern)

    def energy(b):
        return np.fft.ifft2(np.fft.fft2(b) * K).real

    def shifted(y, x):
        return np.roll(np.roll(kern, y, 0), x, 1)

    b = np.zeros((size, size), bool)
    b.flat[rng.choice(size * size, size * size // 10, replace=False)] = True
    E = energy(b)
    while True:                                        # settle the initial pattern
        c = np.unravel_index(np.argmax(np.where(b, E, -np.inf)), b.shape)
        b[c] = False; E -= shifted(*c)
        v = np.unravel_index(np.argmin(np.where(b, np.inf, E)), b.shape)
        b[v] = True; E += shifted(*v)
        if v == c:
            break
    rank = np.zeros((size, size), np.int64)
    ones = int(b.sum())
    b1, E1 = b.copy(), E.copy()
    for r in range(ones - 1, -1, -1):                  # phase 1: remove tightest clusters
        c = np.unravel_index(np.argmax(np.where(b1, E1, -np.inf)), b.shape)
        b1[c] = False; E1 -= shifted(*c); rank[c] = r
    for r in range(ones, size * size):                 # phases 2-3: fill largest voids
        v = np.unravel_index(np.argmin(np.where(b, np.inf, E)), b.shape)
        b[v] = True; E += shifted(*v); rank[v] = r
    return ((rank + 0.5) / (size * size)).astype(np.float32)


def noise_tile() -> np.ndarray:
    if not NOISE.exists():
        NOISE.parent.mkdir(parents=True, exist_ok=True)
        np.save(NOISE, blue_noise())
    return np.load(NOISE)


# Per-channel offsets into the tile (any distinct, far-apart shifts will do).
OFFSETS = {ch: ((37 * k) % 128, (71 * k + 19) % 128) for k, ch in enumerate("CMYKcmRkHPQ")}


def dither(amount: np.ndarray, ch: str, max_level: int = 2) -> np.ndarray:
    """Amount (H, W) in level-1 dot units -> dot levels 0..max_level."""
    T = noise_tile()
    oy, ox = OFFSETS[ch]
    T = np.roll(T, (oy, ox), (0, 1))
    h, w = amount.shape
    T = np.tile(T, (-(-h // T.shape[0]), -(-w // T.shape[1])))[:h, :w]
    out = (T < amount).astype(np.uint8)
    for lv in range(2, max_level + 1):
        out += T < amount - (lv - 1)
    return out


def load_grid(path: Path = HAWKS_TUNE_GRID):
    """A baked profile (tools/bake_driver_tables.py): (levels, (n, n, n, 3) sRGB) float32."""
    d = np.load(path)
    return d["levels"].astype(np.float32), (d["q"].astype(np.float32) / 256).astype(np.float32)


def separate(img: np.ndarray, lut=None, ev: float = 0.0,
             lift_a: float = 0.0, lift_b: float = 0.0, colour=None,
             colour_strength: float = 1.0, grid=None) -> dict[str, np.ndarray]:
    """RGB image (H, W, 3) 0-255 -> {channel: amount (H, W) float32}.
    ev: exposure() lift (tests T, U); lift_a, lift_b: lift() curve (Hawk's Tune);
    colour: colour_correct() table (or its path) applied after the curve;
    grid: a baked profile (load_grid) in place of all three, as the C filter does it."""
    levels, chans, table, black = lut or load_lut()
    flat = img.reshape(-1, 3)
    uniq, inv = np.unique(flat, axis=0, return_inverse=True)
    if grid is not None:
        rgb = tetra(uniq, *grid)
    else:
        rgb = exposure(uniq, ev)
        if lift_a:
            rgb = lift(rgb, lift_a, lift_b)
        if colour is not None:
            rgb = colour_correct(rgb, colour if isinstance(colour, dict) else load_colour(colour),
                                 colour_strength)
    u = tetra(rgb, levels, table)
    if black is not None:                  # Canon prints exact black as k only
        u[(uniq == 0).all(1)] = black
    amt = u[inv.ravel()].reshape(*img.shape[:2], -1)
    return {ch: amt[..., j] for j, ch in enumerate(chans)}


def render(img: np.ndarray, scale: int, offset: tuple[int, int], shape: tuple[int, int],
           max_levels: dict[str, int] | None = None, ev: float = 0.0,
           lift_a: float = 0.0, lift_b: float = 0.0, colour=None,
           colour_strength: float = 1.0, lut=None, grid=None) -> dict[str, np.ndarray]:
    """Separate an image, place it on the device grid and dither it.

    scale: device dots per image pixel; offset: (y, x) dots cut from the top-left
    (the printer's margins); shape: (height, width) of the planes.
    """
    amounts = separate(img, lut, ev=ev, lift_a=lift_a, lift_b=lift_b, colour=colour,
                       colour_strength=colour_strength, grid=grid)
    planes = {}
    for ch, a in amounts.items():
        if not a.any():
            continue
        a = np.repeat(np.repeat(a, scale, 0), scale, 1)[offset[0]:, offset[1]:]
        a = np.pad(a, ((0, max(0, shape[0] - a.shape[0])), (0, max(0, shape[1] - a.shape[1]))))
        planes[ch] = dither(a[:shape[0], :shape[1]], ch, (max_levels or {}).get(ch, 2))
    return planes
