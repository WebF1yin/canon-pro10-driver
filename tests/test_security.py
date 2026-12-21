"""Hostile input: whoever may print to the queue sends the options, any raster header
(the PPD takes application/vnd.cups-raster) and any command file. The filters must
refuse what they can't print without reading or writing outside their buffers, and
must not let text from the job start a line on stderr: cupsd acts on lines that start
with PPD: (it rewrites the queue's PPD file), ATTR:, STATE: and the like.
"""

from __future__ import annotations

import os
import re
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from pro10re import cupsraster  # noqa: E402
from test_driver import filt  # noqa: E402,F401  (fixture: builds the filters)

DRIVER = ROOT / "driver"
PPD = DRIVER / "ppd/canon-pro10.ppd"
OURS = re.compile(rb"^(INFO|WARNING|ERROR): |^PAGE: \d+ 1$")   # every line the filters may write


def raster(w: int, h: int, *, bpl: int | None = None, page=(288, 432), bbox=None, name: bytes = b"",
           rows: int | None = None) -> bytes:
    """One page with header fields set as given (cupsraster's layout), and rows lines of data."""
    hdr = bytearray(cupsraster.page_header(np.zeros((1, 1, 3), np.uint8), page))
    struct.pack_into(">II", hdr, 372, w, h)
    struct.pack_into(">I", hdr, 392, w * 3 if bpl is None else bpl)
    if bbox:
        struct.pack_into(">ffff", hdr, 436, *bbox)
    hdr[-64:] = name.ljust(64, b"\0")
    line = (w * 3 if bpl is None else bpl)
    return b"RaS3" + bytes(hdr) + bytes([90]) * line * (h if rows is None else rows)


def run(filt, data: bytes, options: str = "", **env):  # noqa: F811
    e = {**os.environ, "PPD": str(PPD), "PRO10_SETTIME": "20261221120000", **env}
    return subprocess.run([str(filt), "1", "u", "t", "1", options], input=data, env=e, capture_output=True)


def only_our_lines(stderr: bytes) -> None:
    for line in stderr.splitlines():
        assert OURS.match(line) and b"\x1b" not in line, line


# --- raster header ------------------------------------------------------------------

@pytest.mark.parametrize("w, h", [(50000, 2), (2, 50000)])
def test_oversized_raster_is_refused(filt, w, h):  # noqa: F811
    """libcups lets through up to 16777215 pixels each way; the filter takes 40000."""
    p = run(filt, raster(w, h, rows=2))
    assert p.returncode == 1 and b"pixels each way" in p.stderr, p.stderr


@pytest.mark.parametrize("name", [b"A" * 64, b"4x6" + b"B" * 61, b"4x6.Borderless" + b"\xff" * 50])
def test_page_size_name_without_end(filt, name):  # noqa: F811
    """libcups leaves the 64 bytes as sent; the name is read only up to its last byte."""
    p = run(filt, raster(1200, 1800, name=name))
    assert p.returncode == 0, p.stderr
    assert b"paper size 4x6" in p.stderr


@pytest.mark.parametrize("bbox", [(float("nan"), 0.0, 100.0, float("nan")), (1e30, 0.0, 100.0, -1e30),
                                  (float("-inf"), 0.0, 100.0, float("inf"))])
def test_imaging_box_no_page_has(filt, bbox):  # noqa: F811
    """A raster smaller than the page is placed by its imaging box: a box edge that is no
    number or far off the page counts as 0, so here the raster starts at the top left."""
    p = run(filt, raster(300, 400, bbox=bbox))
    assert p.returncode == 0, p.stderr
    assert p.stdout == run(filt, raster(300, 400, bbox=(0.0, 0.0, 100.0, 432.0))).stdout


# --- text from the job on stderr ----------------------------------------------------------

@pytest.mark.parametrize("options", [
    "MediaType=x\\\nPPD:\\ cupsFilter2=evil",          # as cupsd escapes a newline in a value
    "Profile=a\\\nATTR:\\ marker-levels=1",
    "MediaType=\x1b]0;title\x07\x1b[31mred",
])
def test_option_text_cannot_start_a_line(filt, options):  # noqa: F811
    p = run(filt, raster(1200, 1800), options)
    assert p.returncode == 0, p.stderr
    assert b"unknown " in p.stderr
    only_our_lines(p.stderr)


def test_settime_only_digits(filt):  # noqa: F811
    """PRO10_SETTIME goes into the job only as 14 digits; anything else: the clock."""
    p = run(filt, raster(1200, 1800), PRO10_SETTIME="2026\nBJLEND\n12")
    head = p.stdout[:1200]
    assert head.count(b"BJLEND") == 1 and re.search(rb"SetTime=\d{14}\n", head)


# --- command files ------------------------------------------------------------------------

def command(text: str, **env):
    e = {**os.environ, "PRO10_SETTIME": "20261221120000", **env}
    return subprocess.run([str(DRIVER / "commandtopro10"), "1", "u", "t", "1", ""], env=e,
                          input=("#CUPS-COMMAND\n" + text).encode(), capture_output=True)


def test_each_command_once(filt):  # noqa: F811
    p = command("Clean deep\n" * 16 + "Clean all\nClean\nPrintSelfTestPage\nClean deep\n")
    assert p.returncode == 0, p.stderr
    assert p.stdout.count(b"@Cleaning=2ALL") == 1 and p.stdout.count(b"@Cleaning=1ALL") == 1
    assert p.stdout.count(b"@TestPrint=NozzleCheck") == 1


def test_command_text_cannot_start_a_line(filt):  # noqa: F811
    p = command("Clean \x1b[31mred\nfoo\rPPD: x=1\x1b]0;t\x07\n")
    assert p.returncode == 1
    only_our_lines(p.stderr)
    assert b"\r" not in p.stderr


def test_command_settime_only_digits(filt):  # noqa: F811
    p = command("Clean\n", PRO10_SETTIME="2026\nBJLEND\n12")
    assert p.stdout.count(b"BJLEND") == 3 and re.search(rb"SetTime=\d{14}\n", p.stdout)
