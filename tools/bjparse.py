#!/usr/bin/env python3
"""Entry point: uv run tools/bjparse.py {dump,stats,diff,render} ..."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pro10re.cli import main  # noqa: E402

sys.exit(main())
