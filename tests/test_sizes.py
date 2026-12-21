"""The filter's paper sizes (tools/make_sizes.py) against Canon's page setups.

For every size, bordered and borderless, a white page through the C filter sends
the same page setup bytes as Canon's driver did for that size (batch 02 parts A
and B), and for every paper the setup Canon sends for it (part D, and the High
jobs). A white page needs only a tiny raster: the filter places it in the
imaging box, and nothing is inked.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import make_sizes  # noqa: E402
from pro10re import cupsraster, stream  # noqa: E402
from test_driver import filt  # noqa: E402,F401  (fixture: builds the filter)

CAP = ROOT / "captures/2026-12-21"
SETUP = b"\x1b(b\x01\x00\x01"


def canon_setup(stem: str, media: str = "proplat", quality: str = "std", path: Path | None = None) -> bytes:
    """Canon's page setup: from compression-on to just before the raster."""
    path = path or CAP / f"sizes__{media}__{quality}__{stem}.prn"
    with open(path, "rb") as f:
        buf = f.read(1 << 16)
    if buf.startswith(b"version https://git-lfs"):
        pytest.skip("captures not fetched (git lfs pull)")
    start = buf.index(SETUP)
    toks = stream.tokenize(buf[start:])
    end = next(t.offset for t in toks if t.kind == "esc(" and t.cmd in "eL")
    return buf[start:start + end]


def filter_setup(filt, kw: str, size, borderless: bool, media: str = "PhotoProPlat",  # noqa: F811
                 options: str = "", stderr: list | None = None) -> bytes:
    W, H = make_sizes.pt(size[3]), make_sizes.pt(size[4])
    l, r, t, b = (v * 72 / 600 for v in size[7])
    bbox = (0, 0, W, H) if borderless else (l, b, W - r, H - t)
    name = kw + (".Borderless" if borderless else "")
    white = np.full((8, 8, 3), 255, np.uint8)
    env = {k: v for k, v in os.environ.items() if k != "PPD"}
    p = subprocess.run([str(filt), "1", "u", "t", "1", f"MediaType={media} {options}"], env=env, check=True,
                       capture_output=True, input=cupsraster.raster([(white, (W, H), bbox, name)]))
    assert b"WARNING" not in p.stderr, p.stderr
    if stderr is not None:
        stderr.append(p.stderr)
    out = p.stdout
    start = out.index(SETUP)
    return out[start:out.index(b"\x1b(e\x02\x00\x00\x01", start)]   # page end


CASES = [(s[0], s, False, s[2]) for s in make_sizes.SIZES] + \
        [(s[0], s, True, s[2] + "-bl") for s in make_sizes.SIZES if s[8]]


@pytest.mark.parametrize("kw, size, borderless, stem", CASES, ids=[c[3] for c in CASES])
def test_page_setup_is_canons(filt, kw, size, borderless, stem):  # noqa: F811
    assert filter_setup(filt, kw, size, borderless) == canon_setup(stem)


# Plus Glossy II (600 dpi): the first run of part A, and 4x6 borderless from part B
GLOSSY2 = [(s[0], s, False, s[2]) for s in make_sizes.SIZES
           if s[2] in ("letter", "legal", "11x17", "a5", "a4", "a3", "a3plus", "hagaki", "hagaki2")] + \
          [("4x6", next(s for s in make_sizes.SIZES if s[0] == "4x6"), True, "4x6-bl")]


@pytest.mark.parametrize("kw, size, borderless, stem", GLOSSY2, ids=[c[3] for c in GLOSSY2])
def test_glossy2_page_setup_is_canons(filt, kw, size, borderless, stem):  # noqa: F811
    got = filter_setup(filt, kw, size, borderless, "PhotoPlusGloss2")
    assert got == canon_setup(stem, "glossy2")


SIZE = {s[2]: s for s in make_sizes.SIZES}
# Every Media Type against its part D job (Letter, or Letter Art Paper Margin 30 where
# Canon's driver asks for it), at the quality Canon's driver used: High is Canon's own
# choice for those papers, so it needs no option.
PAPERS = [("Plain", "plain", "std", "letter"),
          ("PhotoProPlatN", "proplatn", "std", "letter"),
          ("PhotoProLuster", "proluster", "std", "letter"),
          ("PhotoProSemiGloss", "semigloss", "std", "letter"),
          ("PhotopaperMatte", "matte", "std", "letter"),
          ("OtherGlossyWide", "otherglossywide", "high", "letter-art30"),
          ("OtherGlossy", "otherglossy", "high", "letter"),
          ("FineArtMuseumEtching", "museumetching", "std", "letter-art30"),
          ("FineArtOther1", "otherfineart1", "high", "letter-art30"),
          ("FineArtOther2", "otherfineart2", "high", "letter-art30"),
          ("Canvas", "canvas", "high", "letter-art30"),
          ("HagakiA", "hagakia", "std", "hagaki"),
          ("InkJetHagaki", "inkjethagaki", "std", "hagaki"),
          ("Hagaki", "hagaki", "std", "hagaki")]


@pytest.mark.parametrize("media, slug, quality, stem", PAPERS, ids=[c[1] for c in PAPERS])
def test_paper_setup_is_canons(filt, media, slug, quality, stem):  # noqa: F811
    size = SIZE[stem]
    err = []
    got = filter_setup(filt, size[0], size, False, media, stderr=err)
    assert got == canon_setup(stem, slug, quality)
    assert (b"manual feed slot" in err[0]) == (slug in ("museumetching", "canvas"))


# Print Quality High, against Canon's High jobs (batch 01 and 02)
HIGH = [("Plain", "letter", ROOT / "captures/2026-12-21/fine_ramps__plain__high__letter.prn"),
        ("PhotoProPlat", "4x6", ROOT / "captures/2026-12-20/primaries__proplat__high__a.prn"),
        ("HawksTune", "4x6", ROOT / "captures/2026-12-20/primaries__proplat__high__a.prn"),
        ("PhotoPlusGloss2", "4x6", CAP / "rgb_cube9__glossy2__high__4x6.prn")]


@pytest.mark.parametrize("media, stem, path", HIGH, ids=[c[0] for c in HIGH])
@pytest.mark.parametrize("option", ["cupsPrintQuality=High", "print-quality=5"])
def test_high_setup_is_canons(filt, media, stem, path, option):  # noqa: F811
    size = SIZE[stem]
    assert filter_setup(filt, size[0], size, False, media, option) == canon_setup(stem, path=path)


def test_no_high_prints_standard(filt):  # noqa: F811
    """Hagaki: Canon's driver offers no High on it."""
    size = SIZE["hagaki"]
    err = []
    got = filter_setup(filt, size[0], size, False, "Hagaki", "cupsPrintQuality=High", err)
    assert got == canon_setup("hagaki", "hagaki")
    assert b"Standard quality only" in err[0]


def run_white(filt, kw: str, media: str):  # noqa: F811
    size = SIZE[kw]
    W, H = make_sizes.pt(size[3]), make_sizes.pt(size[4])
    white = np.full((8, 8, 3), 255, np.uint8)
    env = {k: v for k, v in os.environ.items() if k != "PPD"}
    return subprocess.run([str(filt), "1", "u", "t", "1", f"MediaType={media}"], env=env, capture_output=True,
                          input=cupsraster.raster([(white, (W, H), (0, 0, W, H), size[0] + ".Borderless")]))


@pytest.mark.parametrize("media", ["Canvas", "FineArtMuseumEtching", "OtherGlossyWide"])
def test_art_paper_needs_art30_size(filt, media):  # noqa: F811
    p = run_white(filt, "letter", media)
    assert p.returncode != 0 and b"Art Paper Margin 30" in p.stderr and b"Letter.Art30" in p.stderr


@pytest.mark.parametrize("media", ["Plain", "HagakiA", "InkJetHagaki"])
def test_no_borderless_on_paper(filt, media):  # noqa: F811
    """Borderless only where Canon's driver offers it (captured, or extrapolated:
    test_modes.py)."""
    p = run_white(filt, "4x6", media)
    assert p.returncode == 0 and b"printing with borders" in p.stderr
    assert b"\x1b(p\x2e\x00\x00\x00" not in p.stdout          # ESC (p with the area: bordered


def test_generated_files_are_current():
    assert make_sizes.HEADER.read_text() == make_sizes.header()
    ppd = make_sizes.PPD.read_text(encoding="latin-1")
    assert make_sizes.ppd_text(ppd) == ppd


@pytest.mark.parametrize("page_pt, name, want", [
    ((360, 504), "", "5x7"),                 # 5x7 and 2L differ by 0.6 pt: the nearer wins
    ((360, 505), "", "127x178mm"),
    ((612, 792), "", "Letter"),              # by size, never the Art Paper Margin variant
    ((612, 792), "Letter.Art30", "Letter.Art30"),
    ((595, 842), "na_a4_210x297mm", "A4"),   # a name the PPD doesn't have: by size
    ((842, 1191), "A3.Borderless", "A3"),
    ((842, 1191), "A3.Fullbleed", "A3"),     # driver 0.3's name
])
def test_size_lookup(filt, page_pt, name, want):  # noqa: F811
    white = np.full((8, 8, 3), 255, np.uint8)
    env = {k: v for k, v in os.environ.items() if k != "PPD"}
    p = subprocess.run([str(filt), "1", "u", "t", "1", ""], env=env, check=True, capture_output=True,
                       input=cupsraster.raster([(white, page_pt, (20, 20, page_pt[0] - 20, page_pt[1] - 20), name)]))
    assert f"paper size {want}".encode() in p.stderr, p.stderr
