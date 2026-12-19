"""Tests for scripts/zone_geometry.py: the straight-line regions, their fit to SkillCorner's labels, and the drawn path."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))
import zone_geometry as Z  # noqa: E402
from basketball_shot_trace.config import SOURCE_DIR  # noqa: E402

needs_data = pytest.mark.skipif(not SOURCE_DIR.exists(), reason="run scripts/acquire_data.py first")


def name(x, y):
    return Z.REGIONS[int(Z.classify([x], [y])[0])]


def test_known_spots_get_the_expected_region():
    # the review's hand-picked positions (verify/scouting_review.md) plus one per divider side
    assert name(-40.5, 0) == "ra"
    assert name(-44, 22.5) == "left corner three" and name(-44, -22.5) == "right corner three"
    assert name(-15, 0) == "middle three"
    assert name(-28, 0) == "key"
    assert name(30, 0) == "backcourt"
    assert name(-5, 0) == "far"                    # 35.75 ft from the hoop
    assert name(-20, 0) == "middle two"            # just inside the arc, straight on
    assert name(-30, 12) == "left wing two" and name(-30, -12) == "right wing two"
    assert name(-40, 15) == "left corner two"
    assert name(-25, 20) == "left wing three"


def test_every_point_gets_a_region():
    xs, ys = np.meshgrid(np.linspace(-50, 10, 61), np.linspace(-30, 30, 61))
    assert (Z.classify(xs.ravel(), ys.ravel()) >= 0).all()


def test_a_moved_divider_changes_the_labels():
    # the agreement gate can fail: moving the middle/wing two-point divider relabels points near it
    pts = np.array([[-22.0, 6.0], [-21.0, 7.0]])     # 18 and 20 deg from the hoop: middle two under the fit
    base = Z.classify(pts[:, 0], pts[:, 1])
    moved = Z.classify(pts[:, 0], pts[:, 1], {**Z.params(), "MIDDLE_TWO_DEG": 15.0})
    assert (base != moved).all()


def test_divider_path_is_straight_except_the_deep_arc():
    d = Z.divider_path()
    assert d.count("A") == 1                       # one arc command: the deep line
    assert d.count("M") == 9                       # 4 dividers per side + the arc
    assert "C" not in d and "Q" not in d


def test_label_points_cover_the_drawn_regions():
    got = {l["region"] for l in Z.label_points()}
    assert "backcourt" not in got                  # not inside the drawn half court
    assert {"far", "key", "ra", "middle two", "middle three", "left corner three", "right corner two"} <= got


@needs_data
def test_constants_are_the_fit_and_the_agreement_is_recorded():
    X, L = Z.training_points()
    assert Z.agreement(X, L) == Z.AGREEMENT
    assert Z.AGREEMENT["x"] / Z.AGREEMENT["n"] >= 0.98
    assert Z.fit(X, L) == Z.params()


@needs_data
def test_a_wrong_constant_loses_agreement():
    X, L = Z.training_points()
    worse = Z.agreement(X, L, {**Z.params(), "FAR_R": 28.0})
    assert worse["x"] < Z.AGREEMENT["x"] - 500
