"""Tests that compare against Canon's jobs need captures/, which is not published.

Canon's captured jobs stay on the machine that made them (see docs/DEVELOPMENT.md,
"Captures"). A test that opens a capture that is not there is skipped, not failed;
every other test runs as usual.
"""

from __future__ import annotations

from pathlib import Path

import pytest

CAPTURES = Path(__file__).resolve().parents[1] / "captures"


def _missing_capture(e: FileNotFoundError) -> bool:
    return e.filename is not None and Path(e.filename).resolve().is_relative_to(CAPTURES)


@pytest.hookimpl(wrapper=True)
def pytest_runtest_setup(item):
    try:
        return (yield)
    except FileNotFoundError as e:
        if _missing_capture(e):
            pytest.skip(f"capture not here: {Path(e.filename).relative_to(CAPTURES)}")
        raise


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item):
    try:
        return (yield)
    except FileNotFoundError as e:
        if _missing_capture(e):
            pytest.skip(f"capture not here: {Path(e.filename).relative_to(CAPTURES)}")
        raise
