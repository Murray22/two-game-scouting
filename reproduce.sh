#!/usr/bin/env bash
# Rebuild everything in the README from a clean clone: data, study, checks, figures, tests, page data.
# Run from the repo root inside an activated venv after: pip install -e '.[test]'
set -euo pipefail
python scripts/acquire_data.py
python -I scripts/scouting.py
python -I scripts/layers.py
python -I scripts/evidence.py
python -I scripts/two_game_recovery.py
python -I scripts/two_game_recovery.py --posthoc
python -I verify/two_game_m_intervals_and_fouled.py
python -I scripts/fig_scouting_recovery.py
python -I scripts/build.py   # earlier study; a smoke test checks its figures
python -m pytest -q
python -I scripts/scouting_export.py
(cd explorer && npm install && npm test)
python -I scripts/fig_scouting_report.py   # Figure 1: builds the page and screenshots it (needs Playwright's Chromium)
