#!/usr/bin/env python3
"""Build the replay test jobs that need our own raster writer (replays/LOG.md).

  D  R1's planes re-encoded by pro10re.writer (Canon framing, XML kept),
     moved up 608 rows (38 blocks) so the square's top sits ~2.0 in from the
     leading edge instead of 2.5 in.
  E  Ink map: one row per ESC (L channel, five patches per row
     (level 1/2/3 at 50% checkerboard, level 1/2 solid), labels in k.
  G  F (Gutenprint's own primaries job) with Canon's BJL block spliced in
     before ESC [K 00 0f; nothing else changed.
  H  Canon's primaries header (pre-raster setup, all 11 channels) carrying
     F's raster, plus a k bar 4.5-4.6 in from the leading edge as an ID mark.
  I  Gutenprint's own header (G: BJL, its command order, its ESC (p) with
     only ESC (t and ESC (L swapped for Canon's 11-channel ones; F's raster
     in ESC (F framing; two k bars.
  J  H with Gutenprint's ESC (p bytes; three k bars.
  N  Seam test, gray ramp: Canon's own capture, but the right half of every
     patch re-rendered by pro10re.color (Canon's ink table + our blue-noise
     dither). A visible step at the seam = a difference from Canon.
  O  The same seam test on the six colour ramps.
  P  ColorChecker chart (testimages make_colorchecker) rendered by
     pro10re.color, for a photo next to the real card.
  S  P on a black surround like the card's frame (black gaps, 0.25 in black
     border, label at the top): same context for print and card in a photo.
  T  P with the "budget" profile: the image lifted 3/4 stop (color.exposure)
     before Canon's table, so less ink.
  U  Exposure ladder: 13 patches in four columns lifted 0, 1/2, 3/4, 1 stop.
  T2 P with Hawk's Tune, the fitted curve (color.lift, a from tools/tone_fit.py).
  V  Tone ladder: T's +3/4, then the fitted curve at 80%, 100%, 120% strength.

Usage: uv run tools/make_replays.py [D] [E] [G] [H] [I] [J] [N] [O] [P] [S] [T] [U] [T2] [V]   (default: D E) -> replays/*.prn
Deterministic: the same inputs give the same bytes (sha256 in replays/LOG.md).
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pro10re import color, stream, writer  # noqa: E402
import make_testimages  # noqa: E402
from canon_lut import runs  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
R1 = ROOT / "captures/2026-12-20/single_black__proplat__std__a.prn"
PRIMARIES = ROOT / "captures/2026-12-20/primaries__proplat__std__a.prn"
F_JOB = ROOT / "replays/F_gutenprint_primaries.prn"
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


def test_g() -> bytes:
    """F with Canon's ESC [K 00 1f + BJL text inserted before F's ESC [K 00 0f."""
    canon, f = PRIMARIES.read_bytes(), F_JOB.read_bytes()
    a = canon.index(b"\x1b[K\x02\x00\x00\x1f")
    bjl = canon[a:canon.index(b"\x1b[K\x02\x00\x00\x0f", a)]
    assert b"BJLSTART" in bjl and b"BJLEND" in bjl, bjl
    i = f.index(b"\x1b[K\x02\x00\x00\x0f")
    assert f.count(b"BJLSTART") == 0
    return f[:i] + bjl + f[i:]


def h_planes(bars: int = 1) -> dict[str, np.ndarray]:
    """F's planes plus `bars` k bars (0.1 in tall, 0.2 in apart) from 4.5 in down."""
    planes = writer.planes_of(stream.parse(F_JOB.read_bytes()))
    h = max(a.shape[0] for a in planes.values())
    y_end = dev(0, 4.5 + 0.2 * bars)[1]
    if h < y_end:
        planes = {ch: np.pad(a, ((0, y_end - h), (0, 0))) for ch, a in planes.items()}
    k = planes["k"].copy()
    x0, x1 = dev(0.75, 0)[0], dev(3.25, 0)[0]
    for b in range(bars):
        k[dev(0, 4.5 + 0.2 * b)[1]:dev(0, 4.6 + 0.2 * b)[1], x0:x1] = 1
    planes["k"] = k
    return planes


def _cmd(job: bytes, head: bytes) -> bytes:
    """The one ESC ( command starting with `head` (ESC ( x), length-prefixed."""
    i = job.index(head)
    assert job.count(head) == 1 or head == b"\x1b(L", head
    n = int.from_bytes(job[i + 3:i + 5], "little")
    return job[i:i + 5 + n]


def test_i(planes: dict[str, np.ndarray]) -> bytes:
    canon, g = PRIMARIES.read_bytes(), test_g()
    body = writer.build_job(canon, planes, framing="gutenprint")
    e = body.index(b"\x1b(e\x02\x00", body.index(b"\x1b(r"))
    assert body.index(_cmd(canon, b"\x1b(L")) > e
    head = g[:g.index(b"\x1b(L")]
    head = head.replace(_cmd(g, b"\x1b(t"), _cmd(canon, b"\x1b(t"))
    assert b"\x1b(e" not in head[head.index(b"\x1b(r"):]
    return head + body[e:]


def test_j(planes: dict[str, np.ndarray]) -> bytes:
    canon = PRIMARIES.read_bytes()
    body = writer.build_job(canon, planes)
    return body.replace(_cmd(canon, b"\x1b(p"), _cmd(F_JOB.read_bytes(), b"\x1b(p"), 1)


CAPTURES = ROOT / "captures/2026-12-20"
# Canon 4x6 placement: image pixel (x, y) at 300 ppi lands on dot (4x - 160, 4y - 140).
SCALE, OFFSET = DPI // make_testimages.PPI, (140, 160)


def _fit(planes: dict[str, np.ndarray], shape: tuple[int, int]) -> dict[str, np.ndarray]:
    out = {}
    for ch, a in planes.items():
        a = a[:shape[0], :shape[1]]
        out[ch] = np.pad(a, ((0, shape[0] - a.shape[0]), (0, shape[1] - a.shape[1])))
    return out


def _label(planes: dict[str, np.ndarray], shape, text: str, y_in: float = 5.35) -> None:
    k = planes.get("k", np.zeros(shape, np.uint8)).copy()
    k[text_mask(shape, [(0.4, y_in, text, 60)])] = 1
    planes["k"] = k


def seam_planes(name: str, label: str) -> tuple[bytes, dict[str, np.ndarray]]:
    """Canon's capture of make_<name>, right half of every patch ours."""
    template = (CAPTURES / f"{name}__proplat__std__a.prn").read_bytes()
    img = np.asarray(getattr(make_testimages, "make_" + name)())
    canon = writer.planes_of(stream.parse(template))
    shape = (dev(0, 5.6)[1], WIDTH_PX)
    canon = _fit(canon, shape)
    ours = color.render(img, SCALE, OFFSET, shape)
    nonwhite = (img != 255).any(2)
    half = np.zeros(nonwhite.shape, bool)
    from canon_lut import runs
    for a, b in runs(nonwhite.any(1), 5):
        for c, d in runs(nonwhite.any(0), 5):
            half[a:b, (c + d) // 2:d] = True
    m = np.repeat(np.repeat(half, SCALE, 0), SCALE, 1)[OFFSET[0]:, OFFSET[1]:]
    m = np.pad(m, ((0, max(0, shape[0] - m.shape[0])), (0, max(0, shape[1] - m.shape[1]))))
    m = m[:shape[0], :shape[1]]
    planes = {}
    for ch in set(canon) | set(ours):
        a = canon.get(ch, np.zeros(shape, np.uint8))
        b = ours.get(ch, np.zeros(shape, np.uint8))
        planes[ch] = np.where(m, b, a).astype(np.uint8)
    _label(planes, shape, label)
    return template, planes


def colour_planes(img: np.ndarray, label: str, label_y: float = 5.35,
                  ev: float = 0.0, lift_a: float = 0.0, lift_b: float = 0.0) -> dict[str, np.ndarray]:
    shape = (dev(0, 5.6)[1], WIDTH_PX)
    planes = color.render(img, SCALE, OFFSET, shape, ev=ev, lift_a=lift_a, lift_b=lift_b)
    _label(planes, shape, label, label_y)
    return planes


LADDER_EV = [(0.0, "Canon"), (0.5, "+1/2"), (0.75, "+3/4"), (1.0, "+1")]


def ladder_planes(columns=None, title: str = "U  exposure ladder: Canon table, lifted (stops) per column"
                  ) -> dict[str, np.ndarray]:
    """make_exposure_ladder with column i passed through columns[i] = (head, rgb -> rgb),
    headed in k. Default: U, the LADDER_EV exposure lifts."""
    if columns is None:
        columns = [(text, lambda v, ev=ev: color.exposure(v, ev)) for ev, text in LADDER_EV]
    img = np.asarray(make_testimages.make_exposure_ladder()).astype(np.float32)
    cols = runs((img != 255).any(2).any(0), 5)
    assert len(cols) == len(columns), cols
    for (a, b), (_, fn) in zip(cols, columns):
        img[:, a:b] = fn(img[:, a:b])
    planes = colour_planes(img, title, 5.42)
    ppi = make_testimages.PPI
    heads = [((a + b) / 2 / ppi - 0.03 * len(text), 0.3, text, 120) for (a, b), (text, _) in zip(cols, columns)]
    k = planes["k"].copy()
    k[text_mask(k.shape, heads)] = 1
    planes["k"] = k
    return planes


# T2 and V (R28, R29) were printed with the first, straight-line Hawk's Tune: a = 0.0160
# (color.HAWKS_TUNE has the refit curve). Pinned so both regenerate as printed.
T2V_LIFT_A = 0.0160

# V: Hawk's Tune's fitted curve and neighbours 20% weaker/stronger, beside T's +3/4.
V_COLUMNS = [("+3/4", lambda v: color.exposure(v, 0.75)),
             ("fit -20%", lambda v: color.lift(v, 0.8 * T2V_LIFT_A)),
             ("fit", lambda v: color.lift(v, T2V_LIFT_A)),
             ("fit +20%", lambda v: color.lift(v, 1.2 * T2V_LIFT_A))]


# W: Hawk's Tune (refit curve) plus its colour correction at two strengths, one
# sheet: top chart half strength, bottom chart full (tools/colour_fit.py's table).
W_STRENGTHS = [(0.5, "half colour correction"), (1.0, "full colour correction")]


def pair_planes(halves, title: str) -> dict[str, np.ndarray]:
    """make_colorchecker_pair with the top/bottom half of the page passed through
    halves[i] = (head, rgb -> rgb), each headed in k above its chart."""
    img = np.asarray(make_testimages.make_colorchecker_pair()).astype(np.float32)
    mid = int((make_testimages.PAIR_Y0[1] - 0.2) * make_testimages.PPI)   # in the white between the charts
    for (a, b), (_, fn) in zip([(0, mid), (mid, img.shape[0])], halves):
        img[a:b] = fn(img[a:b])
    planes = colour_planes(img, title, 5.3)
    heads = [(0.5, y - 0.2, text, 110) for y, (text, _) in zip(make_testimages.PAIR_Y0, halves)]
    k = planes["k"].copy()
    k[text_mask(k.shape, heads)] = 1
    planes["k"] = k
    return planes


def w_halves():
    table = color.load_colour(color.ROOT / "data/hawks_tune_colour_r30.json")   # as printed (R30)
    tune = {"a": 0.01945, "b": 0.0000756}                  # the tone curve W was printed with
    def fn(strength):
        def f(v):
            flat = v.reshape(-1, 3)
            u, inv = np.unique(flat, axis=0, return_inverse=True)
            out = color.colour_correct(color.lift(u, **tune), table, strength)
            return out[inv.ravel()].reshape(v.shape)
        return f
    return [(text, fn(s)) for s, text in W_STRENGTHS]


# W2 (R31): Hawk's Tune as it would ship (refit curve + colour table, full strength)
# against the same with deeper blues (the user: "the blues could maybe be a tad more
# saturated"; W's photo: blue and purplish blue -8 and -6 chroma, hue 6-8 degrees
# short of purple). Pinned: the curve and table W2 was printed with.
W2_TUNE = {"a": 0.02051, "b": 0.0001031}
W2_TABLE = color.ROOT / "data/hawks_tune_colour_r31.json"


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


def w2_halves():
    table = color.load_colour(W2_TABLE)
    def fn(tab):
        def f(v):
            flat = v.reshape(-1, 3)
            u, inv = np.unique(flat, axis=0, return_inverse=True)
            out = color.colour_correct(color.lift(u, **W2_TUNE), tab, 1.0)
            return out[inv.ravel()].reshape(v.shape)
        return f
    return [("Hawk's Tune", fn(table)), ("Hawk's Tune, deeper blues", fn(blue_boost(table)))]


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
        elif t == "G":
            path, data = OUT / "G_gutenprint_plus_bjl.prn", test_g()
            check("G", data, writer.planes_of(stream.parse(F_JOB.read_bytes())))
        elif t == "H":
            planes = h_planes()
            path, data = OUT / "H_canonhdr_gpraster_kbar.prn", writer.build_job(PRIMARIES.read_bytes(), planes)
            check("H", data, planes)
        elif t == "I":
            planes = h_planes(2)
            path, data = OUT / "I_gphdr_canon_t_L_2bars.prn", test_i(planes)
            check("I", data, planes)
        elif t == "J":
            planes = h_planes(3)
            path, data = OUT / "J_canonhdr_gp_p_3bars.prn", test_j(planes)
            check("J", data, planes)
        elif t in ("N", "O"):
            name = "gray_ramp" if t == "N" else "color_ramps"
            tmpl, planes = seam_planes(name, f"{t}  left half Canon, right half ours (Canon table + blue noise)")
            path, data = OUT / f"{t}_seam_{name}.prn", writer.build_job(tmpl, planes)
            check(t, data, planes)
        elif t == "P":
            planes = colour_planes(np.asarray(make_testimages.make_colorchecker()),
                                   "P  ColorChecker, Canon table + blue noise")
            path, data = OUT / "P_colorchecker_canon_table.prn", writer.build_job(PRIMARIES.read_bytes(), planes)
            check("P", data, planes)
        elif t == "S":
            planes = colour_planes(np.asarray(make_testimages.make_colorchecker(frame=75)),
                                   "S  ColorChecker on black, Canon table", label_y=0.2)
            path, data = OUT / "S_colorchecker_black_surround.prn", writer.build_job(PRIMARIES.read_bytes(), planes)
            check("S", data, planes)
        elif t == "T":
            planes = colour_planes(np.asarray(make_testimages.make_colorchecker()),
                                   "T  ColorChecker, budget profile: Canon table, +3/4 stop",
                                   ev=0.75)
            path, data = OUT / "T_colorchecker_budget.prn", writer.build_job(PRIMARIES.read_bytes(), planes)
            check("T", data, planes)
        elif t == "T2":
            planes = colour_planes(np.asarray(make_testimages.make_colorchecker()),
                                   f"T2  ColorChecker, Hawk's Tune: fitted curve a={T2V_LIFT_A}",
                                   lift_a=T2V_LIFT_A)
            path, data = OUT / "T2_colorchecker_hawks_tune.prn", writer.build_job(PRIMARIES.read_bytes(), planes)
            check("T2", data, planes)
        elif t == "V":
            planes = ladder_planes(V_COLUMNS, "V  tone ladder: +3/4 exposure, then the fitted curve -20%, as fitted, +20%")
            path, data = OUT / "V_tone_ladder_fit.prn", writer.build_job(PRIMARIES.read_bytes(), planes)
            check("V", data, planes)
        elif t == "W":
            planes = pair_planes(w_halves(), "W  ColorChecker, Hawk's Tune refit curve + colour correction: "
                                             "top half strength, bottom full")
            path, data = OUT / "W_colorchecker_colour.prn", writer.build_job(PRIMARIES.read_bytes(), planes)
            check("W", data, planes)
        elif t == "W2":
            planes = pair_planes(w2_halves(), "W2  ColorChecker: Hawk's Tune (curve + colour, full); "
                                              "below, the same with deeper blues")
            path, data = OUT / "W2_colorchecker_blues.prn", writer.build_job(PRIMARIES.read_bytes(), planes)
            check("W2", data, planes)
        elif t == "U":
            planes = ladder_planes()
            path, data = OUT / "U_exposure_ladder.prn", writer.build_job(PRIMARIES.read_bytes(), planes)
            check("U", data, planes)
        else:
            raise SystemExit(f"unknown test {t!r}")
        path.write_bytes(data)
        print(f"{path.relative_to(ROOT)}  {len(data)} bytes  sha256 {hashlib.sha256(data).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
