#!/usr/bin/env python3
"""SkillCorner's court regions as straight court geometry (the one file holding the zone constants).

The page draws the regions with the court's own lines (three-point line, key, restricted area, half-court line) plus a few
straight dividers, and one court-style arc for deep (`far`) shots. The divider angles and distances below were fitted to
SkillCorner's own labelled points (every event row with a location and a region, all 10 games: the same 30,552 pairs
scripts/scouting.py's ZoneMap uses), by coordinate ascent on agreement, one parameter at a time, two passes.
`fit()` repeats that fit; tests/test_zone_geometry.py checks that it lands on these constants.

Frame: attack-normalised event coordinates in feet, attacked basket at negative x, y > 0 is the offence's left.
Angles are measured at the hoop centre from the line towards half court (0 deg) to the sideline direction (90 deg), |y| only.

Run:  python -I scripts/zone_geometry.py      (refits and prints the agreement; changes nothing)
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

# ---- court lines (FIBA; the same numbers as explorer/src/court.ts)
HALF = 45.93               # baseline at x = -HALF
HOOP_X = -40.75            # hoop centre (fitted from shot.distance in verify/scouting_review.md, residual 0.000)
ARC_R = 22.15              # three-point arc radius
CORNER_Y = 21.65           # straight corner segments of the three-point line, |y|
KEY_HALF = 8.04            # key half-width
KEY_FRONT_X = -HALF + 19.03  # free-throw line
RA_R = 4.10                # restricted-area arc
SIDELINE_Y = 24.6

# ---- fitted dividers (court lines above are not fitted)
MIDDLE_TWO_DEG = 22.8      # middle two | wing two, radial from the hoop
MIDDLE_THREE_DEG = 22.9    # middle three | wing three, radial
CORNER_TWO_DEG = 77.2      # wing two | corner two, radial
CORNER_THREE_X = -35.9     # wing three | corner three, straight across at this x (the arc meets the corner segment at -36.07)
FAR_R = 31.5               # three-point band | deep ("far"): an arc around the hoop, concentric with the three-point arc

# agreement of this geometry with the labelled points, from fit() (tests/test_zone_geometry.py recomputes it)
AGREEMENT = {"x": 30253, "n": 30552}

FIT_RANGES = {
    "MIDDLE_TWO_DEG": (18.0, 28.0, 0.1),
    "MIDDLE_THREE_DEG": (18.0, 28.0, 0.1),
    "CORNER_TWO_DEG": (70.0, 85.0, 0.1),
    "CORNER_THREE_X": (-40.0, -32.0, 0.1),
    "FAR_R": (29.0, 34.0, 0.1),
}

REGIONS = ["backcourt", "far", "key", "left corner three", "left corner two", "left wing three", "left wing two",
           "middle three", "middle two", "ra", "right corner three", "right corner two", "right wing three",
           "right wing two"]


def params() -> dict:
    return {k: globals()[k] for k in FIT_RANGES}


def classify(x, y, p: dict | None = None) -> np.ndarray:
    """Region index (into REGIONS) of each point under the straight-line geometry with parameters p."""
    p = params() if p is None else p
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    dx = x - HOOP_X
    r = np.hypot(dx, y)
    ang = np.degrees(np.arctan2(np.abs(y), dx))
    left = y > 0
    idx = {k: i for i, k in enumerate(REGIONS)}
    out = np.full(len(x), -1, dtype=np.int64)

    def put(mask, name_left, name_right=None):
        if name_right is None:
            out[mask & (out < 0)] = idx[name_left]
        else:
            out[mask & left & (out < 0)] = idx[name_left]
            out[mask & ~left & (out < 0)] = idx[name_right]

    put(x > 0, "backcourt")
    put(r > p["FAR_R"], "far")
    put(r <= RA_R, "ra")
    put((np.abs(y) <= KEY_HALF) & (x <= KEY_FRONT_X), "key")
    three = (r > ARC_R) | (np.abs(y) > CORNER_Y)
    put(three & (x < p["CORNER_THREE_X"]), "left corner three", "right corner three")
    put(three & (ang > p["MIDDLE_THREE_DEG"]), "left wing three", "right wing three")
    put(three, "middle three")
    put(ang > p["CORNER_TWO_DEG"], "left corner two", "right corner two")
    put(ang > p["MIDDLE_TWO_DEG"], "left wing two", "right wing two")
    put(np.ones(len(x), dtype=bool), "middle two")
    return out


def agreement(X: np.ndarray, L: np.ndarray, p: dict | None = None) -> dict:
    li = np.array([REGIONS.index(v) for v in L])
    hit = classify(X[:, 0], X[:, 1], p) == li
    return {"x": int(hit.sum()), "n": int(len(L))}


def fit(X: np.ndarray, L: np.ndarray, start: dict | None = None, passes: int = 2) -> dict:
    """Coordinate ascent: each parameter in turn takes the grid value with the most agreement (ties: the lowest value)."""
    p = dict(params() if start is None else start)
    for _ in range(passes):
        for k, (lo, hi, step) in FIT_RANGES.items():
            vals = np.round(np.arange(lo, hi + step / 2, step), 4)
            scores = [agreement(X, L, {**p, k: float(v)})["x"] for v in vals]
            p[k] = float(vals[int(np.argmax(scores))])
    return p


# ---- drawing, in the page's half-court SVG units (sx = -y, sy = x + HALF; hoop at the top)
def _pt(x, y) -> str:
    return f"{-y:.2f} {x + HALF:.2f}"


def _ray(deg: float, r0: float, r1: float, sign: int) -> str:
    c, s = np.cos(np.radians(deg)), np.sin(np.radians(deg)) * sign
    return f"M{_pt(HOOP_X + r0 * c, r0 * s)}L{_pt(HOOP_X + r1 * c, r1 * s)}"


def divider_path(p: dict | None = None) -> str:
    """The fitted dividers as one SVG path: straight segments plus the deep arc. The court's own lines are drawn by the page."""
    p = params() if p is None else p
    out = []
    # middle | wing, two-point band: from the free-throw line (front of the key) out to the three-point arc
    t = np.radians(p["MIDDLE_TWO_DEG"])
    r_key = (KEY_FRONT_X - HOOP_X) / np.cos(t)
    for sgn in (1, -1):
        out.append(_ray(p["MIDDLE_TWO_DEG"], r_key, ARC_R, sgn))
        out.append(_ray(p["MIDDLE_THREE_DEG"], ARC_R, p["FAR_R"], sgn))
        # wing | corner, two-point band: from the side of the key to the three-point line
        c = np.radians(p["CORNER_TWO_DEG"])
        out.append(_ray(p["CORNER_TWO_DEG"], KEY_HALF / np.sin(c), ARC_R, sgn))
        # wing | corner, three-point band: straight across from the corner segment to the sideline
        out.append(f"M{_pt(p['CORNER_THREE_X'], sgn * CORNER_Y)}L{_pt(p['CORNER_THREE_X'], sgn * SIDELINE_Y)}")
    # deep arc between the sidelines
    dx = np.sqrt(p["FAR_R"] ** 2 - SIDELINE_Y ** 2)
    a, b = _pt(HOOP_X + dx, SIDELINE_Y), _pt(HOOP_X + dx, -SIDELINE_Y)
    out.append(f"M{a}A{p['FAR_R']} {p['FAR_R']} 0 0 0 {b}")
    return "".join(out)


def label_points(p: dict | None = None, step: float = 0.5) -> list[dict]:
    """One label position per region inside the drawn half court: the median of a fine grid's cells in that region."""
    xs = np.arange(-HALF + step / 2, 0, step)
    ys = np.arange(-SIDELINE_Y + step / 2, SIDELINE_Y, step)
    gx, gy = np.meshgrid(xs, ys, indexing="ij")
    lab = classify(gx.ravel(), gy.ravel(), p)
    out = []
    for i, region in enumerate(REGIONS):
        m = lab == i
        if m.sum() < 40:
            continue
        out.append({"region": region, "sx": round(-float(np.median(gy.ravel()[m])), 1),
                    "sy": round(float(np.median(gx.ravel()[m])) + HALF, 1), "cells": int(m.sum())})
    return out


def training_points():
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "scripts"))
    sys.path.insert(0, str(root / "src"))
    import scouting as S
    from basketball_shot_trace.dataset import event_bundle, list_games
    bundles = {g: event_bundle(S.SOURCE_DIR, g) for g in sorted(list_games(S.SOURCE_DIR))}
    return S.collect_zone_training(bundles)


def main() -> int:
    X, L = training_points()
    a = agreement(X, L)
    print(f"constants: {params()}  agreement {a['x']}/{a['n']} = {a['x'] / a['n']:.4f}")
    f = fit(X, L)
    fa = agreement(X, L, f)
    print(f"refit:     {f}  agreement {fa['x']}/{fa['n']} = {fa['x'] / fa['n']:.4f}")
    return 0 if f == params() and a == AGREEMENT else 1


if __name__ == "__main__":
    raise SystemExit(main())
