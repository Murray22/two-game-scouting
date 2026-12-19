"""Tests for scripts/layers.py and scripts/replay_pack.py (LAYERS_PLAN.md, stage L1). Every gate has a case where it must fire.

Synthetic cases run anywhere. The real-data block needs the acquired dataset and runs scripts/layers.py once for all three
teams (a few minutes: one pass over the four tracking files), plus a second run for one team (byte-identical reruns).

The expected counts are copied from research/p_layers_precheck_output.txt (script research/p_layers_precheck.py); one test
re-reads that file and checks the constants below equal it, so a typo here cannot pass.
"""
from __future__ import annotations

import ast
import base64
import json
import re
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))
import layers as L  # noqa: E402
import replay_pack as RP  # noqa: E402
import scouting as S  # noqa: E402
from basketball_shot_trace.config import SOURCE_DIR, TRACKING_DIR  # noqa: E402

HAVE_DATA = SOURCE_DIR.exists() and TRACKING_DIR.exists() and any(TRACKING_DIR.glob("*.jsonl.gz"))
needs_data = pytest.mark.skipif(not HAVE_DATA, reason="run scripts/acquire_data.py first")

PRECHECK = ROOT / "research" / "p_layers_precheck_output.txt"

# Copied from research/p_layers_precheck_output.txt ("events" = every event of the team's offence; "with location" = the
# precheck's own location fields: shots/picks/drives `location`, passes `passerLoc`, plus drives_endLoc and passes_endFrame).
EXPECTED = {
    1328: {"events": {"shots": 130, "drives": 78, "passes": 523, "assists": 66, "picks": 147, "chances": 184},
           "with_location": {"shots": 127, "drives": 78, "drives_endLoc": 78, "passes": 518, "passes_endFrame": 514, "picks": 147},
           "top": {"shots": [(15347, 19), (32336, 16), (59156, 15)], "drives": [(15347, 18), (32336, 15), (59295, 13)],
                   "passes": [(35402, 55), (59295, 51), (59156, 50)], "picks": [(59295, 31), (32336, 27), (15347, 22)]}},
    1322: {"events": {"shots": 143, "drives": 65, "passes": 406, "assists": 74, "picks": 156, "chances": 204},
           "with_location": {"shots": 140, "drives": 65, "drives_endLoc": 65, "passes": 388, "passes_endFrame": 399, "picks": 156},
           "top": {"shots": [(58474, 31), (28410, 23), (59107, 14)], "drives": [(58474, 27), (59104, 17), (28410, 11)],
                   "passes": [(59104, 72), (58474, 70), (28410, 48)], "picks": [(58474, 73), (59104, 52), (28410, 15)]}},
    1331: {"events": {"shots": 142, "drives": 63, "passes": 488, "assists": 80, "picks": 134, "chances": 210},
           "with_location": {"shots": 140, "drives": 63, "drives_endLoc": 63, "passes": 484, "passes_endFrame": 481, "picks": 134},
           "top": {"shots": [(59205, 25), (35222, 21), (31739, 19)], "drives": [(35222, 15), (31739, 14), (59205, 13)],
                   "passes": [(59207, 94), (31739, 91), (35222, 61)], "picks": [(31739, 50), (59207, 45), (59208, 12)]}},
}
GAMES = {1328: [114086, 188630], 1322: [114234, 191313], 1331: [114234, 191313]}
ALL_GAMES = sorted({g for gs in GAMES.values() for g in gs})
COURT_X, COURT_Y = 47.5, 25.5  # feet, full court (a 91.86 x 49.21 ft FIBA court plus a margin for tracking noise)


def parse_precheck(text: str) -> dict:
    out = {}
    for blk in re.split(r"(?m)^== ", text)[1:]:
        tid = int(re.search(r"\((\d+)\)", blk.splitlines()[0]).group(1))
        out[tid] = {"events": ast.literal_eval(re.search(r"events: (\{.*\})", blk).group(1)),
                    "with_location": ast.literal_eval(re.search(r"with location: (\{.*\})", blk).group(1)),
                    "top": {tab: ast.literal_eval(re.search(rf"top {tab}: (.*)", blk).group(1))
                            for tab in ("shots", "drives", "passes", "picks")}}
    return out


def test_expected_counts_equal_the_precheck_output_file():
    got = parse_precheck(PRECHECK.read_text())
    assert set(got) == set(EXPECTED)
    for tid, exp in EXPECTED.items():
        for k in ("events", "with_location"):
            for name, v in exp[k].items():
                assert got[tid][k][name] == v, (tid, k, name)
        assert got[tid]["top"] == exp["top"], tid


def test_the_parser_notices_a_changed_count():
    changed = PRECHECK.read_text().replace("'shots': 130", "'shots': 131", 1)
    assert parse_precheck(changed)[1328]["events"]["shots"] == 131 != EXPECTED[1328]["events"]["shots"]


# ------------------------------------------------------------------ orientation rule is reused, never re-derived
def test_orientation_rule_is_scouting_py_s():
    assert L.normalise is S.normalise
    assert L.normalise(10.0, -3.0, True) == (10.0, -3.0)
    assert L.normalise(10.0, -3.0, False) == (-10.0, 3.0)  # a 180 degree rotation, not a mirror


# ------------------------------------------------------------------ receivers placed from tracking
def _frame(home=(), away=()):
    mk = lambda ps: [{"playerId": i, "xyz": [x, y, 0.0], "isDetected": True} for i, x, y in ps]  # noqa: E731
    return {"frameIdx": 7, "homePlayers": mk(home), "awayPlayers": mk(away)}


def test_receiver_is_placed_in_the_attack_frame():
    fr = _frame(home=[(1, 20.0, 5.0)], away=[(2, -10.0, 3.0)])
    assert L.place_receiver(fr, 1, True, {}) == ([20.0, 5.0], None)
    assert L.place_receiver(fr, 1, False, {}) == ([-20.0, -5.0], None)
    assert L.place_receiver(fr, 2, True, {}) == ([-10.0, 3.0], None)


def test_receiver_uses_canonical_ids():
    fr = _frame(home=[(901, 20.0, 5.0)])
    assert L.place_receiver(fr, 1, True, {901: 1})[0] == [20.0, 5.0]


@pytest.mark.parametrize("frame,rid,reason", [
    (None, 1, "frame_not_in_tracking"),
    (_frame(home=[(1, 0.0, 0.0)]), 2, "receiver_not_in_frame"),
    (_frame(home=[(1, 0.0, 0.0)]), None, "no_receiver_id"),
    (_frame(), 1, "receiver_not_in_frame"),
])
def test_receiver_not_found_says_why(frame, rid, reason):
    assert L.place_receiver(frame, rid, True, {}) == (None, reason)


# ------------------------------------------------------------------ chance points come from events
def test_chance_points_count_made_shots_and_free_throws_only():
    shots = [{"chanceId": "c1", "offTeamId": 5, "outcome": True, "three": True},
             {"chanceId": "c1", "offTeamId": 5, "outcome": True, "three": False},
             {"chanceId": "c1", "offTeamId": 5, "outcome": False, "three": True},
             {"chanceId": "c2", "offTeamId": 5, "outcome": True, "three": False}]
    fts = [{"chanceId": "c1", "offTeamId": 5, "outcome": True}, {"chanceId": "c1", "offTeamId": 5, "outcome": False},
           {"chanceId": "c2", "offTeamId": 9, "outcome": True}]
    assert L.chance_points(shots, fts) == {"c1": {5: 6}, "c2": {5: 2, 9: 1}}


# ------------------------------------------------------------------ assists: the pass that set a shot up
def _pass(i, passer, end, receiver=9, poss="p1", opp=True, complete=True):
    return {"id": i, "passerId": passer, "receiverId": receiver, "endFrame": end, "possessionId": poss, "assistOpp": opp,
            "complete": complete}


def _shot(**kw):
    return dict({"id": "s", "passerId": 7, "shooterId": 9, "possessionId": "p1", "startFrame": 160, "assistOpp": True, "assisted": True,
                 "outcome": True}, **kw)


def test_selfpass_is_a_pass_to_oneself():
    assert L.is_self_pass({"passerId": 4, "receiverId": 4}) and not L.is_self_pass({"passerId": 4, "receiverId": 5})
    assert not L.is_self_pass({"passerId": 4, "receiverId": None})


def test_assist_link_picks_the_latest_pass_to_the_shooter_within_five_seconds():
    passes = [_pass("a", 7, 100), _pass("b", 7, 140), _pass("c", 7, 150, receiver=4), _pass("d", 7, 200), _pass("e", 7, 155, poss="p2")]
    out = L.link_assists(passes, [_shot()])
    assert out["links"] == {"b": {"shot": "s", "made": True, "assisted": True, "passerAgrees": True}} and out["notes"] == []


def test_assist_link_skips_a_self_pass_114234_2_38():
    """shot-114234-2-38: the provider's assistOpp pass is the shooter's own self-pass; the real pass (59206 -> 23482) has assistOpp False."""
    passes = [_pass("p122", 59206, 32180, receiver=23482, opp=False), _pass("p123", 23482, 32220, receiver=23482, opp=True)]
    out = L.link_assists(passes, [_shot(id="s38", passerId=59206, shooterId=23482, startFrame=32225)])
    assert list(out["links"]) == ["p122"] and out["links"]["p122"]["passerAgrees"] is True and out["notes"] == []


def test_assist_link_when_the_shot_names_the_shooter_as_passer_191313_2_61():
    """shot-191313-2-61: the shot row names the shooter as its own passer; the real passer is the latest non-self pass before it."""
    passes = [_pass("p200", 31739, 1000, receiver=59204, opp=False), _pass("p201", 59204, 1100, receiver=59204, opp=True)]
    out = L.link_assists(passes, [_shot(id="s61", passerId=59204, shooterId=59204, startFrame=1110, assisted=False, outcome=False)])
    assert list(out["links"]) == ["p200"]
    assert [n["reason"] for n in out["notes"]] == ["shot_names_shooter"]


def test_assist_link_restricts_to_the_passer_the_shot_names():
    passes = [_pass("b", 7, 120), _pass("a", 8, 150)]
    assert list(L.link_assists(passes, [_shot()])["links"]) == ["b"]


def test_provider_assisted_shot_without_assistopp_is_linked():
    """The shooter held the ball over 3 s (assistOpp False) but the provider credits the pass."""
    out = L.link_assists([_pass("a", 7, 100, opp=False)], [_shot(startFrame=190, assistOpp=False)])
    assert list(out["links"]) == ["a"]


def test_put_back_is_not_linked_to_a_pass_long_before_114234_2_53():
    out = L.link_assists([_pass("a", 7, 100)], [_shot(startFrame=100 + 25 * 25, assistOpp=False)])
    assert out["links"] == {} and [n["reason"] for n in out["notes"]] == ["assisted_without_pass"]
    out = L.link_assists([_pass("a", 7, 100)], [_shot(startFrame=100 + 25 * 25, assistOpp=True, assisted=False)])
    assert [n["reason"] for n in out["notes"]] == ["assistOpp_without_pass"]


def test_a_pass_is_claimed_by_one_shot_only():
    out = L.link_assists([_pass("a", 7, 100)], [_shot(id="s1"), _shot(id="s2", startFrame=170)])
    assert out["links"]["a"]["shot"] == "s1" and [n["shot"] for n in out["notes"]] == ["s2"]


def test_incomplete_passes_never_link():
    out = L.link_assists([_pass("a", 7, 100, complete=False)], [_shot()])
    assert out["links"] == {}


# ------------------------------------------------------------------ orientation per event table
def test_left_for_turns_for_the_team_that_does_not_own_the_possession():
    poss = {"offTeamId": 1, "leftHoop": True}
    assert L.left_for(1, poss) is True and L.left_for(2, poss) is False
    assert L.left_for(2, {"offTeamId": 1, "leftHoop": False}) is True


def test_mixed_team_pass_receiver_is_turned_with_its_own_team():
    fr = _frame(home=[(1, 32.0, -3.1)])
    poss = {"offTeamId": 1, "leftHoop": True}
    assert L.place_receiver(fr, 1, L.left_for(2, poss), {})[0] == [-32.0, 3.1]   # the passing team attacks the other way
    assert L.place_receiver(fr, 1, L.left_for(1, poss), {})[0] == [32.0, -3.1]


def test_page_loc_mirrors_y_only_for_the_tables_the_provider_mirrors():
    assert L.page_loc("picks", [-20.0, 5.0], True) == [-20.0, -5.0]
    assert L.page_loc("picks", [-20.0, 5.0], False) == [-20.0, 5.0]
    assert L.page_loc("handoffs", [-20.0, 5.0], True) == [-20.0, -5.0]
    assert L.page_loc("off_ball_screens", [-20.0, 5.0], True) == [-20.0, -5.0]
    for t in ("shots", "drives", "passes", "touches", "turnovers", "isolations", "posts"):
        assert L.page_loc(t, [-20.0, 5.0], True) == [-20.0, 5.0]
    assert L.page_loc("picks", None, True) is None


def test_orientation_gate_fires_on_a_mirrored_pick_table():
    mirrored = {("picks", "location", "left"): [{"shipped": 13.0, "alt": 3.0}] * 20}
    assert L.orientation_problems(mirrored)
    right = {("picks", "location", "left"): [{"shipped": 3.0, "alt": 13.0}] * 20}
    assert L.orientation_problems(right) == []


def test_orientation_gate_fires_on_an_exact_table_that_is_off():
    assert L.orientation_problems({("shots", "location", "right"): [{"shipped": 5.0, "alt": 5.0}] * 20})
    assert L.orientation_problems({("shots", "location", "right"): [{"shipped": 0.0, "alt": 15.0}] * 20}) == []
    assert L.orientation_problems({("shots", "location", "right"): [{"shipped": 0.0, "alt": 15.0}] * 19 + [{"shipped": 9.0, "alt": 1.0}]}) == []
    many = [{"shipped": 0.0, "alt": 15.0}] * 15 + [{"shipped": 9.0, "alt": 1.0}] * 5
    assert L.orientation_problems({("shots", "location", "right"): many})  # 75 percent within 3 ft: under the 95 percent gate


# ------------------------------------------------------------------ court and size gates
def test_on_court_gate_fires_off_the_court():
    assert L.off_court([{"id": "a", "loc": [-40.0, 3.0]}, {"id": "b", "loc": None}]) == []
    assert L.off_court([{"id": "a", "loc": [-60.0, 3.0]}]) == ["a"]
    assert L.off_court([{"id": "a", "loc": [-40.0, 3.0], "end": [0.0, 30.0]}]) == ["a"]


def test_on_court_gate_gives_only_an_inbounds_pass_the_out_of_bounds_margin():
    assert L.off_court([{"id": "a", "loc": [50.0, 3.0], "inbounds": True}]) == []
    assert L.off_court([{"id": "a", "loc": [50.0, 3.0], "inbounds": False}]) == ["a"]
    assert L.off_court([{"id": "a", "loc": [52.0, 3.0], "inbounds": True}]) == ["a"]


def test_size_gate_stops_over_the_limit():
    L.check_size(59 * 1024 * 1024)
    with pytest.raises(L.SizeStop):
        L.check_size(61 * 1024 * 1024)


# ------------------------------------------------------------------ replay packing (port of GameVibe build_game.py)
def _live(idx, home_ids=(1, 2, 3, 4, 5), away_ids=(6, 7, 8, 9, 10), x0=0.0):
    mk = lambda ids, off: [{"playerId": i, "xyz": [x0 + i + off, -i, 0.0], "isDetected": i != 3} for i in ids]  # noqa: E731
    return {"frameIdx": idx, "period": 1, "gameClock": 600.0 - idx / 25, "shotClock": 24.0,
            "homePlayers": mk(home_ids, 0.0), "awayPlayers": mk(away_ids, 0.5),
            "ball": {"xyz": [1.0, 2.0, 3.0], "isDetected": 1.0}}


def test_pack_period_round_trips():
    frames = [_live(0), _live(3), _live(6)]
    packed = RP.pack_period(frames, {})
    raw = base64.b64decode(packed["b64"])
    n = packed["n"]
    assert n == 3 and packed["stride"] == 27 and abs(packed["fps"] - 25 / 3) < 1e-9
    assert list(struct.unpack(f"<{n}i", raw[:4 * n])) == [0, 3, 6]
    row = struct.unpack("<27h", raw[4 * n:4 * n + 54])
    assert row[0] == round(frames[0]["gameClock"] * 10)
    mask = row[3]
    assert mask & (1 << 2) == 0 and mask & (1 << 0) and mask & (1 << 10)  # player 3 not detected, ball seen
    assert row[4:6] == (10, -10)  # first home player (id 1): x*10, y*10


def test_pack_period_refuses_a_frame_that_is_not_five_a_side():
    with pytest.raises(RP.GateFailure):
        RP.pack_period([_live(0, home_ids=(1, 2, 3, 4))], {})


def _poss(i, pts, **kw):
    return dict({"id": i, "period": 1, "startFrame": 0, "endFrame": 100, "offTeamId": 1, "startType": "JMP", "outcome": "FGM",
                 "startGameClock": 600.0, "endGameClock": 590.0, "ptsScored": pts, "leftHoop": True}, **kw)


def test_g7_passes_when_points_and_membership_agree():
    ev = {"possessions": [_poss("p1", 2)],
          "shots": [{"id": "s", "possessionId": "p1", "chanceId": "c", "outcome": True, "three": False, "offTeamId": 1,
                     "startFrame": 50, "startGameClock": 595.0, "period": 1}],
          "free_throws": []}
    rep = RP.check_g7(ev)
    assert rep["points_disagree"] == [] and rep["events_without_possession"] == []


def test_g7_fires_when_points_disagree():
    ev = {"possessions": [_poss("p1", 3)],
          "shots": [{"id": "s", "possessionId": "p1", "chanceId": "c", "outcome": True, "three": False, "offTeamId": 1,
                     "startFrame": 50, "startGameClock": 595.0, "period": 1}],
          "free_throws": []}
    with pytest.raises(RP.GateFailure, match="G7"):
        RP.check_g7(ev)


def test_g7_fires_on_an_orphan_event():
    ev = {"possessions": [_poss("p1", 0)],
          "shots": [{"id": "s", "possessionId": "nope", "chanceId": "c", "outcome": False, "three": False, "offTeamId": 1,
                     "startFrame": 50, "startGameClock": 595.0, "period": 1}],
          "free_throws": []}
    with pytest.raises(RP.GateFailure, match="G7"):
        RP.check_g7(ev)


def test_clip_runs_to_the_last_event_plus_the_tail():
    ev = {"possessions": [_poss("p1", 0, endFrame=100)],
          "shots": [{"id": "s", "possessionId": "p1", "chanceId": "c", "outcome": False, "three": False, "offTeamId": 1,
                     "startFrame": 140, "startGameClock": 595.0, "period": 1}],
          "free_throws": []}
    clip = RP.possession_clips(ev, home_id=1)[0]
    assert clip["f0"] == 0 and clip["f1"] == 140 + RP.CLIP_TAIL_FRAMES and RP.CLIP_TAIL_FRAMES == 38


def test_clip_coverage_gate_fires_on_a_possession_without_frames():
    clips = [{"id": "p1", "f0": 0, "f1": 30, "period": 1}, {"id": "p2", "f0": 500, "f1": 530, "period": 1}]
    kept = {1: [0, 3, 6, 9, 12, 15, 18, 21, 24, 27, 30]}
    assert RP.uncovered_clips(clips, kept) == ["p2"]
    assert RP.uncovered_clips(clips[:1], kept) == []


# ------------------------------------------------------------------ real data
@pytest.fixture(scope="module")
def run(tmp_path_factory):
    out = tmp_path_factory.mktemp("layers_a")
    L.main(["--out-dir", str(out)])
    return out


def _doc(run, tid):
    return json.loads((run / f"layers_{tid}.json").read_text())


def _source(g):
    return json.loads((SOURCE_DIR / "data" / "matches" / str(g) / f"{g}_dynamic_events.json").read_text())


@needs_data
@pytest.mark.parametrize("tid", sorted(EXPECTED))
def test_layer_counts_equal_the_precheck(run, tid):
    doc, exp = _doc(run, tid), EXPECTED[tid]
    ev = doc["events"]
    located = lambda rows: sum(1 for r in rows if r["loc"])  # noqa: E731
    assert len(ev["shots"]) == exp["events"]["shots"]
    assert located(ev["shots"]) == exp["with_location"]["shots"]
    assert len(ev["drives"]) == exp["events"]["drives"]
    assert located(ev["drives"]) == exp["with_location"]["drives"]
    assert sum(1 for r in ev["drives"] if r["end"]) == exp["with_location"]["drives_endLoc"]
    assert len(ev["passes"]) == exp["events"]["passes"]
    assert located(ev["passes"]) == exp["with_location"]["passes"]
    assert sum(1 for r in ev["passes"] if r["endFrame"] is not None) == exp["with_location"]["passes_endFrame"]
    assert sum(1 for r in ev["passes"] if r["assistOpp"]) == exp["events"]["assists"]
    assert len(ev["picks"]) == exp["events"]["picks"]
    assert located(ev["picks"]) == exp["with_location"]["picks"]
    assert len(doc["chances"]) == exp["events"]["chances"]


@needs_data
@pytest.mark.parametrize("tid", sorted(EXPECTED))
def test_per_player_counts_match_the_precheck_leaders(run, tid):
    doc, exp = _doc(run, tid), EXPECTED[tid]
    for layer in ("shots", "drives", "passes", "picks"):
        # the pre-check counted every pass; the page's pass list leaves self-passes out (players[id].self_passes holds them)
        n = lambda v: len(v[layer]) + (len(v["self_passes"]) if layer == "passes" else 0)  # noqa: E731
        got = sorted(((int(p), n(v)) for p, v in doc["players"].items()), key=lambda t: (-t[1], t[0]))[:3]
        assert [c for _, c in got] == [c for _, c in exp["top"][layer]], (tid, layer, got)
        assert {p for p, _ in got if p} >= {p for p, c in exp["top"][layer] if c > exp["top"][layer][-1][1]}
    for layer in ("shots", "drives", "picks"):  # every event belongs to one player's list (picks: its handler)
        assert sum(len(v[layer]) for v in doc["players"].values()) == len(doc["events"][layer])
    assert sum(len(v["passes"]) for v in doc["players"].values()) == sum(1 for r in doc["events"]["passes"] if not r["selfPass"])
    assert sum(len(v["self_passes"]) for v in doc["players"].values()) == sum(1 for r in doc["events"]["passes"] if r["selfPass"])


@needs_data
@pytest.mark.parametrize("tid", sorted(EXPECTED))
def test_every_located_event_lies_on_the_court(run, tid):
    doc = _doc(run, tid)
    assert L.off_court(doc["events"]["shots"] + doc["events"]["drives"] + doc["events"]["passes"] + doc["events"]["picks"]) == []
    for r in doc["events"]["passes"]:
        if r["recv"]:
            assert abs(r["recv"][0]) <= COURT_X and abs(r["recv"][1]) <= COURT_Y, r["id"]


@needs_data
@pytest.mark.parametrize("tid", sorted(EXPECTED))
def test_drive_arrows_start_at_location_and_end_at_endloc(run, tid):
    doc = _doc(run, tid)
    src = {d["id"]: d for g in GAMES[tid] for d in _source(g)["drives"]}
    assert len(doc["events"]["drives"]) == EXPECTED[tid]["events"]["drives"]
    for r in doc["events"]["drives"]:
        s = src[r["id"]]
        assert r["loc"] == [round(s["location"][0], 2), round(s["location"][1], 2)]
        assert r["end"] == [round(s["endLoc"][0], 2), round(s["endLoc"][1], 2)]
        assert r["endType"] == s["endType"]


@needs_data
@pytest.mark.parametrize("tid", sorted(EXPECTED))
def test_unplaced_receivers_are_recorded_with_a_reason(run, tid):
    doc = _doc(run, tid)
    passes = doc["events"]["passes"]
    placed = sum(1 for r in passes if r["recv"])
    missing = doc["receivers_not_placed"]
    assert placed + len(missing) == len(passes)
    assert {m["id"] for m in missing} == {r["id"] for r in passes if not r["recv"]}
    assert all(m["reason"] in L.RECEIVER_REASONS for m in missing)
    assert sum(1 for m in missing if m["reason"] == "no_end_frame") == len(passes) - EXPECTED[tid]["with_location"]["passes_endFrame"]


@needs_data
@pytest.mark.parametrize("tid", sorted(EXPECTED))
def test_tracked_receivers_agree_with_the_event_receiver_location(run, tid):
    """receiverLoc is the receiver's position at release (data dictionary): the tracked receiver at the pass's start frame must equal it."""
    gate = _doc(run, tid)["gates"]["receiver_at_release_vs_event_location"]
    assert gate["compared"] > 300
    assert gate["over_3ft"] == 0 and gate["max_ft"] <= 3.0


@needs_data
@pytest.mark.parametrize("tid", sorted(EXPECTED))
def test_assist_is_the_providers_flag_and_the_link_is_the_pass_that_set_the_shot_up(run, tid):
    doc = _doc(run, tid)
    CANON = S.load_aliases(SOURCE_DIR)[0]
    src = {s["id"]: s for g in GAMES[tid] for s in _source(g)["shots"]}
    linked = [r for r in doc["events"]["passes"] if r["shot"]]
    assert len({r["shot"] for r in linked}) == len(linked)
    for r in linked:
        s = src[r["shot"]]
        assert r["assist"] == (s["assisted"] is True)
        assert r["shotMade"] == (s["outcome"] is True) and r["scoredOffPass"] == r["shotMade"]
        assert not r["selfPass"] and r["complete"] and r["receiver"] == CANON.get(s["shooterId"], s["shooterId"])
    assert not any(r["assist"] for r in doc["events"]["passes"] if not r["shot"])
    noted = {n["shot"] for n in doc["assist_link_notes"]}
    unlinked_assisted = {i for i, s in src.items() if s["offTeamId"] == tid and s["assisted"] and i not in {r["shot"] for r in linked}}
    assert unlinked_assisted <= noted


@needs_data
def test_assist_links_of_the_cases_the_review_found(run):
    pass_of = {}
    for tid in EXPECTED:
        for r in _doc(run, tid)["events"]["passes"]:
            if r["shot"]:
                pass_of[r["shot"]] = r
    assert pass_of["shot-114234-2-38"]["id"] == "pass-114234-2-122" and pass_of["shot-114234-2-38"]["assist"] is True
    assert pass_of["shot-191313-2-61"]["id"] == "pass-191313-2-200" and pass_of["shot-191313-2-61"]["assist"] is False
    assert pass_of["shot-191313-2-61"]["player"] == 31739
    for sid in ("shot-114086-2-58", "shot-114086-3-73", "shot-114234-4-125", "shot-114234-2-52", "shot-114234-3-93", "shot-114234-3-101",
                "shot-114234-4-140"):
        assert sid in pass_of and pass_of[sid]["assist"] is True, sid
    for sid in ("shot-114234-2-53", "shot-114234-3-84"):   # put-backs: provider-assisted, no pass within 5 s
        assert sid not in pass_of
    notes = {n["shot"]: n["reason"] for tid in EXPECTED for n in _doc(run, tid)["assist_link_notes"]}
    assert notes["shot-114234-2-53"] == "assisted_without_pass" and notes["shot-191313-2-61"] == "shot_names_shooter"
    assert not any(r["selfPass"] for r in pass_of.values())


@needs_data
@pytest.mark.parametrize("tid", sorted(EXPECTED))
def test_self_passes_are_flagged_and_kept_out_of_the_pass_counts(run, tid):
    doc = _doc(run, tid)
    passes = doc["events"]["passes"]
    selfs = [r for r in passes if r["selfPass"]]
    assert selfs and all(r["player"] == r["receiver"] for r in selfs)
    assert all(not r["selfPass"] for r in passes if r["player"] != r["receiver"])
    c = doc["meta"]["counts"]["passes"]
    assert c["events"] == len(passes) and c["self_passes"] == len(selfs) and c["non_self"] == len(passes) - len(selfs)
    assert c["non_self_located"] == sum(1 for r in passes if not r["selfPass"] and r["loc"])


def _tracked_at(g, frames):
    """Independent read of the raw tracking: {frame: {raw player id: (x, y)}} for live frames."""
    out = {}
    for i, f in RP.iter_lines(TRACKING_DIR / f"{g}_tracking_data.jsonl.gz", set(frames)):
        if i in frames and f.get("homePlayers"):
            out[i] = {p["playerId"]: (float(p["xyz"][0]), float(p["xyz"][1])) for p in f["homePlayers"] + f["awayPlayers"]}
    return out


@needs_data
@pytest.mark.parametrize("tid", sorted(EXPECTED))
def test_pick_map_stands_where_the_tracked_players_stand(run, tid):
    """The review's check: pick location vs the midpoint of the tracked handler and screener at the pick frame, per leftHoop group."""
    doc = _doc(run, tid)
    canon = S.load_aliases(SOURCE_DIR)[0]
    raw_of = {}
    for g in GAMES[tid]:
        for k in _source(g)["picks"]:
            raw_of[k["id"]] = k
    dist = {True: [], False: []}
    for g in GAMES[tid]:
        src = _source(g)
        left = {p["id"]: bool(p["leftHoop"]) for p in src["possessions"]}
        at = _tracked_at(g, {k["frame"] for k in src["picks"]})
        for r in doc["events"]["picks"]:
            if r["game"] != g:
                continue
            k = raw_of[r["id"]]
            fr = at.get(k["frame"], {})
            if k["ballhandlerId"] not in fr or k["screenerId"] not in fr:
                continue
            lh = left[k["possessionId"]]
            pts = [S.normalise(*fr[k[f]], lh) for f in ("ballhandlerId", "screenerId")]
            mid = ((pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2)
            dist[lh].append(((r["loc"][0] - mid[0]) ** 2 + (r["loc"][1] - mid[1]) ** 2) ** 0.5)
    for lh, v in dist.items():
        assert len(v) > 40
        assert sorted(v)[len(v) // 2] < 6.0, (tid, lh, sorted(v)[len(v) // 2])  # shipped wrong: 11.7 to 14.8 ft; right: 2.8 to 3.3 ft


@needs_data
def test_every_located_table_is_in_the_frame_the_gate_says(run):
    seen = set()
    for g in ALL_GAMES:
        gate = json.loads((run / "replay" / str(g) / "game.json").read_text())["gates"]["orientation_by_table"]
        assert gate["problems"] == []
        for key, v in gate["groups"].items():
            seen.add(key.split("|")[0].split(".")[0])
            if v["table"] in L.EXACT_TABLES:
                assert v["within_3ft"]["x"] >= 0.95 * v["within_3ft"]["n"], (g, key, v)
            else:
                assert v["median_ft"] <= L.MIDPOINT_MAX_MEDIAN_FT and v["y_negated_median_ft"] >= v["median_ft"] + 4.0, (g, key, v)
    assert seen == set(L.ORIENT_SPEC)


@needs_data
def test_mixed_team_passes_are_placed_with_their_own_team(run):
    """12 passes are by the team that does not own the possession; their receivers were rotated with the possession's direction (7 mirrored
    through the centre, 64 to 85 ft arrows). Each placed receiver must equal the raw tracked receiver at the endFrame rotated with the
    PASSING team's direction."""
    n = 0
    for tid in EXPECTED:
        doc = _doc(run, tid)
        for g in GAMES[tid]:
            src = _source(g)
            poss = {q["id"]: q for q in src["possessions"]}
            passes = {p["id"]: p for p in src["passes"]}
            mixed = [r for r in doc["events"]["passes"] if r["game"] == g and r["recv"]
                     and poss[passes[r["id"]]["possessionId"]]["offTeamId"] != passes[r["id"]]["offTeamId"]]
            at = _tracked_at(g, {r["endFrame"] for r in mixed})
            for r in mixed:
                p = passes[r["id"]]
                own_left = not poss[p["possessionId"]]["leftHoop"]       # the other team's direction
                x, y = S.normalise(*at[r["endFrame"]][p["receiverId"]], own_left)
                assert abs(x - r["recv"][0]) < 0.011 and abs(y - r["recv"][1]) < 0.011, r["id"]
                n += 1
    assert n >= 5
@needs_data
@pytest.mark.parametrize("tid", sorted(EXPECTED))
def test_chance_points_sum_to_the_team_score(run, tid):
    doc = _doc(run, tid)
    matches = {int(m["id"]): m for m in json.loads((SOURCE_DIR / "data" / "matches.json").read_text())}
    final = 0
    for g in GAMES[tid]:
        m = matches[g]
        final += m["home_score"] if m["home_team"]["id"] == tid else m["away_score"]
    assert sum(c["pts"] for c in doc["chances"]) == final


@needs_data
@pytest.mark.parametrize("tid", sorted(EXPECTED))
def test_possession_log_player_rows_name_their_chances(run, tid):
    doc = _doc(run, tid)
    ids = {c["id"] for c in doc["chances"]}
    for pid, p in doc["players"].items():
        for row in p["chances"]:
            assert row["c"] in ids
            for layer in ("shots", "drives", "passes", "picks"):
                for i in row.get(layer, []):
                    assert doc["events"][layer][i]["chance"] == row["c"]
    for c in doc["chances"]:
        assert c["poss"] and c["start"] and c["outcome"]


@needs_data
@pytest.mark.parametrize("tid", sorted(EXPECTED))
def test_season_zones_carry_x_over_n(run, tid):
    doc = _doc(run, tid)
    withzones = [p for p in doc["players"].values() if p["season_zones"]]
    assert withzones
    for p in withzones:
        for z, v in p["season_zones"]["zones"].items():
            assert set(v) == {"x", "n"} and 0 <= v["x"] <= v["n"], (p["name"], z, v)
        assert sum(v["n"] for v in p["season_zones"]["zones"].values()) <= p["season_zones"]["attempts"]["n"]


@needs_data
def test_replay_clips_cover_every_possession_and_g7_passes(run):
    for g in ALL_GAMES:
        game = json.loads((run / "replay" / str(g) / "game.json").read_text())
        src = _source(g)
        assert len(game["possessions"]) == len(src["possessions"])
        assert {c["id"] for c in game["possessions"]} == {p["id"] for p in src["possessions"]}
        assert game["gates"]["G7 possessions"]["points_disagree"] == []
        assert game["gates"]["G7 possessions"]["events_without_possession"] == []
        assert game["gates"]["clip_coverage"]["uncovered"] == []
        kept = {}
        for per in game["periods"]:
            tr = json.loads((run / "replay" / str(g) / f"track_p{per}.json").read_text())
            n = tr["n"]
            kept[per] = list(struct.unpack(f"<{n}i", base64.b64decode(tr["b64"])[:4 * n]))
        assert RP.uncovered_clips(game["possessions"], kept) == []


@needs_data
def test_replay_gates_can_fail_on_the_real_files(run):
    """Take a real clip, move it where no tracking exists: the coverage gate must name it."""
    g = ALL_GAMES[0]
    game = json.loads((run / "replay" / str(g) / "game.json").read_text())
    tr = json.loads((run / "replay" / str(g) / "track_p1.json").read_text())
    n = tr["n"]
    kept = {1: list(struct.unpack(f"<{n}i", base64.b64decode(tr["b64"])[:4 * n]))}
    bad = dict(next(c for c in game["possessions"] if c["period"] == 1), f0=10 ** 7, f1=10 ** 7 + 100)
    assert RP.uncovered_clips([bad], kept) == [bad["id"]]


@needs_data
def test_second_run_is_byte_identical(run, tmp_path):
    L.main(["--teams", "1328", "--out-dir", str(tmp_path)])
    assert (tmp_path / "layers_1328.json").read_bytes() == (run / "layers_1328.json").read_bytes()
    for g in GAMES[1328]:
        for f in sorted((run / "replay" / str(g)).iterdir()):
            assert (tmp_path / "replay" / str(g) / f.name).read_bytes() == f.read_bytes(), f.name


@needs_data
def test_replay_only_for_the_four_games(run):
    assert sorted(int(p.name) for p in (run / "replay").iterdir()) == ALL_GAMES


@needs_data
def test_export_size_is_reported_and_under_the_stop(run, tmp_path):
    import scouting_export as X
    rep = X.export_layers(tmp_path, src_dir=run)
    assert 0 < rep["bytes"] < L.SIZE_STOP_BYTES
    assert (tmp_path / "layers_1328.json").exists() and (tmp_path / "replay" / "114086" / "track_p1.json").exists()


@needs_data
def test_export_stops_over_the_size_limit(run, tmp_path):
    import scouting_export as X
    with pytest.raises(X.ExportStop, match="MB stop"):
        X.export_layers(tmp_path, src_dir=run, limit=1000)


@needs_data
def test_export_stops_when_the_layers_were_not_built(tmp_path):
    import scouting_export as X
    with pytest.raises(X.ExportStop, match="missing"):
        X.export_layers(tmp_path / "out", src_dir=tmp_path / "nothing")
