"""Pytest root conftest - ensures the src/ layout is on sys.path.

Shiremoot Regulatory uses the src/ package layout: Python code lives under
src/shiremoot_regulatory/ rather than at the repo root. Python does not
include src/ on sys.path by default, so a test module that does

    from shiremoot_regulatory.corpora.feasibility import ProbeTarget

will fail with ModuleNotFoundError unless either (a) the package is
installed with `pip install -e .` in editable mode (which maps
src/shiremoot_regulatory onto sys.path automatically), or (b) sys.path
is augmented at pytest startup.

This conftest.py implements (b) as a safety net: pytest can collect and
run the test suite on a cleanly cloned checkout without a prior pip
install step. The file is intentionally at the repo root (not in tests/)
so pytest discovers it as the rootdir conftest and loads it before any
test module is imported.

In CI and in a fully-set-up developer environment, `pip install -e .`
remains the preferred setup step because it also makes the package
importable outside pytest. This file complements that; it does not
replace it.
"""

from __future__ import annotations

import sys
from pathlib import Path

_SRC = Path(__file__).resolve().parent / "src"
if _SRC.is_dir() and str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))
