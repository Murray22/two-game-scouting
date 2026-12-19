"""End-to-end: build the full dataset from acquired data and check it reproduces the README.

Requires `scripts/acquire_data.py` to have been run first; skipped otherwise (this is the one test
in the suite that needs the real ~10-game dataset, not a synthetic fixture).
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from basketball_shot_trace.config import SOURCE_DIR, TRACKING_DIR  # noqa: E402
from basketball_shot_trace.dataset import build_jumper_dataset  # noqa: E402

pytestmark = pytest.mark.skipif(not SOURCE_DIR.exists(), reason="run scripts/acquire_data.py first")


@pytest.fixture(scope="module")
def jumpers():
    return build_jumper_dataset(SOURCE_DIR, TRACKING_DIR)


def test_population_size(jumpers):
    assert len(jumpers) == 691
    assert (jumpers.family == "catch-and-shoot").sum() == 372
    assert (jumpers.family == "dribble-created").sum() == 316


def test_catch_and_shoot_headline_numbers(jumpers):
    g = jumpers[jumpers.family.eq("catch-and-shoot")]
    assert round(g.d_m05.median(), 1) == 9.8
    assert round(g.d_rel.median(), 1) == 5.7
    assert round((g.d_m05 - g.d_rel).median(), 1) == 3.7
    assert round((g.d_m05 - g.d_rel).ge(2).mean(), 2) == 0.77


def test_dribble_created_headline_numbers(jumpers):
    g = jumpers[jumpers.family.eq("dribble-created")]
    assert round(g.d_rel.median(), 1) == 4.1
    assert round((g.d_m05 - g.d_rel).median(), 1) == 0.9
    assert round((g.d_m05 - g.d_rel).ge(2).mean(), 2) == 0.22


def test_onset_release_correlation(jumpers):
    r = jumpers[["d_m05", "d_rel"]].corr().iloc[0, 1]
    assert round(r, 2) == 0.83


def test_pressure_categories_partition_and_match_reported_counts(jumpers):
    g = jumpers.dropna(subset=["d_m05", "contested"]).copy()
    onset_open = g.d_m05 >= 6.0
    release_open = ~g.contested.astype(bool)
    counts = {"oo": 0, "oc": 0, "cc": 0, "co": 0}
    for o, r in zip(onset_open, release_open):
        counts["oo" if o and r else "oc" if o and not r else "cc" if not o and not r else "co"] += 1
    assert counts == {"oo": 146, "oc": 291, "cc": 206, "co": 47}
    assert len(jumpers) - len(g) == 1


def test_conditional_contested_shares(jumpers):
    for family, numerator, denominator, expected in [
        ("catch-and-shoot", 219, 326, 0.672),
        ("dribble-created", 71, 110, 0.645),
    ]:
        g = jumpers[jumpers.family.eq(family) & jumpers.d_m05.ge(6)]
        assert len(g) == denominator
        assert int(g.contested.eq(True).sum()) == numerator
        assert round(g.contested.eq(True).mean(), 3) == expected


def test_committed_figures_match_build_outputs():
    for name in ("fig1_same_release_different_history.png", "fig2_onset_vs_release_jumpers.png"):
        assert (ROOT / "figures" / name).read_bytes() == (ROOT / "outputs" / name).read_bytes()
