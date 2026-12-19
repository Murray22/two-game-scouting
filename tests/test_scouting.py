"""Tests for scripts/scouting.py: every gate has a case where it must fire.

Synthetic cases run anywhere; the real-data block needs the acquired dataset and runs the script once
for all three teams (about 2 minutes), plus a second run for one team (G2).
"""
from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))
import scouting as S  # noqa: E402
from basketball_shot_trace.config import SOURCE_DIR, TRACKING_DIR  # noqa: E402

HAVE_DATA = SOURCE_DIR.exists() and TRACKING_DIR.exists() and any(TRACKING_DIR.glob("*.jsonl.gz"))
needs_data = pytest.mark.skipif(not HAVE_DATA, reason="run scripts/acquire_data.py first")


# ------------------------------------------------------------------ G3: bare ratios
def test_g3_walker_fires_on_bare_float():
    assert S.find_bare_ratios({"a": {"three": 0.37}})


def test_g3_walker_fires_on_rate_key_without_x_n():
    assert S.find_bare_ratios({"p": {"three_rate": 3}})
    assert S.find_bare_ratios({"p": {"share": {"x": 1}}})


def test_g3_walker_fires_on_x_without_n():
    assert S.find_bare_ratios({"p": {"T1": {"x": 3}}})


def test_g3_walker_fires_on_float_in_list():
    assert S.find_bare_ratios({"p": [0.5]})


def test_g3_walker_accepts_x_n_and_allowed_floats():
    ok = {"T1": {"x": 3, "n": 10}, "usual_spot": {"median_x": -30.12, "cov_xy": 1.5, "three_share": {"x": 1, "n": 4}}}
    assert S.find_bare_ratios(ok) == []


# ------------------------------------------------------------------ G2: determinism
def test_g2_render_ignores_insertion_order():
    a = {"b": 1, "a": {"y": 2.0, "x": 1}}
    b = {"a": {"x": 1, "y": 2.0}, "b": 1}
    assert S.render(a) == S.render(b)
    assert json.dumps(a) != json.dumps(b)  # the plain dump would differ, so this test can fail


def test_g2_render_detects_a_different_document():
    assert S.render({"a": 1}) != S.render({"a": 2})


def test_g2_floats_are_rounded_to_fixed_places():
    assert S.rnd(1.23456789) == 1.23
    assert S.rnd(np.float64(-30.005001)) == -30.01


# ------------------------------------------------------------------ G1
def _player(tracked, season):
    return {"tracked": {m: {"x": 0, "n": 0} for m in S.METRICS} | tracked,
            "season": {"metrics": season}}


def test_g1_reports_tracked_above_season():
    players = {
        "1": _player({"T6": {"x": 14, "n": 45}}, {"T6": {"x": 8, "n": 87}}),       # x too big
        "2": _player({"T1": {"x": 0, "n": 4}}, {"T1": {"x": 0, "n": 3}}),          # n too big
        "3": _player({"T2": {"x": 2, "n": 5}}, {"T2": {"x": 10, "n": 30}}),        # consistent
        "4": _player({"T3": {"x": 2, "n": 5}}, {}),                                 # no season row
        "5": _player({"T4": {"x": 0, "n": 0}}, {"T4": {"x": 0, "n": 0}}),           # no tracked trials
    }
    g1 = S.g1_pairs(players)
    assert {(p["player"], p["metric"]) for p in g1["inconsistent_pairs"]} == {("1", "T6"), ("2", "T1")}
    assert g1["n_inconsistent"] == 2
    assert g1["pairs_without_season_row"] == [{"player": "4", "metric": "T3"}]
    assert g1["pairs_checked_against_season"] == 3


def test_g1_clean_input_reports_nothing():
    players = {"1": _player({"T1": {"x": 1, "n": 2}}, {"T1": {"x": 5, "n": 20}})}
    assert S.g1_pairs(players)["inconsistent_pairs"] == []


# ------------------------------------------------------------------ possession sanity
def test_sanity_flags_a_gap_over_two_percent():
    ok = S.possession_sanity({1: 50, 2: 50, 3: 50, 4: 50, 5: 51}, 50)
    assert ok["within_tolerance"] and ok["signed_gap"] == 1
    bad = S.possession_sanity({i: 52 for i in range(5)}, 50)
    assert not bad["within_tolerance"] and bad["gap"] == {"x": 10, "n": 250}


# ------------------------------------------------------------------ orientation gate
def test_orientation_gate_fails_on_bad_alignment():
    good = S.orientation_summary([0.0] * 50, 50)
    S.check_orientation(good)
    bad = S.orientation_summary([20.0] * 50, 50)
    with pytest.raises(SystemExit):
        S.check_orientation(bad)
    with pytest.raises(SystemExit):
        S.check_orientation(S.orientation_summary([], 10))


# ------------------------------------------------------------------ tracked T1-T6
def test_tracked_block_follows_the_study_definitions():
    shots = [{"_shooter": 1, "three": True}, {"_shooter": 1, "three": False}, {"_shooter": 2, "three": True}]
    drives = [
        {"_bh": 1, "direction": "left", "endType": "kickout", "category": "pick"},
        {"_bh": 1, "direction": "right", "endType": "shotNearBasket", "category": "iso"},
        {"_bh": 1, "direction": None, "endType": "kickout", "category": "pick"},
        {"_bh": 2, "direction": "left", "endType": "kickout", "category": "pick"},
    ]
    picks = [{"_bh": 1}, {"_bh": 1}, {"_bh": 2}]
    t = S.tracked_block(shots, drives, picks, 10, 1)
    assert t["T1"] == {"x": 1, "n": 2}
    assert t["T2"] == {"x": 1, "n": 2}      # the None-direction drive is out of the denominator
    assert t["T3"] == {"x": 2, "n": 3}
    assert t["T4"] == {"x": 1, "n": 3}
    assert t["T5"] == {"x": 2, "n": 3}
    assert t["T6"] == {"x": 2, "n": 10}


def test_t6_direct_counts_only_direct_picks_and_never_exceeds_t6():
    picks = [{"_bh": 1, "direct": True}, {"_bh": 1, "direct": False}, {"_bh": 1, "direct": True},
             {"_bh": 1, "direct": float("nan")}, {"_bh": 1}, {"_bh": 2, "direct": True}]
    t = S.tracked_block([], [], picks, 10, 1)
    assert t["T6"] == {"x": 5, "n": 10}
    assert t["T6_direct"] == {"x": 2, "n": 10}   # the non-direct, NaN and missing picks are excluded
    assert t["T6_direct"]["x"] <= t["T6"]["x"] and t["T6_direct"]["n"] == t["T6"]["n"]
    # a synthetic non-direct pick must not move the count
    t2 = S.tracked_block([], [], picks + [{"_bh": 1, "direct": False}], 10, 1)
    assert t2["T6_direct"] == t["T6_direct"] and t2["T6"]["x"] == t["T6"]["x"] + 1


# ------------------------------------------------------------------ season row selection
def test_season_uses_total_row_and_sums_alias_ids(tmp_path):
    agg = tmp_path / "data" / "aggregates"
    agg.mkdir(parents=True)
    rows = [
        {"player_id": 1, "team_id": 10, "team_name": "A", "games_played": 5, "attempts": 10},
        {"player_id": 1, "team_id": 11, "team_name": "B", "games_played": 6, "attempts": 20},
        {"player_id": 1, "team_id": None, "team_name": "total", "games_played": 11, "attempts": 30},
        {"player_id": 2, "team_id": 10, "team_name": "A", "games_played": 3, "attempts": 4},
        {"player_id": 3, "team_id": 10, "team_name": "A", "games_played": 2, "attempts": 5},
    ]
    for name in S.SEASON_FILES:
        pd.DataFrame(rows).to_csv(agg / f"acb_{name}aggregates_20252026.csv", index=False)
    season, info = S.load_season(tmp_path, {3: 2})  # id 3 is an alias of canonical 2
    assert S.sumcol(season["shots"][1], "attempts") == 30                 # total row, not 10 + 20 + 30
    assert S.sumcol(season["shots"][2], "attempts") == 9                  # 4 + 5 summed over alias ids
    assert S.sumcol(season["shots"][2], "games_played") == 5
    assert info["shots"]["players_using_total_row"] == 1
    assert info["shots"]["canonical_players_with_alias_rows_summed"] == 1


def test_season_without_total_and_several_rows_stops(tmp_path):
    agg = tmp_path / "data" / "aggregates"
    agg.mkdir(parents=True)
    rows = [{"player_id": 1, "team_id": 10, "team_name": "A", "games_played": 5},
            {"player_id": 1, "team_id": 11, "team_name": "B", "games_played": 6}]
    for name in S.SEASON_FILES:
        pd.DataFrame(rows).to_csv(agg / f"acb_{name}aggregates_20252026.csv", index=False)
    with pytest.raises(SystemExit):
        S.load_season(tmp_path, {})


# ------------------------------------------------------------------ zones
def test_zone_map_labels_follow_the_event_region_pairs():
    pts = [(-40.0 + 0.1 * i, 0.0, "ra") for i in range(20)] + [(-20.0 + 0.1 * i, 0.0, "far") for i in range(20)]
    bundles = {1: {"shots": [{"location": [x, y], "region": r} for x, y, r in pts]}}
    z = S.ZoneMap(bundles)
    lab = z.classify(np.array([-39.0, -19.0, -20.5]), np.array([0.0, 0.0, 0.0]))
    assert [z.vocab[i] for i in lab] == ["ra", "far", "far"]
    assert z.derivation["training_points"] == 40


# ------------------------------------------------------------------ tracking: attack frame, defender frames
def _tracking_fixture(tmp_path):
    frames = []
    for f in range(0, 41):
        frames.append({
            "frameIdx": f,
            "homePlayers": [{"xyz": [float(f), 1.0, 0.0], "playerId": 11, "isDetected": 1}],
            "awayPlayers": [{"xyz": [-float(f), -2.0, 0.0], "playerId": 21, "isDetected": 0}],
        })
    path = tmp_path / "9_tracking_data.jsonl.gz"
    with gzip.open(path, "wt", encoding="utf-8") as fh:
        for r in frames:
            fh.write(json.dumps(r) + "\n")

    def chance(i, off, de, a, b, usable=True, transition=False, poss="p"):
        return {"id": f"c{i}", "possessionId": poss, "offTeamId": off, "defTeamId": de, "startFrame": a - 1,
                "frontcourtFrame": a, "endFrame": b, "usable": usable, "transition": transition}
    bundle = {
        "possessions": [{"id": "pL", "leftHoop": True}, {"id": "pR", "leftHoop": False}],
        "chances": [
            chance(1, 1, 2, 5, 7, poss="pL"),
            chance(2, 2, 1, 15, 17, poss="pR"),
            chance(3, 2, 1, 25, 27, transition=True, poss="pR"),
            chance(4, 2, 1, 35, 37, usable=False, poss="pR"),
        ],
        "shots": [],
    }
    info = {"homeTeam": {"teamId": 1}, "awayTeam": {"teamId": 2}}
    return bundle, info


def test_defender_spot_uses_opponent_chance_frames_only(tmp_path):
    bundle, info = _tracking_fixture(tmp_path)
    res = S.tracking_pass(9, bundle, info, [1, 2], {}, tmp_path)
    off1, def1 = res["acc"][(1, "off")][11], res["acc"][(1, "def")][11]
    # team 1 attacks left in chance 1 (frames 5-7, no rotation): own-chance frames only
    assert off1[0] == [5.0, 6.0, 7.0]
    # team 1 defends in chance 2 (frames 15-17, opponent leftHoop False -> rotated by 180 degrees);
    # the transition chance (25-27) and the unusable chance (35-37) contribute nothing
    assert def1[0] == [-15.0, -16.0, -17.0] and def1[1] == [-1.0, -1.0, -1.0]
    assert set(off1[0]).isdisjoint(set(def1[0]))
    # team 2: its offence frames are the 15-17 chance, its defence the 5-7 chance
    assert res["acc"][(2, "off")][21][0] == [15.0, 16.0, 17.0]    # x = -f rotated back to +f
    assert res["acc"][(2, "def")][21][0] == [-5.0, -6.0, -7.0]


def test_defender_role_absent_when_team_not_requested(tmp_path):
    bundle, info = _tracking_fixture(tmp_path)
    res = S.tracking_pass(9, bundle, info, [1], {}, tmp_path)
    assert set(res["acc"]) == {(1, "off"), (1, "def")}
    assert len(res["acc"][(1, "def")][11][0]) == 3


def test_spot_block_spread_and_zero_frames():
    class Z:
        vocab = ["a", "b"]

        def classify(self, x, y):
            return (x > 0).astype(int)
    blk = S.spot_block([1.0, 2.0, 3.0, 4.0], [0.0, 0.0, 2.0, 2.0], [1, 1, 0, 1], Z())
    assert blk["frames"] == 4 and blk["detected_frames"] == 3
    assert blk["median_x"] == 2.5 and blk["p25_x"] == 1.75 and blk["p75_x"] == 3.25
    assert blk["cov_xx"] == 1.67 and blk["zones"] == {"b": {"x": 4, "n": 4}}
    assert S.find_bare_ratios(blk) == []
    assert S.spot_block([], [], [], Z()) == {"frames": 0, "detected_frames": 0, "zones": {}}


# ------------------------------------------------------------------ most common spot (density peak) and core region
def _two_spots(n=2000):
    """A player who alternates 50/50 between the right corner and the left wing, with small deterministic jitter."""
    rng = np.random.default_rng(7)
    a = np.array([-42.0, -21.0]) + rng.normal(0, 1.0, (n // 2, 2))
    b = np.array([-22.0, 14.0]) + rng.normal(0, 1.0, (n // 2, 2))
    pts = np.empty((n, 2))
    pts[0::2], pts[1::2] = a, b
    return pts[:, 0], pts[:, 1]


def _in_poly(x, y, poly):
    inside = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside


def test_peak_lands_on_a_real_spot_where_the_median_does_not():
    xs, ys = _two_spots()
    pk = S.density_peak(xs, ys)
    d_a = np.hypot(pk["peak_x"] + 42, pk["peak_y"] + 21)
    d_b = np.hypot(pk["peak_x"] + 22, pk["peak_y"] - 14)
    assert min(d_a, d_b) <= 1.5                       # on one of the two spots (2 ft bins)
    mx, my = np.median(xs), np.median(ys)
    assert min(np.hypot(mx + 42, my + 21), np.hypot(mx + 22, my - 14)) > 10   # the old median sits in between
    assert pk["peak_share"]["n"] == len(xs)
    assert 0.4 * len(xs) <= pk["peak_share"]["x"] <= 0.6 * len(xs)            # about half the frames are within 6 ft


def test_peak_ties_go_to_lowest_x_then_lowest_y():
    xs = np.array([-30.0] * 50 + [-20.0] * 50)       # two identical clusters, same y
    ys = np.zeros(100)
    pk = S.density_peak(xs, ys)
    assert pk["peak_x"] == -30.0 and pk["peak_y"] == 0.0
    pk = S.density_peak(np.full(100, -30.0), np.array([-10.0] * 50 + [10.0] * 50))
    assert pk["peak_y"] == -10.0


def test_core_region_of_a_tight_cluster_contains_its_peak():
    rng = np.random.default_rng(3)
    xs, ys = -30 + rng.normal(0, 1.5, 3000), 6 + rng.normal(0, 1.5, 3000)
    pk = S.density_peak(xs, ys)
    polys = pk["core_region"]
    assert len(polys) == 1 and 3 <= len(polys[0]) <= S.CORE_MAX_POINTS
    assert _in_poly(pk["peak_x"], pk["peak_y"], polys[0])
    assert not _in_poly(-10.0, -15.0, polys[0])       # and not a far point


def test_core_region_of_two_spots_has_two_parts_under_the_point_cap():
    pk = S.density_peak(*_two_spots())
    assert len(pk["core_region"]) == 2
    assert all(len(p) <= S.CORE_MAX_POINTS for p in pk["core_region"])
    assert any(_in_poly(-42.0, -21.0, p) for p in pk["core_region"])
    assert any(_in_poly(-22.0, 14.0, p) for p in pk["core_region"])


def test_density_peak_is_deterministic_and_passes_g3():
    xs, ys = _two_spots()
    a = S.render(S.density_peak(xs, ys))
    b = S.render(S.density_peak(xs.copy(), ys.copy()))
    assert a == b
    assert S.find_bare_ratios(S.density_peak(xs, ys)) == []


def test_spot_block_carries_peak_fields():
    class Z:
        vocab = ["a"]

        def classify(self, x, y):
            return np.zeros(len(x), dtype=int)
    xs, ys = _two_spots(200)
    blk = S.spot_block(list(xs), list(ys), [1] * 200, Z())
    for k in ("median_x", "median_y", "cov_xx", "peak_x", "peak_y", "peak_share", "core_region"):
        assert k in blk
    assert S.find_bare_ratios(blk) == []


# ------------------------------------------------------------------ real data
@pytest.fixture(scope="module")
def run_all(tmp_path_factory):
    out = tmp_path_factory.mktemp("scouting_out")
    assert S.main(["--out-dir", str(out)]) == 0
    return out


def _load(out, team):
    return json.loads((out / f"scouting_{team}.json").read_text())


@needs_data
def test_real_meta_counts_match_the_scope(run_all):
    expect = {1322: (159, 160, 148), 1331: (160, 159, 151), 1328: (145, 149, 154)}
    for team, (off, de, usable) in expect.items():
        m = _load(run_all, team)["meta"]
        assert (m["offensive_possessions"], m["defensive_possessions"], m["usable_halfcourt_chances"]) == (off, de, usable)
        assert len(m["tracked_game_ids"]) == 2


@needs_data
def test_real_t6_direct_never_exceeds_t6(run_all):
    for team in S.TEAMS:
        for pid, p in _load(run_all, team)["offense"]["players"].items():
            t = p["tracked"]
            assert t["T6_direct"]["x"] <= t["T6"]["x"] and t["T6_direct"]["n"] == t["T6"]["n"], pid
            m = (p.get("season") or {}).get("metrics", {})
            if "T6" in m:
                assert m["T6_direct"] == m["T6"], pid   # season side unchanged from T6's


@needs_data
def test_real_g3_no_bare_ratios(run_all):
    for team in S.TEAMS:
        assert S.find_bare_ratios(_load(run_all, team)) == []


@needs_data
def test_real_g1_list_matches_recomputation(run_all):
    for team in S.TEAMS:
        doc = _load(run_all, team)
        listed = {(p["player"], p["metric"]) for p in doc["gates"]["G1"]["inconsistent_pairs"]}
        recomputed = set()
        for pid, p in doc["offense"]["players"].items():
            for m in S.METRICS:
                t, s = p["tracked"][m], p["season"].get("metrics", {}).get(m)
                if t["n"] >= 1 and s is not None and (s["x"] < t["x"] or s["n"] < t["n"]):
                    recomputed.add((pid, m))
        assert listed == recomputed


@needs_data
def test_real_possession_sanity_matches_players(run_all):
    for team in S.TEAMS:
        doc = _load(run_all, team)
        pl = doc["offense"]["players"]
        total = sum(p["possessions"]["offense"] for p in pl.values())
        s = doc["gates"]["possession_sanity"]["offense"]
        assert s["sum_player_possessions"] == total
        assert s["signed_gap"] == total - 5 * doc["meta"]["offensive_possessions"]
        dtotal = sum(p["possessions"] for p in doc["defense"]["players"].values())
        assert doc["gates"]["possession_sanity"]["defense"]["sum_player_possessions"] == dtotal


@needs_data
def test_real_spots_are_in_the_attack_half_and_defender_frames_are_bounded(run_all):
    for team in S.TEAMS:
        doc = _load(run_all, team)
        for p in doc["offense"]["players"].values():
            sp = p["usual_spot"]
            if sp["frames"] > 500:
                assert -47 < sp["median_x"] < -10  # attacked basket is at negative x
                assert sp["p25_x"] <= sp["median_x"] <= sp["p75_x"]
                assert all(z["n"] == sp["frames"] for z in sp["zones"].values())
                assert sum(z["x"] for z in sp["zones"].values()) == sp["frames"]
        for p in doc["defense"]["players"].values():
            sp = p["spot"]
            if sp["frames"] > 500:
                assert -47 < sp["median_x"] < -10  # defended basket is at negative x too
        # frames: at most 5 players per frame of each role
        games = doc["meta"]["tracked_game_ids"]
        own, opp = set(), set()
        for g in games:
            b = S.event_bundle(SOURCE_DIR, g)
            for c in b["chances"]:
                if not c["usable"] or c["transition"]:
                    continue
                start = c["frontcourtFrame"] if c["frontcourtFrame"] is not None else c["startFrame"]
                fr = {(g, f) for f in range(int(start), int(c["endFrame"]) + 1)}
                (own if c["offTeamId"] == doc["meta"]["team_id"] else opp).update(fr)
        off_frames = sum(p["usual_spot"]["frames"] for p in doc["offense"]["players"].values())
        def_frames = sum(p["spot"]["frames"] for p in doc["defense"]["players"].values())
        assert 0 < off_frames <= 5 * len(own)
        assert 0 < def_frames <= 5 * len(opp)


@needs_data
def test_real_orientation_gate_passed(run_all):
    for team in S.TEAMS:
        o = _load(run_all, team)["gates"]["orientation"]
        assert o["shots_over_3ft_off"]["x"] == 0 and o["shots_over_3ft_off"]["n"] > 100


@needs_data
def test_real_g2_second_run_is_byte_identical(run_all, tmp_path):
    assert S.main(["--teams", "1328", "--out-dir", str(tmp_path)]) == 0
    first = (run_all / "scouting_1328.json").read_bytes()
    second = (tmp_path / "scouting_1328.json").read_bytes()
    assert first == second


def test_g3_coordinate_lists_allow_floats_but_nothing_else():
    assert S.find_bare_ratios({"core_region": [[[-30.5, 2.25], [-29.0, 3.0], [-28.0, 1.0]]]}) == []
    assert S.find_bare_ratios({"core_region": [[{"share": 0.5}]]})       # a dict hidden in the coordinates fires
    assert S.find_bare_ratios({"other": [[-30.5, 2.25]]})                # floats in any other list still fire
