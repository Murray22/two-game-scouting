#!/usr/bin/env python3
"""Layers data for the scouting page (spec: LAYERS_PLAN.md, stage L1; page: SCOUTING_SCOPE.md).

One deterministic command writes, for each team with two tracked games (Breogan 1322, Zaragoza 1331, Dreamland 1328):
  outputs/layers_<teamId>.json      every shot, drive, pass, pick and chance of the team's offence, per player and per team, with the
                                    possession log, the season shot zones (x/n) and the receivers not placed (and why)
  outputs/replay/<game>/game.json   per tracked game: the replay clips (one per possession), rosters, lineups, gates
  outputs/replay/<game>/track_p<N>.json   one per period: the packed tracking (scripts/replay_pack.py, ported from GameVibe)
  reports/layers_output.txt         the numbers the handoff quotes (written beside the outputs when --out-dir is not the default)
Run from the repo root: .venv/bin/python -I scripts/layers.py [--teams 1328 ...] [--out-dir DIR]

Frame. Event locations are already in the attack frame (the attacked basket at negative x); the receiver of a pass is read from
tracking at the pass's endFrame and rotated with `scouting.normalise` and the pass's possession `leftHoop`, the rule that
scripts/scouting.py verified against every shot (never re-derived here). Replay tracks stay RAW (as in GameVibe); each clip carries
the possession's leftHoop so the page rotates it the same way.

Gates (tests/test_layers.py proves each can fail): layer counts equal research/p_layers_precheck_output.txt; every located event lies
on the court; a drive's arrow starts at its location and ends at its endLoc; every assist chance is linked to its shot; chance
points sum to the team's final score; tracked receivers agree with the event receiver location; replay clips cover every
possession and G7 (possession points) passes; byte-identical reruns; total exported size under 60 MB (scouting_export.py).
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))
import replay_pack as RP  # noqa: E402
import scouting as S  # noqa: E402
from basketball_shot_trace.config import OUTPUTS_DIR, SOURCE_DIR, TRACKING_DIR  # noqa: E402
from basketball_shot_trace.dataset import event_bundle  # noqa: E402

normalise = S.normalise  # the orientation rule of scripts/scouting.py, reused as is
TEAMS = S.TEAMS
LAYERS = ("shots", "drives", "passes", "picks")
COORD_DP = 2
COURT_X, COURT_Y = 47.5, 25.5            # feet; a full court is 91.86 x 49.21 ft (45.9 x 24.6 from the centre); the margin covers tracking noise
# (the furthest non-inbounds location is a drive ending 47.01 ft out, a pullout behind the baseline)
# An inbounds pass is thrown from outside the lines: all 215 located passes outside 46.0 x 24.7 ft in the four games are inbounds
# passes (passerLoc out to 50.7 ft along the court, 30.2 ft across); none of the 1,538 non-inbounds passes with a location is.
INBOUNDS_X, INBOUNDS_Y = 51.0, 30.5
RECEIVER_REASONS = ("no_end_frame", "no_receiver_id", "frame_not_in_tracking", "receiver_not_in_frame")
RECEIVER_MAX_MEDIAN_FT = 3.0             # tracked receiver vs the event's own receiver location (see gates in the output)
SIZE_STOP_BYTES = 60 * 1024 * 1024       # STOP if the exported data exceeds this (LAYERS_PLAN.md)
SEASON_ZONES = ("restricted_area", "paint_non_ra", "mid_range", "corner_3", "above_break_3")
ASSIST_WINDOW_FRAMES = 125               # 5 s at 25 fps: the latest pass before a shot counts as its pass only within this
# Orientation per event table, measured (research/p_layers_orientation.py, output beside it): the tracked actor, rotated with scouting.normalise
# and the possession's leftHoop (turned for a pass by the team that does not own the possession), equals the event location to 0.00 ft in
# the page frame for every table below except these three, whose y is the mirror image when leftHoop is True.
Y_MIRRORED_TABLES = ("picks", "handoffs", "off_ball_screens")
# table -> [(location field, frame field, [actor id fields])]: the position the location is checked against (the actors' midpoint)
ORIENT_SPEC = {
    "shots": [("location", "startFrame", ["shooterId"])],
    "drives": [("location", "startFrame", ["ballhandlerId"]), ("endLoc", "endFrame", ["ballhandlerId"])],
    "passes": [("passerLoc", "startFrame", ["passerId"]), ("receiverLoc", "startFrame", ["receiverId"])],
    "picks": [("location", "frame", ["ballhandlerId", "screenerId"])],
    "handoffs": [("location", "frame", ["setterId", "receiverId"])],
    "off_ball_screens": [("location", "frame", ["cutterId", "screenerId"])],
    "touches": [("location", "startFrame", ["playerId"]), ("endLoc", "endFrame", ["playerId"])],
    "turnovers": [("location", "frame", ["turnedOverId"])],
    "isolations": [("location", "startFrame", ["ballhandlerId"]), ("endLoc", "endFrame", ["ballhandlerId"])],
    "posts": [("location", "startFrame", ["ballhandlerId"]), ("endLoc", "endFrame", ["ballhandlerId"])],
}
# Tables whose location is a tracked player's own position: at least 95 percent within 3 ft (measured: 100 percent, median 0.00 ft).
EXACT_TABLES = tuple(t for t in ORIENT_SPEC if t not in Y_MIRRORED_TABLES)
EXACT_MIN_SHARE = 0.95
# Picks, handoffs and off-ball screens are a spot between the two players, not a player: measured medians from the actors' midpoint are
# 3.18 (picks), 2.31 (handoffs), 2.22 ft (off-ball screens) in the right frame and 13 to 20 ft in the mirrored one, so the gate is a median
# just above the largest measured and a margin over the mirrored alternative.
MIDPOINT_MAX_MEDIAN_FT = 3.5
MIDPOINT_MIN_MARGIN_FT = 4.0
END_CLASS = {"shotNearBasket": "rim", "kickout": "kickout", "pullup": "pullup", "interiorPass": "interiorPass",
             "turnover": "turnover"}   # anything else (stoppage, pullout, ...) is "other"

DEFINITIONS = {
    "frame": "Locations are in the page's court frame: feet, the attacked basket at negative x, 'left' and 'right' as the event tables use "
             "them (scripts/scouting.py definitions.orientation). Each located table was checked against the tracked actors at the event "
             "frame (research/p_layers_orientation.py): shots, drives (location and endLoc), passes (passerLoc, receiverLoc), touches, "
             "turnovers, isolations and posts are in that frame as given; picks, handoffs and off-ball screens are mirrored in y in "
             "possessions whose leftHoop is True, so picks[].loc is (x, -y) there. A pass is rotated with its own team's direction "
             "(the possession's leftHoop, turned for a pass by the team that does not own the possession). The provider's pick `region` "
             "is mirrored with its location and is not exported. gates.orientation_by_table in replay/<game>/game.json holds the measured "
             "distances.",
    "events": "events[layer] holds every event of the team's offence in its two tracked games, once; players[id][layer] lists indices "
              "into it (shots: the shooter; drives: the ballhandler; passes: the passer, self-passes left out (players[id].self_passes); "
              "picks: the ballhandler; screens: picks as the screener). An event without a location has loc null and is counted, not drawn.",
    "self_passes": "selfPass is true when the passer is the receiver (27 in the three teams): the provider cuts one possession of the ball "
                   "by one player in two. They stay in events.passes (so the pre-check's 523 holds) but are not counted as passes and "
                   "get no arrow; meta.counts.passes shows both numbers.",
    "ids": "Canonical player ids (player_id_aliases.csv), as in scouting_<team>.json.",
    "pass_receivers": "recv: the receiver's tracked (x, y) at the pass's endFrame in the page frame; null when not found, then "
                      "receivers_not_placed names the reason: no_end_frame (the pass has no endFrame), no_receiver_id, "
                      "frame_not_in_tracking (the endFrame is not a live tracked frame), receiver_not_in_frame. recvEvent is the "
                      "event table's own receiverLoc, kept only for the agreement gate and as a cross-check.",
    "assists": "assist (on the pass) and the shot's assisted ring come from the provider's `assisted` flag on the shot, never from the link. "
               "The link (pass.shot, shotMade, scoredOffPass, passerAgrees) is the arrow's pass: for a shot with assistOpp or assisted, the "
               "latest completed non-self pass received by the shooter in the same possession ending 0 to 125 frames (5 s) before the shot's "
               "startFrame; when the shot names another passer only that passer's passes count; a pass links one shot (the first). "
               "assistOpp is the provider's flag on the pass (66, 74, 80 in the pre-check, self-passes included). assist_link_notes lists "
               "every shot where the link needs a word: shot_names_shooter (the shot row names the shooter as passer), "
               "assisted_without_pass (provider-assisted, no pass in 5 s: a put-back), assistOpp_without_pass.",
    "chances": "Every chance of the team's offence (offTeamId == team). pts = made shots (2 or 3) and made free throws of the chance, "
               "from events; ptsProvider is the provider's ptsScored. poss is the possession (its replay clip id in replay/<game>/). "
               "frames = packed replay frames inside the chance (0: the tracking has none, so the page cannot replay the chance itself; its possession clip still plays). "
               "on lists the offence's players on court at any time in the chance. transition and usable are the provider's flags; "
               "'half-court' in the page's filter means transition false.",
    "possession_log": "players[id].chances: one row per chance he was on court for (his id in offPlayerIds), with the indices of his "
                      "own shots, drives, passes, picks and screens in that chance.",
    "season_zones": "From acb_shotsaggregates_20252026.csv (same row choice as scouting.py): zones[zone] = {x: makes, n: attempts} for "
                    "restricted_area, paint_non_ra, mid_range, corner_3, above_break_3; attempts = {x: makes, n: attempts} for all "
                    "his season attempts (zones left out here: backcourt, far, other). null when he has no season shots row.",
    "drive_end": "endClass maps endType: shotNearBasket -> rim, kickout, pullup, interiorPass, turnover; everything else -> other.",
    "replay": "replay/<game>/game.json + track_p<N>.json: every possession of the game is a clip (f0..f1 frame indices, 1.5 s tail "
              "after its last event). Packed every third frame (8.33 fps), raw tracking coordinates; rotate with leftHoop. The ball "
              "position is predicted by SkillCorner, not detected (bit 10 of each frame's mask says when it was seen).",
}


class SizeStop(Exception):
    pass


def check_size(total_bytes: int) -> None:
    if total_bytes > SIZE_STOP_BYTES:
        raise SizeStop(f"exported data is {total_bytes / 1024 / 1024:.1f} MB, over the {SIZE_STOP_BYTES // 1024 // 1024} MB stop")


def rnd(v) -> float:
    return round(float(v), COORD_DP) + 0.0


def pt(v):
    return None if not v else [rnd(v[0]), rnd(v[1])]


def render(doc) -> str:
    return json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"


# ---------------------------------------------------------------- pieces under test
def place_receiver(frame, receiver_id, left_hoop: bool, canon: dict):
    """(page-frame [x, y] of the receiver at `frame`, None) or (None, reason)."""
    if receiver_id is None:
        return None, "no_receiver_id"
    if frame is None:
        return None, "frame_not_in_tracking"
    want = canon.get(receiver_id, receiver_id)
    for side in ("homePlayers", "awayPlayers"):
        for p in frame.get(side) or []:
            if canon.get(p["playerId"], p["playerId"]) == want and p.get("xyz"):
                x, y = normalise(float(p["xyz"][0]), float(p["xyz"][1]), left_hoop)
                return [rnd(x), rnd(y)], None
    return None, "receiver_not_in_frame"


def left_for(team_id, poss: dict) -> bool:
    """The page-frame rotation flag for an event by `team_id` in possession `poss`: the possession's leftHoop, turned for a team that is
    not the possession's offence (12 passes: a jump ball, a pass after a change of possession, an inbound across the boundary)."""
    return bool(poss["leftHoop"]) if team_id == poss["offTeamId"] else not bool(poss["leftHoop"])


def page_loc(table: str, loc, left: bool):
    """An event location of `table` in the page frame (rounded [x, y]), or None."""
    if not loc:
        return None
    y = float(loc[1])
    if left and table in Y_MIRRORED_TABLES:
        y = -y
    return [rnd(loc[0]), rnd(y)]


def is_self_pass(p: dict) -> bool:
    return p.get("receiverId") is not None and p["passerId"] == p["receiverId"]


def chance_points(shots: list, free_throws: list) -> dict:
    """{chanceId: {offTeamId: points}} from made shots and made free throws."""
    out: dict = defaultdict(lambda: defaultdict(int))
    for s in shots:
        if s["outcome"] is True:
            out[s["chanceId"]][s["offTeamId"]] += 3 if s["three"] else 2
    for f in free_throws:
        if f["outcome"] is True:
            out[f["chanceId"]][f["offTeamId"]] += 1
    return {k: dict(v) for k, v in out.items()}


def link_assists(passes: list, shots: list, window: int = ASSIST_WINDOW_FRAMES) -> dict:
    """{"links": {passId: {shot, made, assisted, passerAgrees}}, "notes": [{shot, reason, ...}]}.

    For each shot with assistOpp or assisted (in start order): the latest completed non-self pass received by the shooter, in the same
    possession, ending 0 to `window` frames before the shot; if the shot names a passer other than the shooter only that passer's passes
    count; a pass links one shot. Whether the shot is assisted is the provider's `assisted` flag, not this link."""
    links: dict = {}
    notes: list = []
    for s in sorted((s for s in shots if s.get("assistOpp") or s.get("assisted")), key=lambda s: (s["startFrame"], s["id"])):
        named = s.get("passerId")
        other = named is not None and named != s["shooterId"]
        cands = [p for p in passes if p["id"] not in links and p.get("complete") and p["receiverId"] == s["shooterId"]
                 and p["passerId"] != p["receiverId"] and p["possessionId"] == s["possessionId"] and p["endFrame"] is not None
                 and 0 <= s["startFrame"] - p["endFrame"] <= window and (not other or p["passerId"] == named)]
        if not cands:
            notes.append({"shot": s["id"], "reason": "assisted_without_pass" if s.get("assisted") else "assistOpp_without_pass"})
            continue
        best = max(cands, key=lambda p: (p["endFrame"], p["id"]))
        links[best["id"]] = {"shot": s["id"], "made": s["outcome"] is True, "assisted": s.get("assisted") is True,
                             "passerAgrees": best["passerId"] == named}
        if named == s["shooterId"]:
            notes.append({"shot": s["id"], "reason": "shot_names_shooter", "pass": best["id"]})
        elif named is None:
            notes.append({"shot": s["id"], "reason": "shot_names_no_passer", "pass": best["id"]})
    return {"links": links, "notes": notes}


# ---------------------------------------------------------------- orientation of every located table
def orientation_rows(ev: dict, at: dict) -> dict:
    """{(table, field, 'left'|'right'): [{shipped, alt}]}: the distance from the location as this build ships it (page_loc) to the tracked
    actors' midpoint at the event frame, and the same for the y-negated location (the mirror alternative). Events whose actors are not all
    in a live tracked frame are left out."""
    poss = {p["id"]: p for p in ev["possessions"]}
    rows: dict = defaultdict(list)
    for table, specs in ORIENT_SPEC.items():
        for e in ev[table]:
            p = poss[e["possessionId"]]
            left = left_for(e["offTeamId"], p)
            for loc_field, frame_field, actors in specs:
                loc, fr = e.get(loc_field), e.get(frame_field)
                frame = at.get(int(fr)) if fr is not None else None
                if not loc or frame is None:
                    continue
                pos = []
                for a in actors:
                    for side in ("homePlayers", "awayPlayers"):
                        pos += [normalise(float(q["xyz"][0]), float(q["xyz"][1]), left) for q in frame[side] if q["playerId"] == e.get(a)]
                if len(pos) != len(actors):
                    continue
                mx, my = sum(q[0] for q in pos) / len(pos), sum(q[1] for q in pos) / len(pos)
                shipped = page_loc(table, loc, left)
                rows[(table, loc_field, "left" if left else "right")].append(
                    {"shipped": float(np.hypot(shipped[0] - mx, shipped[1] - my)), "alt": float(np.hypot(shipped[0] - mx, -shipped[1] - my))})
    return rows


def orientation_stats(rows: dict) -> dict:
    out = {}
    for (table, field, group), r in sorted(rows.items()):
        sh = [x["shipped"] for x in r]
        out[f"{table}.{field}|{group}"] = {"table": table, "n": len(r), "median_ft": rnd(np.median(sh)),
                                           "within_3ft": S.xn(sum(1 for d in sh if d <= 3.0), len(sh)),
                                           "y_negated_median_ft": rnd(np.median([x["alt"] for x in r]))}
    return out


def orientation_problems(rows: dict) -> list:
    """Groups whose shipped frame is not the tracked one: an exact table (a player's own position) under EXACT_MIN_SHARE within 3 ft;
    a midpoint table (picks, handoffs, off-ball screens) with a median over MIDPOINT_MAX_MEDIAN_FT or not MIDPOINT_MIN_MARGIN_FT better
    than its y-negated alternative."""
    bad = []
    for key, v in orientation_stats(rows).items():
        if v["table"] in EXACT_TABLES:
            if v["within_3ft"]["x"] < EXACT_MIN_SHARE * v["within_3ft"]["n"]:
                bad.append(f"{key}: {v['within_3ft']['x']} of {v['within_3ft']['n']} within 3 ft, median {v['median_ft']} ft")
        elif v["median_ft"] > MIDPOINT_MAX_MEDIAN_FT or v["y_negated_median_ft"] < v["median_ft"] + MIDPOINT_MIN_MARGIN_FT:
            bad.append(f"{key}: median {v['median_ft']} ft against {v['y_negated_median_ft']} ft with y negated")
    return bad


def off_court(rows: list) -> list:
    """Ids of events with any drawn location (loc, end, recv, recvEvent) outside the court; an inbounds pass gets the out-of-bounds
    margin (INBOUNDS_X, INBOUNDS_Y), nothing else does."""
    bad = []
    for r in rows:
        mx, my = (INBOUNDS_X, INBOUNDS_Y) if r.get("inbounds") else (COURT_X, COURT_Y)
        for k in ("loc", "end", "recv", "recvEvent"):
            v = r.get(k)
            if v and (abs(v[0]) > mx or abs(v[1]) > my):
                bad.append(r["id"])
                break
    return bad


# ---------------------------------------------------------------- context
def build_context(source_dir: Path = SOURCE_DIR) -> dict:
    canon, alias_names = S.load_aliases(source_dir)
    season, _ = S.load_season(source_dir, canon)
    matches = {int(m["id"]): m for m in json.loads((source_dir / "data" / "matches.json").read_text())}
    return {"canon": canon, "alias_names": alias_names, "season": season, "matches": matches, "bundles": {}, "infos": {}}


def game_data(ctx: dict, g: int) -> tuple[dict, dict]:
    if g not in ctx["bundles"]:
        ctx["bundles"][g] = event_bundle(SOURCE_DIR, g)
        ctx["infos"][g] = S.read_game_info(SOURCE_DIR, g)
    return ctx["bundles"][g], ctx["infos"][g]


# ---------------------------------------------------------------- one tracking pass per game: receivers, G2 samples, packed replay
def scan_game(g: int, ctx: dict, tracking_dir: Path = TRACKING_DIR) -> dict:
    ev, info = game_data(ctx, g)
    home_id = info["homeTeam"]["teamId"]
    wanted = {p["endFrame"] for p in ev["passes"] if p["endFrame"] is not None} | {int(s["startFrame"]) for s in ev["shots"]}
    wanted |= {int(e[ff]) for t, specs in ORIENT_SPEC.items() for e in ev[t] for _, ff, _ in specs if e.get(ff) is not None}
    kept: dict[int, list] = defaultdict(list)
    at: dict[int, dict] = {}
    live_periods: set = set()
    tracked_ids: set = set()
    bad_lineups = 0
    for idx, f in RP.iter_lines(tracking_dir / f"{g}_tracking_data.jsonl.gz", wanted):
        if not f.get("homePlayers"):
            continue
        s = RP.slim(f)
        live_periods.add(f["period"])
        if idx % RP.KEEP_EVERY == 0:
            tracked_ids |= {p["playerId"] for p in s["homePlayers"] + s["awayPlayers"]}
            if len(s["homePlayers"]) != 5 or len(s["awayPlayers"]) != 5:
                bad_lineups += 1
            kept[f["period"]].append(s)
        if idx in wanted:
            at[idx] = s
    return {"kept": dict(kept), "at": at, "live_periods": live_periods, "tracked_ids": tracked_ids, "bad_lineups": bad_lineups,
            "home_id": home_id}


def build_replay(g: int, ctx: dict, scan: dict) -> tuple[dict, dict]:
    """(game.json document, {period: packed track}) with the GameVibe gates G1, G2, G5, G6, G7 and the clip coverage gate."""
    ev, info = game_data(ctx, g)
    home_id = scan["home_id"]
    match = ctx["matches"][g]
    gates = {"G1 score": RP.check_score(ev, match, home_id)}
    roster = {}
    for side, key in (("H", "homeTeam"), ("A", "awayTeam")):
        for p in info[key]["players"]:
            roster[p["playerId"]] = {"name": f"{p['firstName']} {p['lastName']}".strip(), "jersey": p["jersey"], "team": side,
                                     "cid": ctx["canon"].get(p["playerId"], p["playerId"])}
    unknown = sorted(scan["tracked_ids"] - roster.keys())
    gates["G5 players"] = {"tracked": len(scan["tracked_ids"]), "unknown": unknown}
    if unknown:
        raise RP.GateFailure(f"G5 players: not on a roster: {unknown}")
    gates["G6 five a side"] = {"kept_frames": sum(len(v) for v in scan["kept"].values()), "not_5v5": scan["bad_lineups"]}
    if scan["bad_lineups"]:
        raise RP.GateFailure(f"G6 five a side: {scan['bad_lineups']} kept frames without 5 v 5")
    samples = []
    for s in ev["shots"]:
        if not s.get("location"):
            continue
        fr = scan["at"].get(int(s["startFrame"]))
        raw_x = None
        if fr:
            me = next((p for p in fr["homePlayers"] + fr["awayPlayers"] if p["playerId"] == s["shooterId"]), None)
            raw_x = None if me is None else me["xyz"][0]
        samples.append({"period": s["period"], "team": RP.side_of(s["offTeamId"], home_id), "x": s["location"][0], "raw_x": raw_x})
    home_neg = RP.check_g2(samples, scan["live_periods"])
    gates["G2 orientation"] = {str(p): ("home attacks left" if v else "home attacks right") for p, v in home_neg.items()}
    gates["G7 possessions"] = RP.check_g7(ev)
    orows = orientation_rows(ev, scan["at"])
    gates["orientation_by_table"] = {"groups": orientation_stats(orows), "problems": orientation_problems(orows)}
    if gates["orientation_by_table"]["problems"]:
        raise RP.GateFailure("orientation by table: " + "; ".join(gates["orientation_by_table"]["problems"]))
    clips = RP.possession_clips(ev, home_id)
    wrong = [c["id"] for c in clips if c["period"] in home_neg and c["leftHoop"] != (home_neg[c["period"]] == (c["team"] == "H"))]
    gates["leftHoop vs G2"] = {"possessions": len(clips), "mismatches": wrong}
    if wrong:
        raise RP.GateFailure(f"leftHoop disagrees with the G2 orientation on {len(wrong)} possessions")
    lineup_index: dict = {}
    periods = {p: RP.pack_period(scan["kept"][p], lineup_index) for p in sorted(scan["kept"])}
    kept_idx = {p: [f["frameIdx"] for f in v] for p, v in scan["kept"].items()}
    unc = RP.uncovered_clips(clips, kept_idx)
    gates["clip_coverage"] = {"clips": len(clips), "uncovered": unc, "min_frames": RP.COVERAGE_MIN_FRAMES,
                              "kept_frames": {str(p): len(v) for p, v in sorted(kept_idx.items())}}
    if unc:
        raise RP.GateFailure(f"clip coverage: {len(unc)} possessions without tracked frames: {unc[:5]}")
    doc = {
        "game": g, "date": match["date_time"][:10], "competition": f"{info['competitionName']} {info['seasonName']}",
        "home": {"id": home_id, "name": info["homeTeam"]["teamName"], "score": match["home_score"]},
        "away": {"id": info["awayTeam"]["teamId"], "name": info["awayTeam"]["teamName"], "score": match["away_score"]},
        "players": {str(k): v for k, v in sorted(roster.items())},
        "lineups": [[list(h), list(a)] for (h, a), _ in sorted(lineup_index.items(), key=lambda kv: kv[1])],
        "periods": sorted(periods), "homeAttacksLeft": {str(p): v for p, v in home_neg.items()},
        "possessions": clips, "gates": gates, "fps": RP.FPS / RP.KEEP_EVERY, "tailFrames": RP.CLIP_TAIL_FRAMES,
        "ballNote": "The ball position is predicted by SkillCorner (about 1.8 ft error), not detected; mask bit 10 marks frames where it was seen.",
        "credit": "Packing and gates ported from the GameVibe basketball explorer build_game.py; SkillCorner Open Data (basketball), MIT licence",
    }
    return doc, periods


# ---------------------------------------------------------------- one team
def team_roster(team_id: int, games: list, ctx: dict) -> tuple[dict, dict]:
    """{canonical id: name}, {canonical id: set of raw ids}: every player on the team's game_data roster plus lineup ids (as
    scouting.py's team_players definition)."""
    canon, alias_names = ctx["canon"], ctx["alias_names"]
    C = lambda p: canon.get(p, p)  # noqa: E731
    roster, raw = {}, defaultdict(set)
    for g in games:
        b, info = game_data(ctx, g)
        side = "homeTeam" if info["homeTeam"]["teamId"] == team_id else "awayTeam"
        for p in info[side]["players"]:
            roster.setdefault(C(p["playerId"]), f"{p['firstName']} {p['lastName']}")
            raw[C(p["playerId"])].add(p["playerId"])
        for poss in b["possessions"]:
            for key, tid in (("offPlayerIds", poss["offTeamId"]), ("defPlayerIds", poss["defTeamId"])):
                if tid == team_id:
                    for pid in poss[key]:
                        raw[C(pid)].add(pid)
    for cid in raw:
        roster.setdefault(cid, f"player {cid}")
    return {cid: alias_names.get(cid, roster[cid]) for cid in sorted(roster)}, raw


def season_zones(rows: list | None) -> dict | None:
    if not rows:
        return None
    zones = {z: S.xn(S.sumcol(rows, f"zone_{z}_mades"), S.sumcol(rows, f"zone_{z}_attempts")) for z in SEASON_ZONES}
    return {"games_played": S.sumcol(rows, "games_played"), "attempts": S.xn(S.sumcol(rows, "mades"), S.sumcol(rows, "attempts")),
            "zones": zones}


def build_team(team_id: int, games: list, ctx: dict, scans: dict) -> dict:
    C = lambda p: ctx["canon"].get(p, p) if p is not None else None  # noqa: E731
    names, _ = team_roster(team_id, games, ctx)
    info0 = game_data(ctx, games[0])[1]
    team_name = info0["homeTeam" if info0["homeTeam"]["teamId"] == team_id else "awayTeam"]["teamName"]
    events = {k: [] for k in LAYERS}
    chances, ev_chance = [], {}
    not_placed = []
    cmp_dist, rel_dist = [], []
    notes = []
    for g in games:
        b, info = game_data(ctx, g)
        poss_of = {p["id"]: p for p in b["possessions"]}
        transition = {c["id"]: bool(c["transition"]) for c in b["chances"]}
        linked = link_assists([p for p in b["passes"] if p["offTeamId"] == team_id], [s for s in b["shots"] if s["offTeamId"] == team_id])
        links = linked["links"]
        notes.extend(dict(n, game=g) for n in linked["notes"])
        cpts = chance_points([s for s in b["shots"] if s["offTeamId"] == team_id], [f for f in b["free_throws"] if f["offTeamId"] == team_id])
        base = lambda r, clock: {"id": r["id"], "game": g, "period": r["period"], "clock": rnd(clock),  # noqa: E731
                                 "poss": r["possessionId"], "chance": r["chanceId"], "transition": transition[r["chanceId"]]}
        for s in b["shots"]:
            if s["offTeamId"] != team_id:
                continue
            events["shots"].append(dict(base(s, s["startGameClock"]), player=C(s["shooterId"]), loc=pt(s.get("location")), frame=int(s["startFrame"]),
                                        made=s["outcome"] is True, three=bool(s["three"]), assisted=bool(s["assisted"]),
                                        assistOpp=bool(s["assistOpp"]), passer=C(s["passerId"]), region=s.get("region"),
                                        type=s.get("complexShotType"), dist=rnd(s["distance"]) if s.get("distance") is not None else None,
                                        contest=s.get("contestLevel")))
        for d in b["drives"]:
            if d["offTeamId"] != team_id:
                continue
            events["drives"].append(dict(base(d, d["startGameClock"]), player=C(d["ballhandlerId"]), loc=pt(d.get("location")), end=pt(d.get("endLoc")),
                                         frame=int(d["startFrame"]), endFrame=int(d["endFrame"]), endType=d.get("endType"),
                                         endClass=END_CLASS.get(d.get("endType"), "other"), category=d.get("category"),
                                         direction=d.get("direction"), direct=bool(d["direct"]), blowby=bool(d["blowby"]),
                                         outcomes=list(d.get("bhrOutcomes") or [])))
        for p in b["passes"]:
            if p["offTeamId"] != team_id:
                continue
            left = left_for(p["offTeamId"], poss_of[p["possessionId"]])   # the passing team's own direction
            recv, reason = None, None
            if p["endFrame"] is None:
                reason = "no_end_frame"
            else:
                recv, reason = place_receiver(scans[g]["at"].get(int(p["endFrame"])), p["receiverId"], left, ctx["canon"])
            if reason:
                not_placed.append({"id": p["id"], "game": g, "reason": reason})
            if recv and p.get("receiverLoc"):
                cmp_dist.append(float(np.hypot(recv[0] - p["receiverLoc"][0], recv[1] - p["receiverLoc"][1])))
            at_release, _ = place_receiver(scans[g]["at"].get(int(p["startFrame"])), p["receiverId"], left, ctx["canon"])
            if at_release and p.get("receiverLoc"):   # receiverLoc is the receiver's position at release (data dictionary)
                rel_dist.append(float(np.hypot(at_release[0] - p["receiverLoc"][0], at_release[1] - p["receiverLoc"][1])))
            link = links.get(p["id"])
            events["passes"].append(dict(base(p, p["startGameClock"]), player=C(p["passerId"]), receiver=C(p["receiverId"]), loc=pt(p.get("passerLoc")),
                                         recv=recv, recvEvent=pt(p.get("receiverLoc")), frame=int(p["startFrame"]),
                                         endFrame=None if p["endFrame"] is None else int(p["endFrame"]), complete=bool(p["complete"]),
                                         turnover=bool(p["turnover"]), ledToShot=bool(p["ledToShot"]), assistOpp=bool(p["assistOpp"]),
                                         inbounds=bool(p["inbounds"]), selfPass=is_self_pass(p), shot=link["shot"] if link else None,
                                         shotMade=link["made"] if link else None, scoredOffPass=bool(link and link["made"]),
                                         assist=bool(link and link["made"] and link["assisted"]),
                                         passerAgrees=link["passerAgrees"] if link else None))
        for k in b["picks"]:
            if k["offTeamId"] != team_id:
                continue
            events["picks"].append(dict(base(k, k["gameClock"]), player=C(k["ballhandlerId"]), handler=C(k["ballhandlerId"]), screener=C(k["screenerId"]),
                                        loc=page_loc("picks", k.get("location"), left_for(k["offTeamId"], poss_of[k["possessionId"]])),
                                        frame=int(k["frame"]), handlerCover=k.get("bhrDefType"), screenerCover=k.get("scrDefType"),
                                        direct=bool(k["direct"]), spot=k.get("locationType"), outcomes=list(k.get("bhrOutcomes") or []),
                                        handoffPick=bool(k.get("handoffPick"))))
        for c in b["chances"]:
            if c["offTeamId"] != team_id:
                continue
            chances.append({"id": c["id"], "game": g, "period": c["period"], "poss": c["possessionId"],
                            "clock0": rnd(c["startGameClock"]), "clock1": rnd(c["endGameClock"]), "f0": int(c["startFrame"]), "f1": int(c["endFrame"]),
                            "start": c["startType"], "outcome": c["outcome"], "transition": bool(c["transition"]), "usable": bool(c["usable"]),
                            "pts": cpts.get(c["id"], {}).get(team_id, 0), "ptsProvider": int(c["ptsScored"]),
                            "frames": sum(1 for f in scans[g]["kept"].get(c["period"], []) if c["startFrame"] <= f["frameIdx"] <= c["endFrame"]),
                            "on": sorted(C(p) for p in c["offPlayerIds"])})
    for layer in LAYERS:
        events[layer].sort(key=lambda r: (r["game"], r["period"], -r["clock"], r["id"]))
    chances.sort(key=lambda c: (c["game"], c["period"], -c["clock0"], c["id"]))
    idx_of = {layer: {r["id"]: i for i, r in enumerate(events[layer])} for layer in LAYERS}
    season = ctx["season"]["shots"]
    players = {}
    for pid, name in names.items():
        mine = {"shots": [], "drives": [], "passes": [], "picks": [], "screens": [], "self_passes": []}
        for layer in LAYERS:
            mine[layer] = [i for i, r in enumerate(events[layer]) if r["player"] == pid and not (layer == "passes" and r["selfPass"])]
        mine["self_passes"] = [i for i, r in enumerate(events["passes"]) if r["player"] == pid and r["selfPass"]]
        mine["screens"] = [i for i, r in enumerate(events["picks"]) if r["screener"] == pid]
        rows = []
        for c in chances:
            if pid not in c["on"]:
                continue
            row = {"c": c["id"]}
            for layer in LAYERS:
                hit = [i for i in mine[layer] if events[layer][i]["chance"] == c["id"]]
                if hit:
                    row[layer] = hit
            hit = [i for i in mine["screens"] if events["picks"][i]["chance"] == c["id"]]
            if hit:
                row["screens"] = hit
            rows.append(row)
        players[str(pid)] = dict(mine, name=name, chances=rows, season_zones=season_zones(season.get(pid)))
    meta_counts = {
        "shots": {"events": len(events["shots"]), "located": sum(1 for r in events["shots"] if r["loc"])},
        "drives": {"events": len(events["drives"]), "located": sum(1 for r in events["drives"] if r["loc"]),
                   "with_end": sum(1 for r in events["drives"] if r["end"])},
        "passes": {"events": len(events["passes"]), "located": sum(1 for r in events["passes"] if r["loc"]),
                   "self_passes": sum(1 for r in events["passes"] if r["selfPass"]),
                   "non_self": sum(1 for r in events["passes"] if not r["selfPass"]),
                   "non_self_located": sum(1 for r in events["passes"] if not r["selfPass"] and r["loc"]),
                   "with_endFrame": sum(1 for r in events["passes"] if r["endFrame"] is not None),
                   "receivers_placed": sum(1 for r in events["passes"] if r["recv"]),
                   "non_self_arrows": sum(1 for r in events["passes"] if not r["selfPass"] and r["loc"] and r["recv"]),
                   "assist_opportunities": sum(1 for r in events["passes"] if r["assistOpp"]),
                   "assist_opportunities_non_self": sum(1 for r in events["passes"] if r["assistOpp"] and not r["selfPass"]),
                   "linked_to_a_shot": sum(1 for r in events["passes"] if r["shot"]),
                   "scored_off_pass": sum(1 for r in events["passes"] if r["scoredOffPass"]),
                   "assists": sum(1 for r in events["passes"] if r["assist"])},
        "shots_provider_assisted": {"made": sum(1 for r in events["shots"] if r["assisted"] and r["made"]),
                                    "linked_to_a_pass": sum(1 for r in events["passes"] if r["assist"]),
                                    "without_a_pass_in_5s": sum(1 for n in notes if n["reason"] == "assisted_without_pass")},
        "picks": {"events": len(events["picks"]), "located": sum(1 for r in events["picks"] if r["loc"])},
        "chances": {"events": len(chances), "without_replay_frames": sum(1 for c in chances if c["frames"] == 0)},
    }
    bad = off_court([r for layer in LAYERS for r in events[layer]])
    if bad:
        raise SystemExit(f"events off the court: {bad[:5]}")
    d = np.array(cmp_dist) if cmp_dist else np.array([np.inf])
    gate = {"compared": int(len(cmp_dist)), "median_ft": rnd(np.median(d)), "p90_ft": rnd(np.percentile(d, 90)),
            "over_10ft": int((d > 10).sum())}
    if not cmp_dist or gate["median_ft"] >= RECEIVER_MAX_MEDIAN_FT:
        raise SystemExit(f"receiver gate failed: {gate}")
    r = np.array(rel_dist) if rel_dist else np.array([np.inf])
    gate_rel = {"compared": int(len(rel_dist)), "median_ft": rnd(np.median(r)), "max_ft": rnd(r.max()), "over_3ft": int((r > 3.0).sum())}
    if not rel_dist or gate_rel["over_3ft"]:
        raise SystemExit(f"receiver at release gate failed: {gate_rel}")
    reasons = Counter(m["reason"] for m in not_placed)
    return {
        "meta": {"team_id": team_id, "team_name": team_name,
                 "games": games, "counts": meta_counts, "receivers_not_placed_by_reason": dict(sorted(reasons.items())),
                 "assist_link_notes_by_reason": dict(sorted(Counter(n["reason"] for n in notes).items())),
                 "replay": {str(g): f"replay/{g}/game.json" for g in games},
                 "source": "SkillCorner open basketball data (provided set only); season: acb_shotsaggregates_20252026.csv"},
        "definitions": DEFINITIONS,
        "events": events, "chances": chances, "players": players,
        "receivers_not_placed": sorted(not_placed, key=lambda m: m["id"]),
        "assist_link_notes": sorted(notes, key=lambda n: n["shot"]),
        "gates": {"receiver_at_end_vs_event_location": gate, "receiver_at_release_vs_event_location": gate_rel},
    }


# ---------------------------------------------------------------- driver
def report_lines(docs: dict, replays: dict) -> list:
    out = []
    for t, doc in docs.items():
        m = doc["meta"]
        out.append(f"== {m['team_name']} ({t}) games {m['games']}")
        for layer, c in m["counts"].items():
            out.append(f"  {layer}: {c}")
        out.append(f"  assist link notes: {m['assist_link_notes_by_reason']}")
        out.append(f"  receivers not placed: {len(doc['receivers_not_placed'])} {m['receivers_not_placed_by_reason']}")
        out.append(f"  gates: {doc['gates']}")
        top = {layer: sorted(((int(p), len(v[layer])) for p, v in doc["players"].items()), key=lambda x: (-x[1], x[0]))[:3] for layer in LAYERS}
        for layer, v in top.items():
            out.append(f"  top {layer}: {v}")
        out.append(f"  players {len(doc['players'])}, with season shot zones {sum(1 for p in doc['players'].values() if p['season_zones'])}")
    for g, doc in sorted(replays.items()):
        gt = doc["gates"]
        for key, v in doc["gates"]["orientation_by_table"]["groups"].items():
            out.append(f"  orientation {g} {key}: n {v['n']}, median {v['median_ft']} ft, within 3 ft {v['within_3ft']['x']}/{v['within_3ft']['n']}, y negated median {v['y_negated_median_ft']} ft")
        out.append(f"== replay {g}: clips {len(doc['possessions'])}, periods {doc['periods']}, G7 {gt['G7 possessions']}, "
                   f"G1 {gt['G1 score']}, G2 {gt['G2 orientation']}, coverage uncovered {gt['clip_coverage']['uncovered']}, kept {gt['clip_coverage']['kept_frames']}")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--teams", nargs="*", type=int, default=sorted(TEAMS))
    ap.add_argument("--out-dir", type=Path, default=OUTPUTS_DIR)
    ap.add_argument("--report", type=Path, default=None, help="default: reports/layers_output.txt for the default out dir, else <out-dir>/layers_output.txt")
    args = ap.parse_args(argv)
    ctx = build_context()
    games = sorted({g for t in args.teams for g in TEAMS[t]})
    scans, replays = {}, {}
    args.out_dir.mkdir(parents=True, exist_ok=True)
    total = 0
    for g in games:
        scans[g] = scan_game(g, ctx)
        doc, periods = build_replay(g, ctx, scans[g])
        replays[g] = doc
        d = args.out_dir / "replay" / str(g)
        d.mkdir(parents=True, exist_ok=True)
        (d / "game.json").write_text(render(doc), encoding="utf-8")
        for p, packed in periods.items():
            (d / f"track_p{p}.json").write_text(render(packed), encoding="utf-8")
        total += sum(f.stat().st_size for f in d.iterdir())
    docs = {}
    for t in args.teams:
        docs[t] = build_team(t, TEAMS[t], ctx, scans)
        path = args.out_dir / f"layers_{t}.json"
        path.write_text(render(docs[t]), encoding="utf-8")
        total += path.stat().st_size
        print(f"{t} {docs[t]['meta']['team_name']}: {docs[t]['meta']['counts']} -> {path}")
    lines = report_lines(docs, replays) + [f"total written: {total} bytes ({total / 1024 / 1024:.2f} MB)"]
    report = args.report or ((ROOT / "reports" / "layers_output.txt") if args.out_dir == OUTPUTS_DIR else args.out_dir / "layers_output.txt")
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[-4:]))
    check_size(total)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
