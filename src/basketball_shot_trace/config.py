"""Project paths, overridable for a shared data volume via BASKETBALL_TRACE_DATA_DIR."""
from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.environ.get("BASKETBALL_TRACE_DATA_DIR", PROJECT_ROOT / "data"))
SOURCE_DIR = DATA_DIR / "raw" / "source"
TRACKING_DIR = DATA_DIR / "raw" / "tracking"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
