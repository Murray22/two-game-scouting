#!/usr/bin/env python3
"""Evidence data for the scouting page: the plays behind every number on the profile cards (design rule 1: every number is clickable to its plays).

scripts/layers.py already writes the team's own shots, drives, picks (and passes); the T1-T5 and end-type numbers are counted from those events.
This script writes what the cards print that layers_<team>.json does not hold. One deterministic command writes, for Breogan 1322, Zaragoza 1331
and Dreamland 1328:
  outputs/evidence_<teamId>.json
    shot_catch          ids (layers.py shot ids) of the team's shots the provider flags catchAndShoot (its `type` is the complex shot type, a different label)
    possessions         every possession of the team's two games (own offence and the opponent's): game, period, clock, first frame, attacking team
    players[id]         off_poss / def_poss: the possessions he was on court for, in time order (the denominators of "per 100 possessions" and
                        "tracked defensive possessions"); isolations, dpicks_ball, dpicks_screen, closeouts, matchups: indices into the lists below
    isolations          the team's isolations, located
    defence.picks       picks the team DEFENDED (the opponent's picks), with the ball handler's and the screener's defender and both coverages
    defence.closeouts   closeouts by the team's defenders: the defender's path (start, end) and the ball handler's spot
    defence.matchups    one row per (possession, opposing player) with the distinct defenders of the team who guarded him: the switch-pair unit
  `gates.reproduces_scouting` records that every count in scouting_<team>.json this file stands behind is rebuilt exactly from these events.
Run from the repo root: .venv/bin/python -I scripts/evidence.py [--teams 1328 ...] [--out-dir DIR]

Frame. Same page frame as layers.py (feet, the attacked basket at negative x). Picks are mirrored in y where the possession's leftHoop is True
(layers.page_loc, verified per table in layers.py); closeouts and isolations are in the frame as given. The closeout table's frame was not covered by
layers.py's per-table orientation gate, so this script measures it: the tracked defender at the closeout's start and end frames, rotated with
scouting.normalise and the possession's leftHoop, must equal startLoc and endLoc (gates.closeout_orientation; tests/test_evidence.py shows a
y-mirrored table fails it).
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))
import layers as LY  # noqa: E402
import replay_pack as RP  # noqa: E402
import scouting as S  # noqa: E402
from basketball_shot_trace.config import OUTPUTS_DIR, TRACKING_DIR  # noqa: E402

TEAMS = S.TEAMS
EXACT_MIN_SHARE = 0.95          # the layers.py rule for a table whose locations are a tracked player's own position
EXACT_WITHIN_FT = 3.0
DIST_DP = 4

DEFINITIONS = {
    "frame": "Page frame as in layers_<team>.json: feet, the attacked basket at negative x. picks[].loc is mirrored in y where leftHoop is True "
             "(layers.page_loc); closeouts and isolations are in the frame as given (closeout_orientation gate).",
    "shot_catch": "Ids of the team's shots with the provider's catchAndShoot flag true. The page's catch-and-shoot number counts these and its "
                  "off-the-dribble number counts the team's other shots; layers_<team>.json's shot `type` is complexShotType, which does not agree "
                  "with the flag (44, 28 and 32 shots differ in the three teams).",
    "possessions": "Possession id -> game, period, clock0 (game clock at its start), f0 (first frame), off (the attacking team). Every possession of the "
                   "team's two games, own offence and the opponent's.",
    "off_poss": "players[id].off_poss: the team's possessions with his id in offPlayerIds, in time order: scouting_<team>.json's possessions.offense.",
    "def_poss": "players[id].def_poss: the opponent's possessions with his id in defPlayerIds, in time order: possessions.defense.",
    "defence.picks": "Every pick of the opponent's offence against the team (defTeamId == team), once. handlerDef / screenerDef are the team's players who "
                     "guarded the ball handler and the screener; handlerCover / screenerCover are the provider's labels (null: not tagged). "
                     "players[id].dpicks_ball lists the picks where he guarded the ball handler, dpicks_screen those where he guarded the screener.",
    "defence.closeouts": "Every closeout by the team's defenders. defender = ballhandlerDefId; start/end/touch = the defender's location at the start of the "
                         "closeout, its end and the start of the touch; loc = the ball handler's location at the start of the touch. startDistance, "
                         "touchDistance, endDistance: ball handler to defender at the three checkpoints (feet).",
    "defence.matchups": "One row per (possession, opposing player): defs = the distinct team defenders who guarded him in that possession, in order of "
                        "first appearance; starts[defender] = [frame, game clock] of that defender's first matchup row. A row with two or more defenders is a switch pair "
                        "(scouting_<team>.json matchups.by_defender_switch_pairs); its switch is where the second defender's row starts. frame/clock are the first row's.",
}


def _rnd(v):
    return None if v is None else round(float(v), DIST_DP) + 0.0


def render(doc) -> str:
    return json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"


def tkey(r: dict) -> tuple:
    """Time order inside a game: period, then the clock counting down, then id."""
    return (r["game"], r["period"], -r["clock"], r["id"])


# ---------------------------------------------------------------- pieces under test
def closeout_orientation_rows(closeouts: list, poss_of: dict, at: dict) -> dict:
    """{'startLoc'|'endLoc': [{shipped, alt}]}: distance from the closeout's defender location as shipped to the tracked defender at that frame
    (rotated with the possession's leftHoop), and the same for the y-negated location (the mirror alternative)."""
    out: dict = defaultdict(list)
    for c in closeouts:
        left = LY.left_for(c["offTeamId"], poss_of[c["possessionId"]])
        for field, frame_field in (("startLoc", "startFrame"), ("endLoc", "endFrame")):
            loc, fr = c.get(field), at.get(int(c[frame_field])) if c.get(frame_field) is not None else None
            if not loc or fr is None:
                continue
            me = [q for q in fr["homePlayers"] + fr["awayPlayers"] if q["playerId"] == c["ballhandlerDefId"]]
            if not me:
                continue
            x, y = LY.normalise(float(me[0]["xyz"][0]), float(me[0]["xyz"][1]), left)
            out[field].append({"shipped": float(np.hypot(loc[0] - x, loc[1] - y)), "alt": float(np.hypot(loc[0] - x, loc[1] + y))})
    return out


def closeout_orientation_problems(rows: dict) -> list:
    """Fields whose shipped frame is not the tracked one: under EXACT_MIN_SHARE of the compared closeouts within EXACT_WITHIN_FT."""
    bad = []
    for field, r in sorted(rows.items()):
        if not r:
            continue
        ok = sum(1 for x in r if x["shipped"] <= EXACT_WITHIN_FT)
        if ok < EXACT_MIN_SHARE * len(r):
            bad.append(f"closeouts.{field}: {ok} of {len(r)} within {EXACT_WITHIN_FT} ft of the tracked defender")
    return bad


# What each shipped location is a location of (LESSONS 3, 4, 17): (table, shipped field, frame field, actors whose tracked midpoint it is, kind)
SHIPPED_SPEC = {
    "defence.picks": [("loc", "frame", ["handler", "screener"], "midpoint")],
    "isolations": [("loc", "frame", ["player"], "exact"), ("end", "endFrame", ["player"], "exact")],
    "defence.closeouts": [("start", "frame", ["defender"], "exact"), ("end", "endFrame", ["defender"], "exact"), ("touch", "touchFrame", ["defender"], "exact"),
                          ("loc", "touchFrame", ["handler"], "exact")],
}


def shipped_location_rows(doc: dict, poss_of: dict, at: dict, canon: dict) -> dict:
    """{(table, field, 'left'|'right'): [{shipped, alt}]}: the distance from each location AS SHIPPED IN THE DOCUMENT to the tracked actors' midpoint at the
    event's own frame, rotated with the attacking team's direction for that possession (LY.left_for, per event), and the same for the y-negated location.
    Unlike closeout_orientation_rows this reads the shipped document, so an orientation applied wrongly when the document was built is seen."""
    out: dict = defaultdict(list)
    tables = {"defence.picks": doc["defence"]["picks"], "isolations": doc["isolations"], "defence.closeouts": doc["defence"]["closeouts"]}
    for table, events in tables.items():
        for e in events:
            p = poss_of[e["poss"]]
            left = LY.left_for(p["offTeamId"], p)
            frames = at[e["game"]]
            for field, frame_field, actors, kind in SHIPPED_SPEC[table]:
                loc, fr = e.get(field), e.get(frame_field)
                fr = frames.get(int(fr)) if fr is not None else None
                if not loc or fr is None:
                    continue
                pos = []
                for a in actors:
                    want = e[a]
                    for side in ("homePlayers", "awayPlayers"):
                        pos += [LY.normalise(float(q["xyz"][0]), float(q["xyz"][1]), left) for q in fr[side] if canon.get(q["playerId"], q["playerId"]) == want]
                if len(pos) != len(actors):
                    continue
                mx, my = sum(q[0] for q in pos) / len(pos), sum(q[1] for q in pos) / len(pos)
                out[(table, field, "left" if left else "right", kind)].append({"shipped": float(np.hypot(loc[0] - mx, loc[1] - my)), "alt": float(np.hypot(loc[0] - mx, -loc[1] - my))})
    return out


def shipped_location_problems(rows: dict) -> list:
    """An exact table (a tracked player's own position): under EXACT_MIN_SHARE within EXACT_WITHIN_FT. A midpoint table (picks): median over layers.py's
    MIDPOINT_MAX_MEDIAN_FT, or not MIDPOINT_MIN_MARGIN_FT better than the y-negated alternative. Per table, field and attacking direction."""
    bad = []
    for (table, field, group, kind), r in sorted(rows.items()):
        sh, alt = [x["shipped"] for x in r], [x["alt"] for x in r]
        name = f"{table}.{field}|{group}"
        if kind == "exact":
            ok = sum(1 for d in sh if d <= EXACT_WITHIN_FT)
            if ok < EXACT_MIN_SHARE * len(sh):
                bad.append(f"{name}: {ok} of {len(sh)} within {EXACT_WITHIN_FT} ft of the tracked player")
        else:
            m, ma = float(np.median(sh)), float(np.median(alt))
            if m > LY.MIDPOINT_MAX_MEDIAN_FT or ma < m + LY.MIDPOINT_MIN_MARGIN_FT:
                bad.append(f"{name}: median {m:.2f} ft from the tracked midpoint against {ma:.2f} ft with y negated")
    return bad


def matchup_rows(matchups: list, canon_of) -> list:
    """[(possession id, canonical offence player, [distinct canonical defenders in order of first appearance], first row, {defender: (first start frame, its game clock)})]:
    scripts/scouting.py's grouping. The starts say when each defender first took the attacker, so a switch has a frame of its own: the second defender's."""
    rows = sorted(matchups, key=lambda m: (m["possessionId"], m["offPlayerId"], m["startFrame"], m["defPlayerId"]))
    groups: dict = defaultdict(list)
    for m in rows:
        groups[(m["possessionId"], canon_of(m["offPlayerId"]))].append(m)
    out = []
    for (pos, off), ms in sorted(groups.items()):
        seen: list = []
        starts: dict = {}
        for m in ms:
            d = canon_of(m["defPlayerId"])
            if d not in seen:
                seen.append(d)
                starts[d] = (int(m["startFrame"]), m["startGameClock"])
        out.append((pos, off, seen, ms[0], starts))
    return out


def reproduce_layers(doc: dict, sc: dict, ly: dict) -> int:
    """The tracked counts of the offence card that are rebuilt from layers_<team>.json's events (plus this file's shot_catch): T1 to T5, the drive
    endings, catch-and-shoot and off-the-dribble, the picks as ball handler (T6's numerator, direct picks, and the coverage table). Returns how many numbers."""
    n_checked = 0
    catch = set(doc["shot_catch"])
    ev = ly["events"]
    for pid, P in sc["offense"]["players"].items():
        lp = ly["players"][pid]
        shots = [ev["shots"][i] for i in lp["shots"]]
        dr = [ev["drives"][i] for i in lp["drives"]]
        pk = [ev["picks"][i] for i in lp["picks"]]
        lr = [d for d in dr if d["direction"] in ("left", "right")]
        want = {
            "T1": (sum(1 for s in shots if s["three"]), len(shots)),
            "T2": (sum(1 for d in lr if d["direction"] == "left"), len(lr)),
            "T3": (sum(1 for d in dr if d["endType"] == "kickout"), len(dr)),
            "T4": (sum(1 for d in dr if d["endType"] == "shotNearBasket"), len(dr)),
            "T5": (sum(1 for d in dr if d["category"] == "pick"), len(dr)),
        }
        for k, (x, n) in want.items():
            n_checked += 1
            assert {"x": x, "n": n} == P["tracked"][k], f"{pid} {k}: layers events give {x}/{n}, scouting has {P['tracked'][k]}"
        n_checked += 1
        assert sum(1 for k in pk if k["direct"]) == P["tracked"]["T6_direct"]["x"], f"{pid} T6_direct numerator"
        n_checked += 1
        assert len(pk) == P["actions"]["picks_as_handler"]["n"], f"{pid} picks as handler"
        n_checked += 1
        assert len(set(doc["players"][pid]["off_poss"])) == P["tracked"]["T6_direct"]["n"], f"{pid} T6_direct denominator (possessions)"
        for s_, t_ in (("catch", sum(1 for s in shots if s["id"] in catch)), ("not", sum(1 for s in shots if s["id"] not in catch))):
            sh = P["actions"]["shots"]
            n_checked += 1
            assert (t_, len(shots)) == ((sh["catch_and_shoot"]["n"] if s_ == "catch" else sh["not_catch_and_shoot"]["n"]), sh["field_goals"]["n"]), f"{pid} {s_} shots"
        by_end: dict = defaultdict(int)
        for d in dr:
            by_end[S.label(d["endType"])] += 1
        n_checked += 1
        assert dict(sorted(by_end.items())) == P["actions"]["drives"]["by_endType"], f"{pid} drive endings"
        by_cov: dict = defaultdict(int)
        for k in pk:
            by_cov[S.label(k["handlerCover"])] += 1
        n_checked += 1
        assert dict(sorted(by_cov.items())) == P["actions"]["picks_as_handler"]["by_bhrDefType"], f"{pid} picks as handler by coverage"
    return n_checked


def reproduce(doc: dict, sc: dict, ly: dict | None = None) -> dict:
    """Rebuild, from this file's events alone, every count in scouting_<team>.json that the page links to its plays; return the counts compared.
    With the layers document, also the counts rebuilt from layers events (reproduce_layers). Raises AssertionError naming the first number that does
    not match (tests/test_evidence.py plants a failure for each family)."""
    n_checked = 0

    def same(what: str, got, want) -> None:
        nonlocal n_checked
        n_checked += 1
        assert got == want, f"{what}: rebuilt {got}, scouting_<team>.json has {want}"

    d = sc["defense"]
    for pid, P in sc["offense"]["players"].items():
        e = doc["players"][pid]
        same(f"{pid} offensive possessions", len(e["off_poss"]), P["possessions"]["offense"])
        same(f"{pid} defensive possessions", len(e["def_poss"]), P["possessions"]["defense"])
        iso = [doc["isolations"][i] for i in e["isolations"]]
        same(f"{pid} isolations", len(iso), P["actions"]["isolations"]["n"])
        tags: dict = defaultdict(int)
        for i in iso:
            for o in i["outcomes"]:
                tags[o] += 1
        same(f"{pid} isolation outcomes", dict(sorted(tags.items())), dict(sorted(P["actions"]["isolations"]["by_outcome"].items())))
        pk = d["picks_defended"]["by_defender"].get(pid)
        ball = [doc["defence"]["picks"][i] for i in e["dpicks_ball"]]
        scr = [doc["defence"]["picks"][i] for i in e["dpicks_screen"]]
        same(f"{pid} picks as ball defender", len(ball), pk["as_ball_defender"]["n"] if pk else 0)
        same(f"{pid} picks as screener's defender", len(scr), pk["as_screener_defender"]["n"] if pk else 0)
        for rows, key, field in ((ball, "as_ball_defender", "handlerCover"), (scr, "as_screener_defender", "screenerCover")):
            by: dict = defaultdict(int)
            for r in rows:
                by[S.label(r[field])] += 1
            want = (pk[key]["by_bhrDefType" if key == "as_ball_defender" else "by_scrDefType"] if pk else {})
            same(f"{pid} {key} coverages", dict(sorted(by.items())), dict(sorted(want.items())))
        co = [doc["defence"]["closeouts"][i] for i in e["closeouts"]]
        same(f"{pid} closeouts", len(co), d["closeouts"]["by_defender"].get(pid, {"n": 0})["n"])
        for field, key in (("startDistance", "start_distance"), ("touchDistance", "touch_distance"), ("endDistance", "end_distance")):
            vals = [c[field] for c in co if c[field] is not None]
            want = d["closeouts"]["by_defender"].get(pid, {}).get(key, {"n": 0})
            same(f"{pid} closeout {field} count", len(vals), want["n"])
            if vals:
                same(f"{pid} closeout {field} median", round(float(np.median(vals)), S.FLOAT_DP), want["median"])
        mg = [doc["defence"]["matchups"][i] for i in e["matchups"]]
        sw = d["matchups"]["by_defender_switch_pairs"].get(pid, {"x": 0, "n": 0})
        same(f"{pid} switch pairs", {"x": sum(1 for g in mg if len(g["defs"]) >= 2), "n": len(mg)}, sw)
    pairs: dict = defaultdict(set)
    for g in doc["defence"]["matchups"]:
        for dd in g["defs"]:
            pairs[f"{dd}|{g['off']}"].add(g["poss"])
    same("matchup pairs", {k: len(v) for k, v in sorted(pairs.items())}, {k: v["possessions"] for k, v in sorted(d["matchups"]["pairs"].items())})
    same("team switch pairs", {"x": sum(1 for g in doc["defence"]["matchups"] if len(g["defs"]) >= 2), "n": len(doc["defence"]["matchups"])}, d["matchups"]["switch_pairs"])
    same("picks defended", len(doc["defence"]["picks"]), d["picks_defended"]["n"])
    same("closeouts, team", len(doc["defence"]["closeouts"]), d["closeouts"]["team"]["n"])
    if ly is not None:
        n_checked += reproduce_layers(doc, sc, ly)
    return {"numbers_rebuilt": n_checked}


# ---------------------------------------------------------------- one team
def build_team(team_id: int, games: list, ctx: dict, at: dict | None = None) -> dict:
    """The evidence document for one team. `at` = {game: {frame: slim tracked frame}} for the closeout orientation gate (None: gate not run)."""
    C = lambda p: ctx["canon"].get(p, p) if p is not None else None  # noqa: E731
    names, _ = LY.team_roster(team_id, games, ctx)
    info0 = LY.game_data(ctx, games[0])[1]
    team_name = info0["homeTeam" if info0["homeTeam"]["teamId"] == team_id else "awayTeam"]["teamName"]
    possessions, shot_catch, isolations, dpicks, closeouts, matchups = {}, [], [], [], [], []
    off_poss: dict = defaultdict(list)
    def_poss: dict = defaultdict(list)
    orient: dict = defaultdict(list)
    poss_by_id: dict = {}
    for g in games:
        b, _ = LY.game_data(ctx, g)
        poss_of = {p["id"]: p for p in b["possessions"]}
        poss_by_id.update(poss_of)
        trans = {c["id"]: bool(c["transition"]) for c in b["chances"]}
        base = lambda r, clock: {"id": r["id"], "game": g, "period": r["period"], "clock": LY.rnd(clock), "poss": r["possessionId"],  # noqa: E731
                                 "chance": r["chanceId"], "transition": trans[r["chanceId"]]}
        for p in b["possessions"]:
            if team_id not in (p["offTeamId"], p["defTeamId"]):
                continue
            possessions[p["id"]] = {"game": g, "period": p["period"], "clock0": LY.rnd(p["startGameClock"]), "f0": int(p["startFrame"]), "off": p["offTeamId"]}
            if p["offTeamId"] == team_id:
                for pid in p["offPlayerIds"]:
                    off_poss[C(pid)].append((g, p["period"], -p["startGameClock"], p["id"]))
            else:
                for pid in p["defPlayerIds"]:
                    def_poss[C(pid)].append((g, p["period"], -p["startGameClock"], p["id"]))
        shot_catch += [s["id"] for s in b["shots"] if s["offTeamId"] == team_id and s["catchAndShoot"]]
        for i in b["isolations"]:
            if i["offTeamId"] != team_id:
                continue
            left = LY.left_for(i["offTeamId"], poss_of[i["possessionId"]])
            isolations.append(dict(base(i, i["startGameClock"]), player=C(i["ballhandlerId"]), loc=LY.page_loc("isolations", i.get("location"), left),
                                   end=LY.page_loc("isolations", i.get("endLoc"), left), frame=int(i["startFrame"]), endFrame=int(i["endFrame"]),
                                   outcomes=list(i.get("bhrOutcomes") or [])))
        for k in b["picks"]:
            if k["defTeamId"] != team_id:
                continue
            left = LY.left_for(k["offTeamId"], poss_of[k["possessionId"]])
            dpicks.append(dict(base(k, k["gameClock"]), frame=int(k["frame"]), loc=LY.page_loc("picks", k.get("location"), left),
                               handler=C(k["ballhandlerId"]), screener=C(k["screenerId"]), handlerDef=C(k["ballhandlerDefId"]), screenerDef=C(k["screenerDefId"]),
                               handlerCover=k.get("bhrDefType"), screenerCover=k.get("scrDefType"), direct=bool(k["direct"])))
        mine = [c for c in b["closeouts"] if c["defTeamId"] == team_id]
        for c in mine:
            left = LY.left_for(c["offTeamId"], poss_of[c["possessionId"]])
            closeouts.append(dict(base(c, c["startGameClock"]), frame=int(c["startFrame"]), endFrame=None if c.get("endFrame") is None else int(c["endFrame"]),
                                  touchFrame=None if c.get("touchFrame") is None else int(c["touchFrame"]),
                                  loc=LY.page_loc("closeouts", c.get("location"), False), start=LY.page_loc("closeouts", c.get("startLoc"), False),
                                  end=LY.page_loc("closeouts", c.get("endLoc"), False), touch=LY.page_loc("closeouts", c.get("touchLoc"), False),
                                  handler=C(c["ballhandlerId"]), defender=C(c["ballhandlerDefId"]), startDistance=_rnd(c.get("startDistance")),
                                  touchDistance=_rnd(c.get("touchDistance")), endDistance=_rnd(c.get("endDistance")), direct=bool(c["direct"]),
                                  action=c.get("bhrAction")))
        if at is not None:
            for f, rows in closeout_orientation_rows(mine, poss_of, at[g]).items():
                orient[f] += rows
        mrows = [m for m in b["matchups"] if poss_of[m["possessionId"]]["defTeamId"] == team_id]
        chance_of = {c["id"]: c for c in b["chances"]}
        for pos, off, defs, first, starts in matchup_rows(mrows, C):
            matchups.append({"id": f"{pos}|{off}", "game": g, "period": first["period"], "clock": LY.rnd(first["startGameClock"]), "poss": pos,
                             "chance": first["chanceId"], "transition": bool(chance_of[first["chanceId"]]["transition"]), "frame": int(first["startFrame"]),
                             "off": off, "defs": defs, "starts": {str(d): [f, LY.rnd(c)] for d, (f, c) in starts.items()}})
    for lst in (isolations, dpicks, closeouts, matchups):
        lst.sort(key=tkey)
    players = {}
    for pid in names:
        players[str(pid)] = {
            "off_poss": [t[3] for t in sorted(off_poss.get(pid, []))],
            "def_poss": [t[3] for t in sorted(def_poss.get(pid, []))],
            "isolations": [i for i, r in enumerate(isolations) if r["player"] == pid],
            "dpicks_ball": [i for i, r in enumerate(dpicks) if r["handlerDef"] == pid],
            "dpicks_screen": [i for i, r in enumerate(dpicks) if r["screenerDef"] == pid],
            "closeouts": [i for i, r in enumerate(closeouts) if r["defender"] == pid],
            "matchups": [i for i, r in enumerate(matchups) if pid in r["defs"]],
        }
    gates: dict = {}
    if at is not None:
        stats = {f: {"compared": len(r), "within_3ft": sum(1 for x in r if x["shipped"] <= EXACT_WITHIN_FT), "median_ft": LY.rnd(np.median([x["shipped"] for x in r])),
                     "y_negated_median_ft": LY.rnd(np.median([x["alt"] for x in r]))} for f, r in sorted(orient.items()) if r}
        problems = closeout_orientation_problems(orient)
        gates["closeout_orientation"] = {"groups": stats, "problems": problems}
        if problems:
            raise SystemExit("closeout orientation: " + "; ".join(problems))
    doc = {
        "meta": {"team_id": team_id, "team_name": team_name, "games": games,
                 "counts": {"shot_catch": len(shot_catch), "possessions": len(possessions), "isolations": len(isolations), "picks_defended": len(dpicks),
                            "closeouts": len(closeouts), "closeouts_without_path": sum(1 for c in closeouts if not (c["start"] and c["end"])),
                            "matchup_rows": len(matchups), "switch_rows": sum(1 for m in matchups if len(m["defs"]) >= 2)},
                 "source": "SkillCorner open basketball data (provided set only)"},
        "definitions": DEFINITIONS,
        "shot_catch": sorted(shot_catch), "possessions": possessions, "players": players, "isolations": isolations,
        "defence": {"picks": dpicks, "closeouts": closeouts, "matchups": matchups},
        "gates": gates,
    }
    if at is not None:                                     # the shipped document's own locations, held to the tracked players (not the raw tables)
        rows = shipped_location_rows(doc, poss_by_id, at, ctx["canon"])
        problems = shipped_location_problems(rows)
        gates["shipped_orientation"] = {"problems": problems, "groups": {f"{t}.{f}|{g}": {"compared": len(r), "within_3ft": sum(1 for x in r if x["shipped"] <= EXACT_WITHIN_FT),
                                                                                       "median_ft": LY.rnd(np.median([x["shipped"] for x in r])), "y_negated_median_ft": LY.rnd(np.median([x["alt"] for x in r]))}
                                                                        for (t, f, g, _), r in sorted(rows.items())}}
        if problems:
            raise SystemExit("shipped orientation: " + "; ".join(problems))
    return doc


# ---------------------------------------------------------------- driver
def tracked_frames(ctx: dict, games: list) -> dict:
    """{game: {frame: slim tracked frame}} at every closeout's start, touch and end frame, every pick's frame and every isolation's start and end (one pass over each tracking file)."""
    out = {}
    for g in games:
        b, _ = LY.game_data(ctx, g)
        wanted = {int(c[f]) for c in b["closeouts"] for f in ("startFrame", "endFrame", "touchFrame") if c.get(f) is not None}
        wanted |= {int(k["frame"]) for k in b["picks"]} | {int(i[f]) for i in b["isolations"] for f in ("startFrame", "endFrame") if i.get(f) is not None}
        at = {}
        for idx, f in RP.iter_lines(TRACKING_DIR / f"{g}_tracking_data.jsonl.gz", wanted):
            if f.get("homePlayers"):
                at[idx] = RP.slim(f)
        out[g] = at
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--teams", nargs="*", type=int, default=sorted(TEAMS))
    ap.add_argument("--out-dir", type=Path, default=OUTPUTS_DIR)
    args = ap.parse_args(argv)
    ctx = LY.build_context()
    games = sorted({g for t in args.teams for g in TEAMS[t]})
    at = tracked_frames(ctx, games)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    lines = []
    for t in args.teams:
        doc = build_team(t, TEAMS[t], ctx, at)
        sc = json.loads((OUTPUTS_DIR / f"scouting_{t}.json").read_text())
        ly = json.loads((OUTPUTS_DIR / f"layers_{t}.json").read_text())
        doc["gates"]["reproduces_scouting"] = reproduce(doc, sc, ly)
        path = args.out_dir / f"evidence_{t}.json"
        path.write_text(render(doc), encoding="utf-8")
        shown = path.resolve().relative_to(ROOT) if path.resolve().is_relative_to(ROOT) else path  # repo-relative, so a clone elsewhere writes the same report
        lines.append(f"{t} {doc['meta']['team_name']}: {doc['meta']['counts']} gates {doc['gates']} -> {shown} ({path.stat().st_size} bytes)")
    print("\n".join(lines))
    report = ROOT / "reports" / "evidence_output.txt" if args.out_dir == OUTPUTS_DIR else args.out_dir / "evidence_output.txt"
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
