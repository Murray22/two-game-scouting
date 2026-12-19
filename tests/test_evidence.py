"""Tests for scripts/evidence.py: the plays behind every number on the profile cards. Every gate has a case where it must fire.

Synthetic cases run anywhere. The real-data block needs the acquired dataset and the outputs of scripts/scouting.py and scripts/layers.py; it builds
the evidence for all three teams once (one pass over the four tracking files for the closeout orientation gate, about 15 seconds).
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))
import evidence as E  # noqa: E402
import layers as LY  # noqa: E402
import scouting as S  # noqa: E402
from basketball_shot_trace.config import OUTPUTS_DIR, SOURCE_DIR, TRACKING_DIR  # noqa: E402

HAVE_DATA = (SOURCE_DIR.exists() and TRACKING_DIR.exists() and any(TRACKING_DIR.glob("*.jsonl.gz"))
             and all((OUTPUTS_DIR / f"{k}_{t}.json").exists() for k in ("scouting", "layers") for t in S.TEAMS))
needs_data = pytest.mark.skipif(not HAVE_DATA, reason="run scripts/acquire_data.py, scripts/scouting.py and scripts/layers.py first")


# ------------------------------------------------------------------ closeout orientation gate (synthetic)
def _closeout(start, end, defender=7):
    return {"possessionId": "p1", "offTeamId": 1, "ballhandlerDefId": defender, "startFrame": 10, "endFrame": 20, "startLoc": start, "endLoc": end}


def _frames(x, y, defender=7):
    return {10: {"homePlayers": [{"playerId": defender, "xyz": [x, y, 0.0]}], "awayPlayers": []},
            20: {"homePlayers": [{"playerId": defender, "xyz": [x, y, 0.0]}], "awayPlayers": []}}


POSS = {"p1": {"offTeamId": 1, "leftHoop": True}}


def test_closeout_orientation_passes_when_the_shipped_frame_is_the_tracked_one():
    rows = E.closeout_orientation_rows([_closeout([-30.0, 8.0], [-30.0, 8.0])], POSS, _frames(-30.0, 8.0))
    assert E.closeout_orientation_problems(rows) == []


def test_closeout_orientation_gate_fires_on_a_y_mirrored_table():
    rows = E.closeout_orientation_rows([_closeout([-30.0, -8.0], [-30.0, -8.0])], POSS, _frames(-30.0, 8.0))
    assert E.closeout_orientation_problems(rows)             # the shipped y is the tracked defender's y negated: 16 ft off
    assert rows["startLoc"][0]["alt"] < rows["startLoc"][0]["shipped"]


def test_closeout_orientation_turns_the_frame_with_leftHoop():
    poss = {"p1": {"offTeamId": 1, "leftHoop": False}}
    rows = E.closeout_orientation_rows([_closeout([30.0, -8.0], [30.0, -8.0])], poss, _frames(-30.0, 8.0))   # raw (-30, 8) is (30, -8) after the rotation
    assert E.closeout_orientation_problems(rows) == []


# ------------------------------------------------------------------ matchup groups (synthetic)
def _m(pos, off, dfn, start):
    return {"possessionId": pos, "offPlayerId": off, "defPlayerId": dfn, "startFrame": start, "endFrame": start + 5, "period": 1,
            "startGameClock": 100.0 - start, "chanceId": "c"}


def test_matchup_rows_group_by_possession_and_attacker_and_find_switches():
    rows = E.matchup_rows([_m("p1", 1, 10, 0), _m("p1", 1, 11, 10), _m("p1", 2, 12, 0), _m("p2", 1, 10, 0), _m("p2", 1, 10, 9)], lambda x: x)
    got = {(p, o): d for p, o, d, _, _ in rows}
    assert got == {("p1", 1): [10, 11], ("p1", 2): [12], ("p2", 1): [10]}      # p2: one defender twice is not a switch


def test_matchup_rows_say_when_each_defender_took_the_attacker():
    rows = E.matchup_rows([_m("p1", 1, 10, 0), _m("p1", 1, 11, 40), _m("p1", 1, 10, 80)], lambda x: x)
    assert rows[0][4] == {10: (0, 100.0), 11: (40, 60.0)}                  # the switch is at frame 40; a return to the first defender is not a new start


def test_matchup_rows_use_canonical_ids():
    rows = E.matchup_rows([_m("p1", 1, 901, 0), _m("p1", 1, 10, 5)], lambda x: {901: 10}.get(x, x))
    assert [d for _, _, d, _, _ in rows] == [[10]]


# ------------------------------------------------------------------ real data
@pytest.fixture(scope="module")
def built():
    ctx = LY.build_context()
    games = sorted({g for gs in S.TEAMS.values() for g in gs})
    at = E.tracked_frames(ctx, games)
    out = {}
    for t, gs in S.TEAMS.items():
        out[t] = {"doc": E.build_team(t, gs, ctx, at), "sc": json.loads((OUTPUTS_DIR / f"scouting_{t}.json").read_text()),
                  "ly": json.loads((OUTPUTS_DIR / f"layers_{t}.json").read_text())}
    out["ctx"], out["at"] = ctx, at
    return out


@needs_data
@pytest.mark.parametrize("team", sorted(S.TEAMS))
def test_every_linked_number_is_rebuilt_from_the_events(built, team):
    b = built[team]
    res = E.reproduce(b["doc"], b["sc"], b["ly"])
    assert res["numbers_rebuilt"] > 300
    assert not b["doc"]["gates"]["closeout_orientation"]["problems"]


@needs_data
@pytest.mark.parametrize("team", sorted(S.TEAMS))
def test_a_dropped_or_added_event_is_caught(built, team):
    """Planted failures: one event off every list a count is rebuilt from must make `reproduce` raise (an off-by-one link)."""
    b = built[team]

    def drop(path):
        doc = copy.deepcopy(b["doc"])
        node = doc
        for k in path[:-1]:
            node = node[k]
        lst = node[path[-1]]
        lst.pop()
        return doc

    def player_list(key):
        pid = next(p for p, e in b["doc"]["players"].items() if e[key])
        doc = copy.deepcopy(b["doc"])
        doc["players"][pid][key].pop()
        return doc

    for key in ("off_poss", "def_poss", "isolations", "dpicks_ball", "dpicks_screen", "closeouts", "matchups"):
        with pytest.raises(AssertionError):
            E.reproduce(player_list(key), b["sc"], b["ly"])
    with pytest.raises(AssertionError):                       # a catch-and-shoot shot that is not one
        E.reproduce(drop(("shot_catch",)), b["sc"], b["ly"])
    with pytest.raises((AssertionError, IndexError)):         # a defended pick missing from the list the players' indices point into
        E.reproduce(drop(("defence", "picks")), b["sc"], b["ly"])
    ly = copy.deepcopy(b["ly"])                                # a three that is not one in the layers events
    pid = next(p for p, v in ly["players"].items() if v["shots"])
    ly["events"]["shots"][ly["players"][pid]["shots"][0]]["three"] ^= True
    with pytest.raises(AssertionError):
        E.reproduce(b["doc"], b["sc"], ly)


@needs_data
def test_closeout_orientation_fails_on_the_real_tracking_when_the_table_is_mirrored(built):
    ctx, at = built["ctx"], built["at"]
    b, _ = LY.game_data(ctx, 114086)
    poss_of = {p["id"]: p for p in b["possessions"]}
    mine = [c for c in b["closeouts"] if c.get("startLoc") and c.get("startFrame") is not None]
    assert not E.closeout_orientation_problems(E.closeout_orientation_rows(mine, poss_of, at[114086]))
    mirrored = [dict(c, startLoc=[c["startLoc"][0], -c["startLoc"][1]], endLoc=[c["endLoc"][0], -c["endLoc"][1]] if c.get("endLoc") else None) for c in mine]
    assert E.closeout_orientation_problems(E.closeout_orientation_rows(mirrored, poss_of, at[114086]))


@needs_data
def test_catch_and_shoot_is_the_provider_flag_not_the_complex_shot_type(built):
    b = built[1328]
    catch = set(b["doc"]["shot_catch"])
    by_type = {s["id"] for s in b["ly"]["events"]["shots"] if s["type"] == "catchAndShoot"}
    assert catch != by_type and len(catch) == 54            # the two labels disagree on 28 of the 130 shots; the page counts the flag


@needs_data
def test_a_rerun_is_byte_identical(built):
    ctx = built["ctx"]
    again = E.build_team(1328, S.TEAMS[1328], ctx, built["at"])
    assert E.render(again) == E.render(built[1328]["doc"])


@needs_data
def test_every_located_event_lies_on_the_court(built):
    for t in S.TEAMS:
        d = built[t]["doc"]
        rows = [dict(r, id=r["id"]) for r in d["isolations"] + d["defence"]["picks"] + d["defence"]["closeouts"]]
        assert LY.off_court(rows) == []


# ------------------------------------------------------------------ shipped locations held to the tracked players, per table (LESSONS 3, 4, 17, 25)
def _poss_by_id(ctx, games):
    out = {}
    for g in games:
        out.update({p["id"]: p for p in LY.game_data(ctx, g)[0]["possessions"]})
    return out


def _synthetic_doc(pick_loc, iso_loc=(-30.0, 5.0)):
    ev = {"poss": "p1", "game": 7, "period": 1, "clock": 1.0, "id": "e", "chance": "c", "transition": False}
    return {"defence": {"picks": [dict(ev, frame=10, loc=list(pick_loc), handler=1, screener=2)], "closeouts": []},
            "isolations": [dict(ev, frame=10, endFrame=20, loc=list(iso_loc), end=list(iso_loc), player=1)]}


def _syn_frames():
    fr = {"homePlayers": [{"playerId": 1, "xyz": [-30.0, 5.0, 0.0]}, {"playerId": 2, "xyz": [-30.0, 11.0, 0.0]}], "awayPlayers": []}
    return {7: {10: fr, 20: fr}}


def test_shipped_pick_location_must_sit_between_the_tracked_players_in_the_page_frame():
    poss = {"p1": {"offTeamId": 1, "leftHoop": True}}
    ok = E.shipped_location_rows(_synthetic_doc((-30.0, 8.0)), poss, _syn_frames(), {})
    assert E.shipped_location_problems(ok) == []
    mirrored = E.shipped_location_rows(_synthetic_doc((-30.0, -8.0)), poss, _syn_frames(), {})
    assert any(p.startswith("defence.picks.loc") for p in E.shipped_location_problems(mirrored))     # the midpoint is at y 8; the mirror is 16 ft away


def test_shipped_isolation_location_must_be_the_tracked_player():
    poss = {"p1": {"offTeamId": 1, "leftHoop": True}}
    bad = E.shipped_location_rows(_synthetic_doc((-30.0, 8.0), iso_loc=(-30.0, -5.0)), poss, _syn_frames(), {})
    assert any(p.startswith("isolations.") for p in E.shipped_location_problems(bad))


@needs_data
@pytest.mark.parametrize("team", sorted(S.TEAMS))
def test_the_shipped_document_passes_and_a_mirrored_copy_of_each_table_fails(built, team):
    b = built[team]
    poss = _poss_by_id(built["ctx"], S.TEAMS[team])
    assert E.shipped_location_problems(E.shipped_location_rows(b["doc"], poss, built["at"], built["ctx"]["canon"])) == []
    flip = lambda p: None if not p else [p[0], -p[1]]  # noqa: E731
    for table, fields in (("picks", ["loc"]), ("isolations", ["loc", "end"]), ("closeouts", ["start", "end", "touch", "loc"])):
        doc = copy.deepcopy(b["doc"])
        rows = doc["isolations"] if table == "isolations" else doc["defence"][table]
        for r in rows:
            for f in fields:
                r[f] = flip(r[f])
        problems = E.shipped_location_problems(E.shipped_location_rows(doc, poss, built["at"], built["ctx"]["canon"]))
        assert problems, f"a y-mirrored {table} table was not caught"


@needs_data
def test_picks_oriented_with_the_defending_team_s_direction_are_caught(built):
    """The mutant: defended picks given the defending team's direction (the page_loc rule applied to the wrong team) in the shipped document."""
    doc = copy.deepcopy(built[1328]["doc"])
    b, _ = LY.game_data(built["ctx"], 114086)
    poss_of = {p["id"]: p for p in b["possessions"]}
    raw_by_id = {r["id"]: r for r in b["picks"]}
    for k in doc["defence"]["picks"]:
        if k["game"] == 114086:
            raw = raw_by_id[k["id"]]
            k["loc"] = LY.page_loc("picks", raw.get("location"), not LY.left_for(raw["offTeamId"], poss_of[raw["possessionId"]]))
    poss = _poss_by_id(built["ctx"], S.TEAMS[1328])
    assert E.shipped_location_problems(E.shipped_location_rows(doc, poss, built["at"], built["ctx"]["canon"]))
