"""The figure script must refuse to draw if its window changes drift from the verified report values.

These tests need no tracking data: they feed synthetic mean-distance traces to the same two functions the script uses.
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import fig_combined as fc  # noqa: E402


def synthetic_traces(final, earlier):
    """51-sample mean traces whose window changes are exactly the given values (feet)."""
    traces = {}
    for fam in fc.FAMS:
        tr = np.full(51, 10.0)
        tr[0] = 10.0 + earlier[fam]  # earlier window change = tr[0] - tr[12]
        tr[12] = 10.0
        tr[38] = 10.0 + final[fam]  # final window change = tr[38] - tr[50]
        tr[50] = 10.0
        traces[fam] = tr
    return traces


FINAL = {"catch-and-shoot": 3.51, "dribble-created": 0.93}
EARLIER = {"catch-and-shoot": -1.29, "dribble-created": 0.74}


def test_verified_values_pass():
    fc.assert_matches_verified(fc.window_changes(synthetic_traces(FINAL, EARLIER)))


def test_unrounded_report_values_pass():
    final = {"catch-and-shoot": 3.5102, "dribble-created": 0.9277}
    earlier = {"catch-and-shoot": -1.2849, "dribble-created": 0.7378}
    fc.assert_matches_verified(fc.window_changes(synthetic_traces(final, earlier)))


@pytest.mark.parametrize("fam", fc.FAMS)
@pytest.mark.parametrize("which", ["final", "earlier"])
def test_perturbed_window_fails(fam, which):
    final, earlier = copy.deepcopy(FINAL), copy.deepcopy(EARLIER)
    (final if which == "final" else earlier)[fam] += 0.05
    with pytest.raises(AssertionError, match="disagrees with the verified"):
        fc.assert_matches_verified(fc.window_changes(synthetic_traces(final, earlier)))


def test_missing_key_fails():
    changes = fc.window_changes(synthetic_traces(FINAL, EARLIER))
    del changes[("dribble-created", "D")]
    with pytest.raises(AssertionError):
        fc.assert_matches_verified(changes)
