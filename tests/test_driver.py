"""The C filter (driver/) against the Python pipeline (tools/pro10re): byte for byte.

Builds driver/rastertopro10 with make if needed; skipped without a C compiler
or CUPS headers. Letter cases are slow (minutes, ~2 GB): PRO10_SLOW=1 runs them.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from pro10re import color, cupsraster, stream, writer  # noqa: E402

DRIVER = ROOT / "driver"
FILTER = DRIVER / "rastertopro10"
CAP = ROOT / "captures/2026-12-20"
SIZES = {   # template, its BJL time, page (pt), offset (dots), plane shape, table
    "4x6": (CAP / "primaries__proplat__std__a.prn", "20261220144710", (288, 432),
            (140, 160), (6824, 4480), ROOT / "data/canon_proplat_std_4x6.npz"),
    "Letter": (ROOT / "captures/2026-12-21/sizes__proplat__std__letter.prn", "20261221091403",
               (612, 792), (140, 302), (12824, 9600), ROOT / "data/canon_proplat_std_4x6.npz"),
}
JOB_END = b"\x1b@<?xml"


@pytest.fixture(scope="module")
def filt():
    if not shutil.which("cc") or not (Path("/usr/include/cups/raster.h").exists()):
        pytest.skip("no C compiler or CUPS headers")
    subprocess.run(["make", "-s", "-C", str(DRIVER)], check=True)
    return FILTER


MEDIA = {"Canon": "PhotoProPlat", "HawksTune": "HawksTune", "Glossy2": "PhotoPlusGloss2"}


def run(filt, pages, profile, settime):
    env = dict(os.environ, PRO10_SETTIME=settime)
    env.pop("PPD", None)
    p = subprocess.run([str(filt), "1", "test", "test", "1", f"MediaType={MEDIA[profile]}"],
                       input=cupsraster.raster(pages), capture_output=True, env=env, check=True)
    return p.stdout


def make_image(w=1200, h=1800, seed=0):
    """White page; a noisy rainbow block; exact black, primaries, a gray ramp."""
    rng = np.random.default_rng(seed)
    img = np.full((h, w, 3), 255, np.uint8)
    y, x = np.mgrid[0:700, 0:800]
    block = np.stack([x * 255 // 800, y * 255 // 700, 255 - (x + y) * 255 // 1500], -1)
    img[100:800, 200:1000] = np.clip(block + rng.integers(-20, 21, block.shape), 0, 255)
    img[900:1000, 200:300] = 0
    for i, c in enumerate([(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0), (0, 255, 255),
                           (255, 0, 255), (1, 1, 1)]):
        img[900:1000, 320 + 90 * i:400 + 90 * i] = c
    img[1100:1200, 200:1000] = np.linspace(0, 255, 800).astype(np.uint8)[None, :, None]
    return img


def reference(img, size, profile):
    tpl, _, _, offset, shape, lut_path = SIZES[size]
    levels, chans, amount, black = color.load_lut(lut_path)
    lut = (levels, chans, amount, amount[0, 0, 0] if black is None else black)
    grid = color.load_grid() if profile == "HawksTune" else None
    planes = color.render(img, 4, offset, shape, lut=lut, grid=grid)
    return writer.build_job(tpl.read_bytes(), planes)


def letter_image():
    img = np.full((3300, 2550, 3), 255, np.uint8)
    img[200:2000, 100:1300] = make_image()
    return img


@pytest.mark.parametrize("profile", ["Canon", "HawksTune"])
def test_4x6_matches_reference(filt, profile):
    img = make_image()
    _, settime, pt, *_ = SIZES["4x6"]
    assert run(filt, [(img, pt)], profile, settime) == reference(img, "4x6", profile)


@pytest.mark.skipif(not os.environ.get("PRO10_SLOW"), reason="slow: set PRO10_SLOW=1")
@pytest.mark.parametrize("profile", ["Canon", "HawksTune"])
def test_letter_matches_reference(filt, profile):
    img = letter_image()
    _, settime, pt, *_ = SIZES["Letter"]
    assert run(filt, [(img, pt)], profile, settime) == reference(img, "Letter", profile)


GLOSSY2_TPL = CAP / "primaries__glossy2__std__a.prn"           # 4x6, bordered, 600 dpi


def glossy2_reference(img):
    """Glossy II: 600 dpi, 2 dots per pixel; the table in 600 dpi levels (drop units x 4);
    4-bit dots up to 8, the packed Chroma Optimizer up to 4."""
    levels, chans, amount, black = color.load_lut(ROOT / "data/canon_glossy2_std_4x6.npz")
    lut = (levels, chans, amount * 4, black * 4)
    tops = {ch: 4 if ch == "P" else 8 for ch in chans}
    planes = color.render(img, 2, (70, 80), (3412, 2240), max_levels=tops, lut=lut)
    return writer.build_job(GLOSSY2_TPL.read_bytes(), planes)


def test_glossy2_4x6_matches_reference(filt):
    img = make_image(seed=5)
    settime = GLOSSY2_TPL.read_bytes().split(b"SetTime=")[1][:14].decode()
    got = run(filt, [(img, (288, 432))], "Glossy2", settime)
    assert got == glossy2_reference(img)
    job = stream.parse(got)
    assert job.resolution == (600, 600) and str(job.formats_for()["P"]) == "4/6"


CAP2 = ROOT / "captures/2026-12-21"
# Part G papers: Canon's colour cube job as the template (its setup is the filter's),
# the paper's table, the option, and the page: size (pt), whole-page offset (dots at
# 1200 dpi), plane shape at 1200 dpi.
PAGE_4X6 = ((288, 432), (140, 160), (6824, 4480))
PAGE_ART30 = ((612, 792), (1416, 302), (10366, 9600))     # Letter, Art Paper Margin 30
PART_G = {
    "plain": ("Plain", "", "plain_std", "4x6", PAGE_4X6),
    "luster": ("PhotoProLuster", "", "proluster_std", "4x6", PAGE_4X6),
    "matte": ("PhotopaperMatte", "", "matte_std", "4x6", PAGE_4X6),
    "glossy2_high": ("PhotoPlusGloss2", "cupsPrintQuality=High", "glossy2_high", "4x6", PAGE_4X6),
    "otherglossy": ("OtherGlossy", "", "otherglossy_high", "4x6", PAGE_4X6),
    "museumetching": ("FineArtMuseumEtching", "", "museumetching_std", "letter-art30", PAGE_ART30),
    "canvas": ("Canvas", "", "canvas_high", "letter-art30", PAGE_ART30),
}


def paper_reference(img, paper, tpl):
    """A part G paper: the table in dot levels at its resolution (drop units x 4 at
    600 dpi), its highest levels, Canon's setup from the template."""
    _, _, table, _, (_, offset, shape) = PART_G[paper]
    path = ROOT / f"data/canon_{table}_cube9.npz"
    d = np.load(path)
    levels, chans, amount, black = color.load_lut(path)
    dpi = int(d["dpi"])
    units, step = (1200 / dpi) ** 2, 1200 // dpi
    lut = (levels, chans, amount * units, black * units)
    tops = dict(zip(chans, d["top"].tolist()))
    planes = color.render(img, 4 // step, (offset[0] // step, offset[1] // step),
                          (shape[0] // step, shape[1] // step), max_levels=tops, lut=lut)
    return writer.build_job(tpl.read_bytes(), planes)


def run_paper(filt, img, paper):
    media, option, table, stem, (pt, _, _) = PART_G[paper]
    tpl = CAP2 / f"rgb_cube9__{table.rsplit('_', 1)[0]}__{table.rsplit('_', 1)[1]}__{stem}.prn"
    settime = tpl.read_bytes().split(b"SetTime=")[1][:14].decode()
    env = dict(os.environ, PRO10_SETTIME=settime)
    env.pop("PPD", None)
    name = "Letter.Art30" if stem == "letter-art30" else ""
    p = subprocess.run([str(filt), "1", "test", "test", "1", f"MediaType={media} {option}"],
                       input=cupsraster.raster([(img, pt, None, name)] if name else [(img, pt)]),
                       capture_output=True, env=env, check=True)
    return p.stdout, tpl


@pytest.mark.parametrize("paper", ["plain", "luster", "matte", "glossy2_high", "otherglossy"])
def test_part_g_4x6_matches_reference(filt, paper):
    img = make_image(seed=7)
    got, tpl = run_paper(filt, img, paper)
    assert got == paper_reference(img, paper, tpl)


@pytest.mark.skipif(not os.environ.get("PRO10_SLOW"), reason="slow: set PRO10_SLOW=1")
@pytest.mark.parametrize("paper", ["museumetching", "canvas"])
def test_part_g_art30_matches_reference(filt, paper):
    img = letter_image()
    got, tpl = run_paper(filt, img, paper)
    assert got == paper_reference(img, paper, tpl)


def test_printable_area_raster(filt):
    """Ghostscript renders only the printable area and says where in cupsImagingBBox."""
    img = make_image()
    _, settime, pt, *_ = SIZES["4x6"]
    bbox = (9.609448, 14.173228, 278.390564, 423.609436)       # as gstoraster wrote it
    area = img[35:35 + 1706, 40:40 + 1120]                    # 140, 160 dots = 35, 40 px
    assert run(filt, [(area, pt, bbox)], "HawksTune", settime) == reference(img, "4x6", "HawksTune")


def borderless_map(n_dots: int, origin: int, centre: int, n_px: int) -> np.ndarray:
    """Raster pixel for each printed dot: enlarged 1035/1000 about the paper's centre
    (Canon's 3.5%), 4 dots per pixel, clamped so edge pixels fill past the paper."""
    p = np.arange(n_dots) + origin
    p = centre + ((p - centre) * 1000) // 1035
    return np.clip(p // 4, 0, n_px - 1)


def test_borderless_4x6(filt):
    """Header as Canon's borderless capture (ink 66 left, 67 right, 47 top, 119 bottom
    past the paper, 1/600 in); the page enlarged 3.5% about its centre; edge pixels
    fill whatever ink area is left."""
    img = make_image(seed=3)
    img[:, :5] = (200, 30, 40)                                # coloured edges to extend
    img[-3:] = (20, 90, 200)
    tpl = CAP / "primaries__proplat__std__bl.prn"
    settime = tpl.read_bytes().split(b"SetTime=")[1][:14].decode()
    got = run(filt, [(img, (288, 432), (0, 0, 288, 432), "4x6.Fullbleed")], "HawksTune", settime)
    ym = borderless_map(3766 * 2, -94, 3600, img.shape[0])
    xm = borderless_map(2533 * 2, -132, 2400, img.shape[1])
    amounts = color.separate(img, color.load_lut(SIZES["4x6"][5]), grid=color.load_grid())
    planes = {ch: color.dither(a[ym][:, xm], ch) for ch, a in amounts.items() if a.any()}
    assert got == writer.build_job(tpl.read_bytes(), planes)


def test_borderless_crops_white_hairlines(filt):
    """A program that leaves the page's outermost pixels white (rounding) must not
    print a white edge: after the 3.5% enlargement those pixels land 1.8 mm or more
    past the paper, beyond the feed error measured on R33 (0.7 mm). Within 1.5 mm of
    every paper edge the dots are the same as for a page without the hairlines."""
    green = np.full((1800, 1200, 3), (40, 120, 60), np.uint8)
    hair = green.copy()
    hair[:2], hair[-2:], hair[:, :2], hair[:, -2:] = 255, 255, 255, 255
    _, settime, *_ = SIZES["4x6"]
    pages = [run(filt, [(im, (288, 432), (0, 0, 288, 432), "4x6.Fullbleed")], "Canon", settime)
             for im in (green, hair)]
    planes = [writer.planes_of(stream.parse(job)) for job in pages]
    mm = 1200 / 25.4
    y = np.arange(3766 * 2) - 94                               # dot position on the paper
    x = np.arange(2533 * 2) - 132
    band_y = (y > -1.5 * mm) & (y < 7200 + 1.5 * mm)
    band_x = (x > -1.5 * mm) & (x < 4800 + 1.5 * mm)
    ys, xs = np.flatnonzero(band_y), np.flatnonzero(band_x)

    def band(a):                                               # planes are trimmed/padded
        full = np.zeros((3766 * 2, 2533 * 2), a.dtype)
        h, w = min(a.shape[0], full.shape[0]), min(a.shape[1], full.shape[1])
        full[:h, :w] = a[:h, :w]
        return full[ys][:, xs]

    for ch, a in planes[0].items():
        assert band(a).any(), ch
        assert np.array_equal(band(a), band(planes[1][ch])), ch


def test_borderless_without_canon_borderless_prints_bordered(filt):
    """Legal has no borderless mode in Canon's driver: the page prints with borders."""
    img = np.full((8, 8, 3), 255, np.uint8)
    p = subprocess.run([str(filt), "1", "u", "t", "1", ""],
                       input=cupsraster.raster([(img, (612, 1008), (0, 0, 612, 1008), "Legal.Borderless")]),
                       capture_output=True, check=True)
    assert b"printing with borders" in p.stderr
    assert b"\x1b(p\x2e\x00\x03\x36" in p.stdout                 # Legal's bordered ESC (p


def test_two_pages(filt):
    """Page 2 repeats the page setup (no second reset), as Gutenprint does."""
    a, b = make_image(seed=1), make_image(seed=2)[::-1].copy()
    _, settime, pt, *_ = SIZES["4x6"]
    got = run(filt, [(a, pt), (b, pt)], "Canon", settime)
    ra, rb = reference(a, "4x6", "Canon"), reference(b, "4x6", "Canon")
    setup = b"\x1b(b\x01\x00\x01"
    want = ra[:ra.index(JOB_END)] + rb[rb.index(setup):]
    assert got == want
    assert len(stream.parse(got).pages) == 2


def test_blank_page_is_canons(filt):
    """A white page is the setup and the page end, exactly as Canon's driver sends it."""
    canon = (CAP / "blank__proplat__std__a.prn").read_bytes()
    settime = canon.split(b"SetTime=")[1][:14].decode()
    white = np.full((1800, 1200, 3), 255, np.uint8)
    assert run(filt, [(white, (288, 432))], "Canon", settime) == canon


@pytest.mark.parametrize("options, default, want", [
    ("MediaType=HawksTune", None, "Hawk's Tune"),
    ("MediaType=PhotoProPlat", "HawksTune", "Canon"),        # the job's choice wins
    ("MediaType=hawks-tune", None, "Hawk's Tune"),            # PWG spelling
    ("", "HawksTune", "Hawk's Tune"),                         # the queue's default
    ("", None, "Canon"),                                      # the PPD as shipped
    ("Profile=HawksTune", "PhotoProPlat", "Hawk's Tune"),     # older option still works
    ("Profile=Canon MediaType=HawksTune", None, "Canon"),
    ("", "old:HawksTune", "Hawk's Tune"),                     # queue set up by driver 0.1
    ("MediaType=PhotoPlusGloss2", "HawksTune", "Canon"),
    ("MediaType=photo-plus-gloss2", None, "Canon"),
    ("", "PhotoPlusGloss2", "Canon"),
])
def test_colours_follow_media_type(filt, tmp_path, options, default, want):
    """Hawk's Tune is chosen as a paper (Media Type), from the job or the queue's PPD."""
    ppd = (DRIVER / "ppd/canon-pro10.ppd").read_text(encoding="latin-1")
    if default and default.startswith("old:"):              # 0.1's PPD had a Profile option
        ppd = ppd.replace("*OpenUI *MediaType", f"*DefaultProfile: {default[4:]}\n*OpenUI *MediaType")
    elif default:
        ppd = ppd.replace("*DefaultMediaType: PhotoProPlat", f"*DefaultMediaType: {default}")
    (tmp_path / "q.ppd").write_text(ppd, encoding="latin-1")
    env = dict(os.environ, PPD=str(tmp_path / "q.ppd"))
    white = np.full((1800, 1200, 3), 255, np.uint8)
    p = subprocess.run([str(filt), "1", "u", "t", "1", options], input=cupsraster.raster([(white, (288, 432))]),
                       capture_output=True, env=env, check=True)
    assert f"colour profile {want}\n".encode() in p.stderr
    assert b"WARNING" not in p.stderr
    gloss2 = "gloss2" in (options if "MediaType" in options else default or "").lower()
    assert (b"Photo Paper Plus Glossy II," in p.stderr) == gloss2


def test_unknown_media_type_warns(filt):
    white = np.full((1800, 1200, 3), 255, np.uint8)
    env = {k: v for k, v in os.environ.items() if k != "PPD"}
    p = subprocess.run([str(filt), "1", "u", "t", "1", "MediaType=Matte"], input=cupsraster.raster([(white, (288, 432))]),
                       capture_output=True, env=env, check=True)
    assert b'unknown MediaType "Matte"' in p.stderr and b"colour profile Canon" in p.stderr


def test_unsupported_size_fails(filt):
    """Below Canon's smallest custom size (89 x 127 mm)."""
    img = np.full((833, 833, 3), 255, np.uint8)
    p = subprocess.run([str(filt), "1", "u", "t", "1", ""], input=cupsraster.raster([(img, (200, 200))]),
                       capture_output=True)
    assert p.returncode != 0 and b"not supported" in p.stderr and b"custom sizes" in p.stderr
