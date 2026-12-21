"""tools/size_entry.py reads Canon's page setup as the driver's SIZES table has it."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import size_entry  # noqa: E402
from pro10re import color  # noqa: E402

CAP = ROOT / "captures/2026-12-20"


def test_4x6_setup_is_the_drivers():
    a = size_entry.page_setup(size_entry.setup(CAP / "primaries__proplat__std__a.prn"))
    b = size_entry.page_setup(size_entry.setup(CAP / "primaries__proplat__std__bl.prn"))
    assert (a["paper_w"], a["paper_h"], a["size_code"], a["media_code"], a["byte7"]) == (2400, 3600, 0x34, 0x33, 0)
    assert (a["left"], a["right"], a["top"], a["bottom"]) == (80, 80, 70, 118)
    assert b["borderless"] and (-b["left"], -b["right"], -b["top"], -b["bottom"]) == (66, 67, 47, 119)
    assert size_entry.ppd_name(a["paper_w"], a["paper_h"]) == ("4x6", "4 x 6 in")


def test_letter_setup_is_the_drivers():
    """Pro Platinum on Letter (batch 02): media byte 0x33 as on 4x6, and the 4x6 table."""
    f = ROOT / "captures/2026-12-21/sizes__proplat__std__letter.prn"
    a = size_entry.page_setup(size_entry.setup(f))
    assert (a["paper_w"], a["paper_h"], a["size_code"], a["media_code"], a["byte7"]) == (5100, 6600, 0x0d, 0x33, 7)
    assert (a["left"], a["right"], a["top"], a["bottom"]) == (151, 149, 70, 118)
    assert size_entry.differences(size_entry.setup(f), size_entry.setup(size_entry.REFERENCE)) == []
    chans, amount, _ = size_entry.patches(f)
    fit = size_entry.match_table(chans, amount)
    assert fit["4x6"][1] < fit["media43"][1] and sum(fit["4x6"]) < 0.05, fit


def test_only_the_new_commands_differ():
    ref = size_entry.setup(size_entry.REFERENCE)
    assert size_entry.differences(size_entry.setup(CAP / "primaries__proplat__std__bl.prn"), ref) == []
    g2 = size_entry.differences(size_entry.setup(CAP / "primaries__glossy2__std__a.prn"), ref)
    assert {d.split(":")[0] for d in g2} == {"ESC (c", "ESC (d", "ESC (t", "ESC (l", "ESC (J", "ESC (L"}


def test_table_match_picks_its_own_table():
    rgb = np.array(size_entry.NODES, np.float32)
    for name, path in size_entry.TABLES.items():
        levels, chans, table, _ = color.load_lut(path)
        fit = size_entry.match_table(chans, color.tetra(rgb, levels, table))
        assert fit[name] == (0.0, 0.0)
        other = fit["media43" if name == "4x6" else "4x6"]
        assert other[1] > 0.03


def test_patches_found_on_part_a_captures():
    """Batch 02 part A: the chart at actual size, turned on landscape paper, and
    shrunk by Canon's "(Scaled)" sizes. White patch blank, black patch mostly k."""
    cap = ROOT / "captures/2026-12-21"
    for name, turn, scale in [("letter", 0, 1.0), ("hagaki2", 270, 1.0), ("a2-scaled", 0, 0.224)]:
        chans, amount, place = size_entry.patches(cap / f"sizes__glossy2__std__{name}.prn")
        assert place["turn"] == turn and abs(place["scale"] - scale) < 0.015, (name, place)
        assert amount[26].sum() == 0, name                                   # white
        assert amount[0, chans.index("k")] > 1 and amount[0].argmax() == chans.index("k"), name
        assert all(amount[i].sum() > 0.5 for i in range(33) if i != 26), name


def test_patches_found_when_the_marks_are_cut_off():
    """Pro Platinum, part A redo. L paper is as big as the chart, so its margins cut the
    corner marks off: the grid is found at actual size. Every size matches the
    Pro Platinum table equally (one table for all sizes)."""
    cap = ROOT / "captures/2026-12-21"
    fits = []
    for name in ("l", "14x17", "a3plus-art30"):
        chans, amount, place = size_entry.patches(cap / f"sizes__proplat__std__{name}.prn")
        assert bool(place.get("clipped")) == (name == "l") and place["turn"] == 0, (name, place)
        fit = size_entry.match_table(chans, amount)
        assert sum(fit["4x6"]) < 0.05 and fit["4x6"][1] < fit["media43"][1], (name, fit)
        fits.append(fit["4x6"])
    assert np.ptp(np.array(fits), axis=0).max() < 0.002


def test_2l_is_not_5x7():
    assert size_entry.ppd_name(3000, 4205)[0] == "2L"      # 127 x 178 mm
    assert size_entry.ppd_name(3000, 4200)[0] == "5x7"     # 5 x 7 in
