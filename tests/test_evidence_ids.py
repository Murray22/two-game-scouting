"""Evidence by play id, not by count (LESSONS 25): every list the evidence file and the layers file hold for a player is compared, as sets of ids, with
tests/evidence_oracle.py, a separate rebuild from the raw event tables that imports nothing from scripts/. A same-count swap must fail.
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
sys.path.insert(0, str(ROOT / "tests"))
import evidence as E  # noqa: E402
import evidence_oracle as O  # noqa: E402
import layers as LY  # noqa: E402
import scouting as S  # noqa: E402
from basketball_shot_trace.config import OUTPUTS_DIR, SOURCE_DIR, TRACKING_DIR  # noqa: E402

HAVE_DATA = SOURCE_DIR.exists() and all((OUTPUTS_DIR / f"layers_{t}.json").exists() for t in S.TEAMS)
needs_data = pytest.mark.skipif(not HAVE_DATA, reason="run scripts/acquire_data.py and scripts/layers.py first")


def test_the_oracle_uses_the_same_two_games_per_team_as_the_scripts():
    assert O.GAMES == S.TEAMS


def test_the_oracle_does_not_import_the_scripts_it_checks():
    src = (ROOT / "tests" / "evidence_oracle.py").read_text()
    for name in ("evidence", "layers", "scouting", "replay_pack", "scouting_export"):
        assert f"import {name}" not in src and f"from {name}" not in src


def compare(doc: dict, ly: dict, raw: dict) -> list:
    """Problems found comparing the evidence document and the layers document with the raw rebuild, by id (empty: they agree)."""
    out: list = []

    def same(what: str, got, want) -> None:
        if got != want:
            only_got, only_want = sorted(set(got) - set(want)), sorted(set(want) - set(got))
            out.append(f"{what}: extra {only_got[:3]}, missing {only_want[:3]}" if isinstance(got, (list, set)) and (only_got or only_want) else f"{what}: {str(got)[:80]} != {str(want)[:80]}")

    d = doc["defence"]
    same("catch-and-shoot flags", sorted(doc["shot_catch"]), raw["catch"])
    same("isolation ids", sorted(i["id"] for i in doc["isolations"]), raw["isolations"])
    same("defended pick ids", sorted(k["id"] for k in d["picks"]), sorted(raw["dpicks"]))
    same("closeout ids", sorted(c["id"] for c in d["closeouts"]), sorted(raw["closeouts"]))
    same("pair row ids", sorted(g["id"] for g in d["matchups"]), sorted(raw["groups"]))
    for k in d["picks"]:
        same(f"defended pick {k['id']} players and coverages", [k["handler"], k["screener"], k["handlerDef"], k["screenerDef"], k["handlerCover"], k["screenerCover"]], raw["dpicks"][k["id"]])
    for c in d["closeouts"]:
        same(f"closeout {c['id']} players and distances", [c["defender"], c["handler"], c["startDistance"], c["touchDistance"], c["endDistance"]],
             [raw["closeouts"][c["id"]][0], raw["closeouts"][c["id"]][1]] + [None if v is None else round(v, E.DIST_DP) for v in raw["closeouts"][c["id"]][2:]])
    for i in doc["isolations"]:
        same(f"isolation {i['id']} outcomes", sorted(i["outcomes"]), raw["iso_outcomes"][i["id"]])
    for g in d["matchups"]:
        same(f"pair row {g['id']} defenders", sorted(g["defs"]), raw["groups"][g["id"]])
    empty = {"off_poss": [], "def_poss": [], "isolations": [], "dball": [], "dscr": [], "closeouts": [], "groups": [], "shots": [], "drives": [], "picks": [], "screens": []}
    for pid, e in doc["players"].items():
        want = raw["players"].get(pid, empty)
        same(f"{pid} offensive possessions", sorted(e["off_poss"]), want["off_poss"])
        same(f"{pid} defensive possessions", sorted(e["def_poss"]), want["def_poss"])
        same(f"{pid} isolations", sorted(doc["isolations"][i]["id"] for i in e["isolations"]), want["isolations"])
        same(f"{pid} picks as ball defender", sorted(d["picks"][i]["id"] for i in e["dpicks_ball"]), want["dball"])
        same(f"{pid} picks as screener's defender", sorted(d["picks"][i]["id"] for i in e["dpicks_screen"]), want["dscr"])
        same(f"{pid} closeouts", sorted(d["closeouts"][i]["id"] for i in e["closeouts"]), want["closeouts"])
        same(f"{pid} pair rows", sorted(d["matchups"][i]["id"] for i in e["matchups"]), want["groups"])
        lp = ly["players"].get(pid)
        if lp is not None:
            same(f"{pid} shots", sorted(ly["events"]["shots"][i]["id"] for i in lp["shots"]), want["shots"])
            same(f"{pid} drives", sorted(ly["events"]["drives"][i]["id"] for i in lp["drives"]), want["drives"])
            same(f"{pid} picks as handler", sorted(ly["events"]["picks"][i]["id"] for i in lp["picks"]), want["picks"])
            same(f"{pid} picks as screener", sorted(ly["events"]["picks"][i]["id"] for i in lp["screens"]), want["screens"])
    return out


@pytest.fixture(scope="module")
def built():
    ctx = LY.build_context()
    out = {}
    for t, games in S.TEAMS.items():
        out[t] = {"doc": E.build_team(t, games, ctx, None), "ly": json.loads((OUTPUTS_DIR / f"layers_{t}.json").read_text()), "raw": O.rebuild(t)["raw"]}
    return out


@needs_data
@pytest.mark.parametrize("team", sorted(S.TEAMS))
def test_every_list_agrees_with_the_raw_rebuild_by_id(built, team):
    b = built[team]
    assert compare(b["doc"], b["ly"], b["raw"]) == []


@needs_data
@pytest.mark.parametrize("team", sorted(S.TEAMS))
def test_the_shipped_evidence_file_is_the_build(built, team):
    shipped = json.loads((OUTPUTS_DIR / f"evidence_{team}.json").read_text())
    fresh = json.loads(E.render(built[team]["doc"]))
    shipped.pop("gates"), fresh.pop("gates")
    assert shipped == fresh


@needs_data
def test_same_count_swaps_are_caught_by_id(built):
    """Planted: every swap keeps every count the old gates compared, and must still be reported."""
    b = built[1328]
    base = b["doc"]

    def planted():
        return copy.deepcopy(base)

    doc = planted()                                         # a catch-and-shoot flag moved to another shot of the same shooter
    own = {s["id"] for s in b["ly"]["events"]["shots"] if s["player"] == int(next(p for p, v in b["ly"]["players"].items() if len(v["shots"]) > 4))}
    on = next(i for i in doc["shot_catch"] if i in own)
    off = next(s["id"] for s in b["ly"]["events"]["shots"] if s["id"] in own and s["id"] not in doc["shot_catch"])
    doc["shot_catch"] = [off if i == on else i for i in doc["shot_catch"]]
    assert compare(doc, b["ly"], b["raw"])

    doc = planted()                                         # a player's possessions replaced by other possessions of the team, same count
    pid = next(p for p, e in doc["players"].items() if len(e["off_poss"]) > 3)
    others = [i for i, v in doc["possessions"].items() if v["off"] == 1328 and i not in doc["players"][pid]["off_poss"]]
    doc["players"][pid]["off_poss"] = others[: len(doc["players"][pid]["off_poss"])]
    assert compare(doc, b["ly"], b["raw"])

    doc = planted()                                         # a pair row naming a different defender, same count
    g = next(g for g in doc["defence"]["matchups"] if len(g["defs"]) == 1)
    g["defs"] = [d for d in next(h for h in doc["defence"]["matchups"] if h["defs"] != g["defs"] and len(h["defs"]) == 1)["defs"]]
    assert compare(doc, b["ly"], b["raw"])

    doc = planted()                                         # a defended pick credited to the other defender, same count
    k = doc["defence"]["picks"][0]
    k["handlerDef"], k["screenerDef"] = k["screenerDef"], k["handlerDef"]
    assert compare(doc, b["ly"], b["raw"])

    doc = planted()                                         # two closeouts exchange their defenders
    c0, c1 = next((a, c) for a in doc["defence"]["closeouts"] for c in doc["defence"]["closeouts"] if a["defender"] != c["defender"])
    c0["defender"], c1["defender"] = c1["defender"], c0["defender"]
    assert compare(doc, b["ly"], b["raw"])
