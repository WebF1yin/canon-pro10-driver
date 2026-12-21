"""Driver 0.5's modes: Fast and Grayscale on plain paper against Canon's part C jobs, and
the extrapolated ones (docs/pro10-capabilities.md) against the captured setups they are
built from: Crystal Grade, Premium Matte and Premium Fine Art in another paper's setup,
High and borderless where Canon's are not captured, custom sizes, and the maintenance
filter (commandtopro10).
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_sizes  # noqa: E402
from pro10re import cupsraster, stream, writer  # noqa: E402
from test_driver import filt  # noqa: E402,F401  (fixture: builds the filters)
from test_sizes import CAP, SIZE, canon_setup, filter_setup  # noqa: E402

DRIVER = ROOT / "driver"
PPD = DRIVER / "ppd/canon-pro10.ppd"


def with_quality(setup: bytes, q: int) -> bytes:
    """A setup with ESC (c's quality byte changed."""
    i = setup.index(b"\x1b(c\x03\x00") + 7
    return setup[:i] + bytes([q]) + setup[i + 1:]


def esc(setup: bytes, cmd: bytes) -> bytes:
    """The parameters of one ESC ( command in a setup."""
    i = setup.index(b"\x1b(" + cmd)
    n = setup[i + 3] | setup[i + 4] << 8
    return setup[i + 5:i + 5 + n]


# --- Fast and Grayscale: Canon's part C jobs (Letter, plain paper) ------------------

@pytest.mark.parametrize("option", ["cupsPrintQuality=Draft", "print-quality=3"])
def test_fast_setup_is_canons(filt, option):  # noqa: F811
    size = SIZE["letter"]
    got = filter_setup(filt, size[0], size, False, "Plain", option)
    assert got == canon_setup("letter", path=CAP / "fine_ramps__plain__fast__letter.prn")


@pytest.mark.parametrize("option", ["ColorModel=Gray", "print-color-mode=monochrome"])
def test_grayscale_setup_is_canons(filt, option):  # noqa: F811
    size = SIZE["letter"]
    got = filter_setup(filt, size[0], size, False, "Plain", option)
    assert got == canon_setup("letter", path=CAP / "fine_ramps__plain__std-gray__letter.prn")


def test_fast_only_on_plain(filt):  # noqa: F811
    size = SIZE["letter"]
    err = []
    got = filter_setup(filt, size[0], size, False, "PhotoProLuster", "cupsPrintQuality=Draft", err)
    assert got == canon_setup("letter", "proluster")
    assert b"Fast quality is for plain paper only" in err[0]


def planes(filt, img, media: str, options: str = "", page=(288, 432)):  # noqa: F811
    """Print img in the printable area of a 4x6 page; the job's planes (dots)."""
    W, H = page
    env = {k: v for k, v in os.environ.items() if k != "PPD"}
    p = subprocess.run([str(filt), "1", "u", "t", "1", f"MediaType={media} {options}"], env=env, check=True,
                       capture_output=True,
                       input=cupsraster.raster([(img, page, (9.6, 14.2, W - 9.6, H - 8.4), "4x6")]))
    return writer.planes_of(stream.parse(p.stdout))


def half_means(P: dict, dots: int):
    """Mean level per channel of the left and right halves of a 2:1 image block."""
    out = []
    for x0 in (0, dots):
        out.append({c: float(p[dots // 4:dots * 3 // 4, x0 + dots // 4:x0 + dots * 3 // 4].mean())
                    for c, p in P.items()})
    return out


@pytest.mark.parametrize("media, dpi", [("Plain", 600), ("PhotoProPlat", 1200)])
def test_grayscale_is_luma(filt, media, dpi):  # noqa: F811
    """Cyan prints as the grey of its BT.601 luma (178.8), as in Canon's driver."""
    img = np.zeros((150, 300, 3), np.uint8)
    img[:, :150] = (0, 255, 255)
    img[:, 150:] = 179
    left, right = half_means(planes(filt, img, media, "ColorModel=Gray"), 150 * dpi // 300)
    assert set(left) == set(right)
    for c in left:
        assert abs(left[c] - right[c]) <= 0.03 + 0.05 * right[c], (c, left[c], right[c])
    assert sum(left.values()) > 0.2


def test_plain_grayscale_is_canons_ramp(filt):  # noqa: F811
    """Plain paper's Grayscale follows Canon's own grey ramp, not the colour table."""
    d = np.load(ROOT / "data/canon_plain_gray_ramp.npz")
    want = dict(zip((str(c) for c in d["channels"]), d["amount"][32]))   # grey 127.5
    img = np.full((150, 300, 3), 127, np.uint8)
    img[:, 150:] = 128
    left, right = half_means(planes(filt, img, "Plain", "ColorModel=Gray"), 300)
    for c, v in want.items():
        got = (left.get(c, 0) + right.get(c, 0)) / 2
        assert abs(got - v) <= 0.04 + 0.05 * v, (c, got, v)


def test_fast_is_one_bit_cmyk(filt):  # noqa: F811
    """Solid cyan at Fast: cyan dots only, at the table's coverage."""
    tab = np.load(ROOT / "data/plain_fast_cube9.npz")["amount"][0, 8, 8]
    img = np.zeros((150, 300, 3), np.uint8)
    img[:] = (0, 255, 255)
    P = planes(filt, img, "Plain", "cupsPrintQuality=Draft")
    assert set(P) <= set("CMYK")
    left, _ = half_means(P, 300)
    assert max(int(p.max()) for p in P.values()) == 1
    assert abs(left["C"] - tab[0]) < 0.03
    assert all(left.get(c, 0) < 0.03 for c in "MYK")


# --- papers printed in another paper's captured setup --------------------------------

def test_crystal_grade_is_pro_platinum_n_at_high(filt):  # noqa: F811
    """Canon sends Crystal Grade Pro Platinum N's raster at High, plus a data block of its
    own; this driver sends Pro Platinum N's setup at High and no block."""
    size = SIZE["letter"]
    got = filter_setup(filt, size[0], size, False, "PhotoProCrystalGrade")
    assert got == with_quality(canon_setup("letter", "proplatn"), 0x03)
    assert b"\x1b(U" not in got


@pytest.mark.parametrize("media", ["PhotoProPremiumMatte", "FineArtPremiumSmooth", "FineArtPremiumRough"])
def test_premium_papers_are_museum_etching_at_high(filt, media):  # noqa: F811
    size = SIZE["letter-art30"]
    err = []
    got = filter_setup(filt, size[0], size, False, media, stderr=err)
    assert got == with_quality(canon_setup("letter-art30", "museumetching"), 0x03)
    assert b"\x1b(U" not in got and b"manual feed slot" in err[0]


@pytest.mark.parametrize("media, slug, stem", [
    ("PhotoProPlatN", "proplatn", "letter"),
    ("PhotoProLuster", "proluster", "letter"),
    ("PhotoProSemiGloss", "semigloss", "letter"),
    ("PhotopaperMatte", "matte", "letter"),
    ("FineArtMuseumEtching", "museumetching", "letter-art30"),
])
def test_high_extrapolated(filt, media, slug, stem):  # noqa: F811
    """High where it is not captured: Canon's Standard setup with quality byte 03."""
    size = SIZE[stem]
    got = filter_setup(filt, size[0], size, False, media, "cupsPrintQuality=High")
    assert got == with_quality(canon_setup(stem, slug), 0x03)


@pytest.mark.parametrize("media", ["PhotoProPlatN", "PhotoProCrystalGrade", "OtherGlossy"])
def test_borderless_extrapolated(filt, media):  # noqa: F811
    """Borderless with the page geometry Canon sends for borderless Pro Platinum."""
    size = SIZE["4x6"]
    got = filter_setup(filt, size[0], size, True, media)     # no WARNING
    assert esc(got, b"p") == esc(canon_setup("4x6-bl"), b"p")


# --- custom sizes ---------------------------------------------------------------------

def run_page(filt, page_pt, name: str, media: str = "PhotoProPlat"):  # noqa: F811
    white = np.full((8, 8, 3), 255, np.uint8)
    env = {k: v for k, v in os.environ.items() if k != "PPD"}
    return subprocess.run([str(filt), "1", "u", "t", "1", f"MediaType={media}"], env=env, capture_output=True,
                          input=cupsraster.raster([(white, page_pt, (0, 0) + page_pt, name)]))


def test_custom_size(filt):  # noqa: F811
    """5 x 5 in, as CUPS names it from the PPD's custom size: bordered, size code 0."""
    p = run_page(filt, (360, 360), "5x5.Borderless")
    assert p.returncode == 0 and b"WARNING" not in p.stderr, p.stderr
    assert b"paper size custom 127 x 127 mm" in p.stderr
    setup = p.stdout[p.stdout.index(b"\x1b(b\x01\x00\x01"):]
    assert esc(setup, b"P")[1] == 0x00
    pp = esc(setup, b"p")
    assert pp[0:2] != b"\x00\x00"                             # bordered: the area is given
    assert int.from_bytes(pp[38:42], "big") == 3000 and int.from_bytes(pp[42:46], "big") == 3000
    assert int.from_bytes(pp[18:22], "big") == 70             # top margin, 1/600 in


def test_custom_size_on_art_paper(filt):  # noqa: F811
    """On the papers that print only on Art Paper Margin 30 sizes: 30 mm top and bottom."""
    p = run_page(filt, (720, 1008), "Custom.720x1008", "Canvas")
    assert p.returncode == 0 and b"WARNING" not in p.stderr, p.stderr
    pp = esc(p.stdout[p.stdout.index(b"\x1b(b\x01\x00\x01"):], b"p")
    assert int.from_bytes(pp[18:22], "big") == 708


@pytest.mark.parametrize("page_pt", [(200, 400), (400, 300), (1100, 1400), (600, 2000)])
def test_custom_size_range(filt, page_pt):  # noqa: F811
    p = run_page(filt, page_pt, "Custom.%dx%d" % page_pt)
    assert p.returncode != 0 and b"not supported" in p.stderr


def test_custom_size_in_ppd():
    ppd = PPD.read_text(encoding="latin-1")
    assert "*CustomPageSize True:" in ppd
    assert "*ParamCustomPageSize Width: 1 points 252 1008" in ppd
    assert "*ParamCustomPageSize Height: 2 points 360 1916" in ppd


# --- resolution: 300, 600 or 1200 dpi in -------------------------------------------

L_BBOX = (9.6, 14.2, 242.4, 351.6)    # L (3.5 x 5 in)'s printable area: 40, 35 px in at 300 dpi
SAMPLE = np.random.default_rng(10).integers(0, 256, (90, 120, 3), dtype=np.uint8)   # at 300 dpi


def run_dpi(filt, img, media: str, dpi: int, options: str = "", borderless: bool = False):  # noqa: F811
    """img at dpi in the corner of an L page's printable area (or the page's, borderless)."""
    env = {k: v for k, v in os.environ.items() if k != "PPD"}
    env["PRO10_SETTIME"] = "20261221000000"
    page = (img, (252, 360), (0, 0, 252, 360), "3.5x5.Borderless") if borderless else \
        (img, (252, 360), L_BBOX, "3.5x5")
    return subprocess.run([str(filt), "1", "u", "t", "1", f"MediaType={media} {options}"], env=env,
                          capture_output=True, input=cupsraster.raster([page], dpi=dpi))


def job(filt, img, media: str, dpi: int, options: str = "", borderless: bool = False) -> bytes:  # noqa: F811
    p = run_dpi(filt, img, media, dpi, options, borderless)
    assert p.returncode == 0, p.stderr
    return p.stdout


def grow(img, f: int):
    return np.repeat(np.repeat(img, f, 0), f, 1)


@pytest.mark.parametrize("borderless", [False, True])
@pytest.mark.parametrize("media, options", [("PhotoProPlat", ""), ("PhotoProLuster", ""), ("Plain", ""),
                                            ("Plain", "cupsPrintQuality=Draft"),
                                            ("PhotoPlusGloss2", "cupsPrintQuality=High")])
@pytest.mark.parametrize("dpi", [600, 1200])
def test_repeated_pixels_print_the_300_dpi_job(filt, dpi, media, options, borderless):  # noqa: F811
    """A 600 or 1200 dpi raster that repeats each 300 dpi pixel 2 x 2 or 4 x 4 prints the
    300 dpi job byte for byte (1200 dpi on a 600 dpi paper: after its 2 x 2 average)."""
    want = job(filt, SAMPLE, media, 300, options, borderless)
    assert job(filt, grow(SAMPLE, dpi // 300), media, dpi, options, borderless) == want


def test_1200_dpi_on_a_600_dpi_paper_is_averaged(filt):  # noqa: F811
    """Detail finer than the paper's dots is averaged into them; on a 1200 dpi paper
    every pixel counts."""
    base = np.random.default_rng(11).integers(1, 255, (180, 240, 3), dtype=np.uint8)   # 600 dpi
    checker = np.tile(np.array([[1, -1], [-1, 1]], np.int16)[:, :, None], (180, 240, 1))
    fine = (grow(base, 2).astype(np.int16) + checker).astype(np.uint8)              # averages to base
    assert job(filt, fine, "PhotoProLuster", 1200) == job(filt, base, "PhotoProLuster", 600)
    assert job(filt, fine, "PhotoProPlat", 1200) != job(filt, base, "PhotoProPlat", 600)


@pytest.mark.parametrize("dpi", [150, 360, 720, 2400])
def test_other_resolutions_fail(filt, dpi):  # noqa: F811
    p = run_dpi(filt, SAMPLE, "PhotoProPlat", dpi)
    assert p.returncode != 0 and b"300, 600 or 1200 dpi" in p.stderr


def test_ppd_resolutions():
    ppd = PPD.read_text(encoding="latin-1")
    got = re.findall(r"^\*Resolution (\w+)/[^:]*: \"<</HWResolution\[(\d+) (\d+)\]>>setpagedevice\"", ppd, re.M)
    assert got == [("300dpi", "300", "300"), ("600dpi", "600", "600"), ("1200dpi", "1200", "1200")]
    assert "*DefaultResolution: 600dpi" in ppd


# --- the PPD, the filter and install.sh agree ----------------------------------------

def ppd_media_types() -> list[str]:
    return re.findall(r"^\*MediaType (\w+)/", PPD.read_text(encoding="latin-1"), re.M)


@pytest.mark.parametrize("media", ppd_media_types())
def test_every_media_type_is_known(filt, media):  # noqa: F811
    p = run_page(filt, (612, 792), "Letter.Art30", media)
    assert b"unknown MediaType" not in p.stderr, p.stderr


def test_install_accepts_every_media_type():
    sh = (DRIVER / "install.sh").read_text()
    medias = re.search(r'medias="([^"]*)"', sh).group(1).split()
    assert medias == ppd_media_types()


def test_ppd_options():
    ppd = PPD.read_text(encoding="latin-1")
    assert "*cupsPrintQuality Draft/Fast:" in ppd
    assert "*ColorModel Gray/Grayscale:" in ppd
    assert '*cupsFilter: "application/vnd.cups-command 100 commandtopro10"' in ppd
    assert '*cupsCommands: "Clean PrintSelfTestPage"' in ppd


# --- maintenance ------------------------------------------------------------------------

def command(filt, text: str):  # noqa: F811
    env = dict(os.environ, PRO10_SETTIME="20261221120000")
    return subprocess.run([str(DRIVER / "commandtopro10"), "1", "u", "t", "1", ""], env=env,
                          input=("#CUPS-COMMAND\n" + text).encode(), capture_output=True)


@pytest.mark.parametrize("text, bjl", [
    ("Clean all\n", b"@Cleaning=1ALL\n"),
    ("Clean\n", b"@Cleaning=1ALL\n"),
    ("Clean deep\n", b"@Cleaning=2ALL\n"),
    ("PrintSelfTestPage\n", b"@TestPrint=NozzleCheck\n"),
])
def test_maintenance_command(filt, text, bjl):  # noqa: F811
    p = command(filt, text)
    assert p.returncode == 0, p.stderr
    blk = b"\x1b[K\x02\x00\x00\x1fBJLSTART\n"
    want = (blk + b"ControlMode=Driver\n$JobType=Mnt\nBJLEND\n"
            + blk + b"ControlMode=Common\nSetTime=20261221120000\nBJLEND\n"
            + blk + bjl + b"BJLEND\n")
    out = p.stdout
    assert out.startswith(b"<?xml") and b"<ivec:operation>StartJob</ivec:operation>" in out
    assert want in out and out.endswith(b"<ivec:operation>EndJob</ivec:operation><ivec:param_set "
                                        b"servicetype=\"print\"><ivec:jobID>00000001</ivec:jobID>"
                                        b"</ivec:param_set></ivec:contents></cmd>")
    # the same IVEC wrapper as a print job
    job = (CAP / "sizes__proplat__std__letter.prn").read_bytes()[:2048]
    assert out[:out.index(b"\x1b[K")] == job[:job.index(b"\x1b[K")]


def test_report_levels_sends_nothing(filt):  # noqa: F811
    p = command(filt, "ReportLevels\n")
    assert p.returncode == 0 and p.stdout == b""


def test_unknown_command_fails(filt):  # noqa: F811
    p = command(filt, "Frobnicate\n")
    assert p.returncode != 0 and b"unknown command" in p.stderr
