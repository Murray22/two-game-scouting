"""Replay packing for the scouting layers (LAYERS_PLAN.md, stage L1).

Ported from the GameVibe basketball explorer's `build_game.py` (game-lab/basketball-explorer/build/, the author's own code,
reused here under this repository's MIT licence): the frame packing (8.33 fps, every third frame of the 25 fps tracking, base64
int16 rows), the clip rule (one clip per possession, first frame to its last event plus a 1.5 s tail) and the gates G1 (score from
events equals the final score), G2 (which hoop each side attacks, from the shooters' raw positions), G5 (every tracked player is
on a roster), G6 (five a side) and G7 (every event belongs to a possession and its points equal the provider's). What is new
here: only the gates and clips this build needs, a single tracking pass, a clip coverage gate, and the possession's own `leftHoop`
flag carried on every clip (cross-checked against G2) so the page can rotate a clip into the half-court frame with
`scouting.normalise`.

Coordinates in the packed tracks are the RAW tracking frame (as in GameVibe); rotate with scouting.normalise(x, y, clip.leftHoop).
Standard library only.
"""
from __future__ import annotations

import base64
import gzip
import json
import struct
from collections import Counter, defaultdict
from pathlib import Path

FPS = 25
KEEP_EVERY = 3                 # 25 fps -> 8.33 fps; the page interpolates between frames
NO_VALUE = -32768              # int16 sentinel for a missing value
CLIP_TAIL_FRAMES = 38          # 1.5 s after a possession's last event, so a make or a rebound lands on screen
COVERAGE_MIN_FRAMES = 8        # a clip needs at least this many packed frames (about 1 s; see uncovered_clips)

# Event tables whose rows carry a possessionId (the families GameVibe plots), and the field naming each row's frame.
POSSESSION_TABLES = ("shots", "free_throws", "rebounds", "turnovers", "fouls", "picks", "drives", "closeouts",
                     "isolations", "handoffs", "posts", "off_ball_screens")


class GateFailure(Exception):
    pass


def iter_lines(path: Path, wanted: set, keep_every: int = KEEP_EVERY):
    """Yield (frameIdx, record) for frames that are kept (every `keep_every`) or in `wanted`. The frame index is read from the line's
    prefix so other lines are never parsed."""
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            if line.startswith('{"frameIdx": '):
                idx = int(line[13:line.index(",", 13)])
                if idx % keep_every == 0 or idx in wanted:
                    yield idx, json.loads(line)
            else:
                rec = json.loads(line)
                idx = rec.get("frameIdx")
                if idx is not None and (idx % keep_every == 0 or idx in wanted):
                    yield idx, rec


def slim(f: dict) -> dict:
    """Only what packing needs, so a game's kept frames stay small in memory."""
    keep = lambda ps: [{"playerId": p["playerId"], "xyz": [p["xyz"][0], p["xyz"][1]], "isDetected": p["isDetected"]}  # noqa: E731
                       for p in ps]
    b = f.get("ball")
    return {"frameIdx": f["frameIdx"], "period": f["period"], "gameClock": f["gameClock"], "shotClock": f.get("shotClock"),
            "homePlayers": keep(f["homePlayers"]), "awayPlayers": keep(f["awayPlayers"]),
            "ball": None if not b else {"xyz": b["xyz"], "isDetected": b.get("isDetected")}}


def pack_period(frames: list[dict], lineup_index: dict) -> dict:
    """int32 frameIdx block, then int16 rows of: clock*10, shotClock*10, lineup, detected mask (bits 0-9 players, bit 10 ball),
    10 x (x*10, y*10), ball x,y,z *10. Ten players per frame (G6: a frame that is not five a side is refused)."""
    idx = struct.pack(f"<{len(frames)}i", *(f["frameIdx"] for f in frames))
    body = bytearray()
    for f in frames:
        if len(f["homePlayers"]) != 5 or len(f["awayPlayers"]) != 5:
            raise GateFailure(f"G6 five a side: frame {f['frameIdx']} has {len(f['homePlayers'])} v {len(f['awayPlayers'])}")
        home = sorted(f["homePlayers"], key=lambda p: p["playerId"])
        away = sorted(f["awayPlayers"], key=lambda p: p["playerId"])
        key = (tuple(p["playerId"] for p in home), tuple(p["playerId"] for p in away))
        lu = lineup_index.setdefault(key, len(lineup_index))
        mask = 0
        coords = []
        for i, p in enumerate(home + away):
            mask |= (1 << i) if p["isDetected"] else 0
            coords += [round(p["xyz"][0] * 10), round(p["xyz"][1] * 10)]
        b = f["ball"]
        if b and b.get("isDetected"):
            mask |= 1 << 10   # bit 10: the ball was seen on screen (SkillCorner's isDetected, a float for the ball)
        ball = [round(b["xyz"][0] * 10), round(b["xyz"][1] * 10), round(b["xyz"][2] * 10)] if b else [NO_VALUE] * 3
        sc = NO_VALUE if f["shotClock"] is None else round(f["shotClock"] * 10)
        body += struct.pack("<27h", round(f["gameClock"] * 10), sc, lu, mask, *coords, *ball)
    return {"n": len(frames), "stride": 27, "fps": FPS / KEEP_EVERY, "b64": base64.b64encode(idx + bytes(body)).decode()}


def round1(v):
    return None if v is None else round(float(v), 1)


def side_of(team_id, home_id):
    if team_id is None:
        return None
    return "H" if team_id == home_id else "A"


def event_frame(e: dict) -> int:
    """The frame an event is placed at (GameVibe's rule), and for drives the later of start and end."""
    f = e.get("frame") or e.get("startFrame") or e.get("touchFrame")
    return int(f)


def event_points(e: dict, table: str) -> int:
    if e.get("outcome") is not True:
        return 0
    if table == "free_throws":
        return 1
    return 3 if e["three"] else 2


def possession_points(events: dict) -> dict[str, dict[int, int]]:
    """{possessionId: {offTeamId: points}} from made shots and made free throws (never the provider's ptsScored)."""
    out: dict[str, dict[int, int]] = defaultdict(lambda: defaultdict(int))
    for table in ("shots", "free_throws"):
        for e in events.get(table, []):
            out[e["possessionId"]][e["offTeamId"]] += event_points(e, table)
    return out


def check_g7(events: dict) -> dict:
    """G7: every event belongs to a possession, and each possession's points from the events (both sides: the provider's
    ptsScored also counts the other side's free throws) equal the provider's."""
    known = {p["id"] for p in events["possessions"]}
    orphans = [e["id"] for t in POSSESSION_TABLES for e in events.get(t, []) if e.get("possessionId") not in known]
    pts = possession_points(events)
    disagree = [p["id"] for p in events["possessions"] if sum(pts.get(p["id"], {}).values()) != p["ptsScored"]]
    rep = {"possessions": len(known), "events_without_possession": orphans, "points_disagree": disagree}
    if orphans or disagree:
        raise GateFailure(f"G7 possessions: {len(orphans)} events without a possession, {len(disagree)} possessions disagree on points")
    return rep


def possession_clips(events: dict, home_id: int) -> list[dict]:
    """One replay clip per possession: its first frame to its last event (or its recorded end, if later) plus the tail. Seven events
    in one of GameVibe's games fall seconds after their possession's end (rebounds, a few shots), so a clip runs to the last event."""
    last_of: dict[str, int] = defaultdict(int)
    for t in POSSESSION_TABLES:
        for e in events.get(t, []):
            f = event_frame(e)
            if e.get("endFrame") and t == "drives":
                f = max(f, int(e["endFrame"]))
            last_of[e["possessionId"]] = max(last_of[e["possessionId"]], f)
    pts = possession_points(events)
    clips = []
    for p in events["possessions"]:
        last = max(p["endFrame"], last_of.get(p["id"], 0))
        side = side_of(p["offTeamId"], home_id)
        clips.append({"id": p["id"], "period": p["period"], "team": side, "offTeamId": p["offTeamId"],
                      "f0": int(p["startFrame"]), "f1": int(last + CLIP_TAIL_FRAMES),
                      "clock0": round1(p["startGameClock"]), "clock1": round1(p["endGameClock"]),
                      "start": p["startType"], "outcome": p["outcome"], "leftHoop": bool(p["leftHoop"]),
                      "pts": pts.get(p["id"], {}).get(p["offTeamId"], 0), "ptsAll": sum(pts.get(p["id"], {}).values())})
    return clips


def uncovered_clips(clips: list[dict], kept: dict[int, list[int]], min_frames: int = COVERAGE_MIN_FRAMES) -> list[str]:
    """Clips with fewer than `min_frames` packed frames inside [f0, f1] of their period. `kept` is {period: frame indices packed}.
    A share of the span cannot be the gate: a possession's span includes dead time (free throws, timeouts) the tracking leaves out,
    so 240 of the 613 spans (39 percent) have under 90 percent of their frames packed (measured on the four games); the fewest packed frames
    in any possession is 13 (1.6 s)."""
    return [c["id"] for c in clips if sum(1 for f in kept.get(c["period"], []) if c["f0"] <= f <= c["f1"]) < min_frames]


def check_score(events: dict, match: dict, home_id: int) -> dict:
    """G1: the score rebuilt from made shots and free throws equals the published final score."""
    pts = {"H": 0, "A": 0}
    for table in ("shots", "free_throws"):
        for e in events[table]:
            pts[side_of(e["offTeamId"], home_id)] += event_points(e, table)
    final = {"H": match["home_score"], "A": match["away_score"]}
    if pts != final:
        raise GateFailure(f"G1 score: events give {pts}, final is {final}")
    return {"events": pts, "final": final}


def check_g2(shot_samples: list[dict], live_periods: set) -> dict[int, bool]:
    """G2: within each period every shot by a team has its shooter on the same side of the raw court; the two teams are on opposite
    sides. `shot_samples` rows: {period, team ('H'/'A'), x (event location, attack frame), raw_x (shooter's raw tracking x) or None}.
    Returns {period: home attacks left (raw negative x)}."""
    orient = Counter()
    for s in shot_samples:
        if s["raw_x"] is None:
            orient[(s["period"], s["team"], "shooter missing")] += 1
        else:
            orient[(s["period"], s["team"], "same" if (s["raw_x"] < 0) == (s["x"] < 0) else "flip")] += 1
    home_neg = {}
    for period in sorted(live_periods):
        h = {o: orient[(period, "H", o)] for o in ("same", "flip", "shooter missing")}
        a = {o: orient[(period, "A", o)] for o in ("same", "flip", "shooter missing")}
        if h["shooter missing"] or a["shooter missing"] or (h["same"] and h["flip"]) or (a["same"] and a["flip"]) \
                or bool(h["same"]) == bool(a["same"]):
            raise GateFailure(f"G2 orientation, period {period}: home {h}, away {a}")
        home_neg[period] = bool(h["same"])
    return home_neg
