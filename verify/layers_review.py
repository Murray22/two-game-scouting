#!/usr/bin/env python3
"""Independent review of stage L1 (commits 4a82095, 96f1155). Does NOT import scripts/layers.py, replay_pack.py or scouting.py.

Run: TMPDIR=~/.cache/basketball-layers-review/tmp .venv/bin/python -I verify/layers_review.py > verify/layers_review_output.txt
Reads raw files only (events, game_data, aliases, aggregates under data/raw/source/data; tracking under data/raw/tracking) and compares with
outputs/layers_<team>.json and outputs/replay/<game>/. The orientation rule is the one documented in scripts/scouting.py's definitions
(tracking (x, y) is kept if the possession's leftHoop else rotated 180 degrees); this script re-checks it against shot locations.
"""
from __future__ import annotations

import base64
import collections
import csv
import gzip
import json
import math
import os
import pickle
import random
import statistics
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data" / "raw" / "source" / "data"
TRK = ROOT / "data" / "raw" / "tracking"
OUT = ROOT / "outputs"
CACHE = Path(os.path.expanduser("~/.cache/basketball-layers-review"))
TEAMS = {1328: "Dreamland", 1322: "Breogan", 1331: "Zaragoza"}
GAMES_OF = {1328: [114086, 188630], 1322: [114234, 191313], 1331: [114234, 191313]}
ALL_GAMES = [114086, 188630, 191313, 114234]
LAYERS = ("shots", "drives", "passes", "picks")
tally = collections.Counter()


def cmp(label, mine, theirs, tol=0.0, quiet=False):
    if isinstance(mine, (int, float)) and isinstance(theirs, (int, float)) and not isinstance(mine, bool):
        ok = abs(mine - theirs) <= tol
    else:
        ok = mine == theirs
    tally["MATCH" if ok else "MISMATCH"] += 1
    if not ok:
        print(f"    MISMATCH {label}: mine={mine} json={theirs}")
    elif not quiet:
        pass
    return ok


# ------------------------------------------------------------------ raw load
CANON = {}
for r in csv.DictReader(open(SRC / "player_id_aliases.csv")):
    CANON[int(r["player_id"])] = int(r["canonical_player_id"])
C = lambda p: None if p is None else CANON.get(int(p), int(p))  # noqa: E731
EV = {g: json.loads((SRC / "matches" / str(g) / f"{g}_dynamic_events.json").read_text()) for g in ALL_GAMES}
GD = {g: json.loads((SRC / "matches" / str(g) / f"{g}_game_data.json").read_text()) for g in ALL_GAMES}
MATCH = {int(m["id"]): m for m in json.loads((SRC / "matches.json").read_text())}
LEFT = {g: {p["id"]: bool(p["leftHoop"]) for p in EV[g]["possessions"]} for g in ALL_GAMES}
JS = {t: json.loads((OUT / f"layers_{t}.json").read_text()) for t in TEAMS}


def norm(x, y, left):
    return (x, y) if left else (-x, -y)


def read_frames(g, wanted):
    """{frameIdx: record} for the wanted frames. Every record is kept even on dead time; a frame absent from the file is absent here."""
    out = {}
    with gzip.open(TRK / f"{g}_tracking_data.jsonl.gz", "rt") as fh:
        for line in fh:
            if line.startswith('{"frameIdx": '):
                idx = int(line[13:line.index(",", 13)])
                if idx not in wanted:
                    continue
                rec = json.loads(line)
            else:
                rec = json.loads(line)
                idx = rec.get("frameIdx")
                if idx not in wanted:
                    continue
            ball = rec.get("ball") or None
            out[idx] = {"period": rec["period"], "clock": rec["gameClock"], "stopped": rec.get("gameClockStopped"),
                        "home": {int(p["playerId"]): (p["xyz"][0], p["xyz"][1], p["isDetected"]) for p in rec.get("homePlayers") or []},
                        "away": {int(p["playerId"]): (p["xyz"][0], p["xyz"][1], p["isDetected"]) for p in rec.get("awayPlayers") or []},
                        "ball": None if not ball else (ball["xyz"][0], ball["xyz"][1], ball["xyz"][2], ball.get("isDetected"))}
    return out


def event_frames(g):
    d = EV[g]
    w = set()
    for s in d["shots"]:
        w.add(int(s["startFrame"]))
    for p in d["passes"]:
        w.add(int(p["startFrame"]))
        if p["endFrame"] is not None:
            w.add(int(p["endFrame"]))
    for r in d["drives"]:
        w.add(int(r["startFrame"]))
        w.add(int(r["endFrame"]))
    for k in d["picks"]:
        w.add(int(k["frame"]))
    return w


TF = {}
for g in ALL_GAMES:
    cp = CACHE / "tmp" / f"trk_{g}.pkl"
    if cp.exists():
        TF[g] = pickle.loads(cp.read_bytes())
    else:
        TF[g] = read_frames(g, event_frames(g))
        cp.write_bytes(pickle.dumps(TF[g]))


def find_player(fr, pid):
    """(side, x, y, det) for canonical player pid in a frame record, else None."""
    if not fr:
        return None
    for side in ("home", "away"):
        for q, v in fr[side].items():
            if C(q) == pid:
                return side, v[0], v[1], v[2]
    return None


def team_side(g, team_id):
    return "home" if GD[g]["homeTeam"]["teamId"] == team_id else "away"


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])



def re_review():
    """Re-review after the fixes of 503f897 / e404297. Run with --re-review; writes to stdout (verify/layers_rereview_output.txt)."""
    POSS = {g: {p["id"]: p for p in EV[g]["possessions"]} for g in ALL_GAMES}

    def own_left(g, e):
        p = POSS[g][e["possessionId"]]
        return p["leftHoop"] if e["offTeamId"] == p["offTeamId"] else not p["leftHoop"]

    print("== R1. orientation per table: my own recomputation, three teams' offence events, four games")
    print("   expected page frame (mine): picks, handoffs, off_ball_screens (x, -y) when the possession's leftHoop is True, else as given")
    SP = {"picks": ("frame", ["ballhandlerId", "screenerId"]), "handoffs": ("frame", ["setterId", "receiverId"]),
          "off_ball_screens": ("frame", ["cutterId", "screenerId"])}
    EXF = {g: read_frames(g, {int(e[fk]) for tb, (fk, _) in SP.items() for e in EV[g][tb] if e.get(fk) is not None}) for g in ALL_GAMES}
    groups = collections.defaultdict(lambda: collections.defaultdict(list))
    pick_json_bad = 0
    n_pick = 0
    for t, gs_ in GAMES_OF.items():
        by_id = {e["id"]: e for e in JS[t]["events"]["picks"]}
        for g in gs_:
            for tb, (fk, idk) in SP.items():
                for e in EV[g][tb]:
                    if e["offTeamId"] != t or not e.get("location"):
                        continue
                    L = own_left(g, e)
                    exp = [round(e["location"][0], 2), round(-e["location"][1] if L else e["location"][1], 2)]
                    if tb == "picks":
                        n_pick += 1
                        j = by_id[e["id"]]["loc"]
                        if not j or max(abs(j[0] - exp[0]), abs(j[1] - exp[1])) > 0.011:
                            pick_json_bad += 1
                    fr = EXF[g].get(int(e[fk]))
                    ps = [find_player(fr, C(e[k])) for k in idk]
                    if not fr or any(q is None for q in ps):
                        continue
                    pts = [norm(q[1], q[2], L) for q in ps]
                    mid = ((pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2)
                    # distance from the spot to the segment between the two players
                    (ax, ay), (bx, by) = pts
                    dx, dy = bx - ax, by - ay
                    tt = 0 if dx == dy == 0 else max(0, min(1, ((exp[0] - ax) * dx + (exp[1] - ay) * dy) / (dx * dx + dy * dy)))
                    seg = dist(exp, (ax + tt * dx, ay + tt * dy))
                    groups[(tb, t, "left" if L else "right")]["mid"].append(dist(exp, mid))
                    groups[(tb, t, "left" if L else "right")]["alt"].append(dist((exp[0], -exp[1]), mid))
                    groups[(tb, t, "left" if L else "right")]["seg"].append(seg)
                    groups[(tb, t, "left" if L else "right")]["game"].append(g)
    cmp("picks: json loc equals my (x, -y if leftHoop) rule for every pick of the three teams", pick_json_bad, 0)
    print(f"  picks of the three teams: {n_pick}; json loc differs from my expected page-frame location in {pick_json_bad}")
    print("  distance (ft) from the corrected spot to the tracked actors' MIDPOINT / to the SEGMENT between them / mirrored-y spot to the midpoint")
    for tb in SP:
        allm, alls, alla, worst = [], [], [], 0
        for (tb_, t, L), v in sorted(groups.items()):
            if tb_ != tb:
                continue
            m, sg, al = v["mid"], v["seg"], v["alt"]
            allm += m; alls += sg; alla += al
            worst = max(worst, statistics.median(m))
            print(f"   {tb:<17} {TEAMS[t]:<10} leftHoop {L == 'left'!s:<5} n {len(m):>3}: midpoint median {statistics.median(m):.2f}, p90 {sorted(m)[int(.9 * len(m))]:.1f}, within 3 ft {sum(x <= 3 for x in m) / len(m):.0%}, "
                  f"within 6 ft {sum(x <= 6 for x in m) / len(m):.0%}; segment median {statistics.median(sg):.2f}; mirrored median {statistics.median(al):.1f}")
        print(f"   {tb:<17} ALL n {len(allm)}: midpoint median {statistics.median(allm):.2f} (worst team/direction group median {worst:.2f}); segment median {statistics.median(alls):.2f}, "
              f"within 2 ft of the segment {sum(x <= 2 for x in alls) / len(alls):.0%}; mirrored midpoint median {statistics.median(alla):.1f}; mirrored smallest of any group {min(statistics.median(v['alt']) for (a, _, _), v in groups.items() if a == tb):.1f}")
    # headroom of the 3.5 ft gate by game and direction (smaller samples than the gate's groups)
    per = collections.defaultdict(list)
    for (tb, t, L), v in groups.items():
        for d_, g in zip(v["mid"], v["game"]):
            per[tb, g, L].append(d_)
    hr = {tb: max(statistics.median(v) for (a, g, L), v in per.items() if a == tb) for tb in SP}
    print(f"  worst per-game-per-direction median against the gate's 3.5 ft: {', '.join(f'{k} {v:.2f}' for k, v in hr.items())}")
    # does the relaxed gate see a mirror, and what else could it miss? error injected into the page-frame spot
    print("  sensitivity of the gate rule (median <= 3.5 ft and >= 4 ft better than y negated) to a wrong frame, picks, all groups pooled by direction:")
    for name, fn in (("as shipped", lambda x, y: (x, y)), ("y negated", lambda x, y: (x, -y)), ("x negated", lambda x, y: (-x, y)), ("shifted 3 ft in y", lambda x, y: (x, y + 3)), ("shifted 6 ft in y", lambda x, y: (x, y + 6))):
        res = []
        for t, gs_ in GAMES_OF.items():
            for g in gs_:
                for e in EV[g]["picks"]:
                    if e["offTeamId"] != t or not e.get("location"):
                        continue
                    fr = EXF[g].get(int(e["frame"]))
                    ps = [find_player(fr, C(e[k])) for k in ("ballhandlerId", "screenerId")]
                    if not fr or any(q is None for q in ps):
                        continue
                    L = own_left(g, e)
                    pts = [norm(q[1], q[2], L) for q in ps]
                    mid = ((pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2)
                    ex = (e["location"][0], -e["location"][1] if L else e["location"][1])
                    res.append(dist(fn(*ex), mid))
        print(f"     {name:<18} median {statistics.median(res):.2f} ft: gate {'passes' if statistics.median(res) <= 3.5 else 'FAILS'}")
    # handoffs / off-ball screens: the other two corrected tables are not in the json; frame rule only
    # ---------------------------------------------------------------- R2
    print("\n== R2. mixed-team passes and receivers")
    n_all = n_ok = 0
    rel_over = 0
    rel_n = 0
    mixed = []
    for t, gs_ in GAMES_OF.items():
        by_id = {e["id"]: e for e in JS[t]["events"]["passes"]}
        for g in gs_:
            for p in EV[g]["passes"]:
                if p["offTeamId"] != t:
                    continue
                e = by_id[p["id"]]
                L = own_left(g, p)
                rec = None
                if p["endFrame"] is not None and p["receiverId"] is not None:
                    fr = TF[g].get(int(p["endFrame"]))
                    me = find_player(fr, C(p["receiverId"])) if fr else None
                    if me:
                        x, y = norm(me[1], me[2], L)
                        rec = [round(x, 2), round(y, 2)]
                n_all += 1
                good = (rec is None and e["recv"] is None) or (rec and e["recv"] and max(abs(rec[0] - e["recv"][0]), abs(rec[1] - e["recv"][1])) <= 0.011)
                n_ok += bool(good)
                if not good:
                    print(f"    MISMATCH {p['id']}: mine {rec} json {e['recv']}")
                    tally["MISMATCH"] += 1
                else:
                    tally["MATCH"] += 1
                if p["offTeamId"] != POSS[g][p["possessionId"]]["offTeamId"]:
                    mixed.append((t, p, e, rec))
                if rec and p.get("receiverLoc"):
                    fr0 = TF[g].get(int(p["startFrame"]))
                    me0 = find_player(fr0, C(p["receiverId"])) if fr0 else None
                    if me0:
                        rel_n += 1
                        rel_over += dist(norm(me0[1], me0[2], L), p["receiverLoc"]) > 3
    print(f"  all {n_all} passes of the three teams: json recv equals my own-team-direction placement (or both unplaced) in {n_ok}; receiver at release vs receiverLoc over 3 ft: {rel_over} of {rel_n}")
    print(f"  the {len(mixed)} mixed-team passes (passing team is not the possession's offence team):")
    for t, p, e, rec in mixed:
        print(f"    {TEAMS[t][:3]} {p['id']:<22} json recv {e['recv']} mine {rec} passer loc {e['loc']} {'(unplaced)' if rec is None else ''}")
    print(f"  receivers placed: " + ", ".join(f"{TEAMS[t]} {sum(1 for e in JS[t]['events']['passes'] if e['recv'])}" for t in TEAMS)
          + " (before the fix 490, 367, 464)")
    # ---------------------------------------------------------------- R3 assists
    print("\n== R3. assist links: the json against my rule")
    print("   my rule: for each shot with assistOpp or assisted, latest COMPLETED non-self pass of the same team and possession received by the shooter,")
    print("   ending 0..125 frames before the shot's start; if the shot names a passer other than the shooter only that passer's passes count; one pass links one shot")
    tot = collections.Counter()
    for t, gs_ in GAMES_OF.items():
        jd = JS[t]
        jl = {e["shot"]: e["id"] for e in jd["events"]["passes"] if e["shot"]}
        mine_links = {}
        unlinked = []
        for g in gs_:
            d = EV[g]
            used = set()
            for s in sorted([s for s in d["shots"] if s["offTeamId"] == t and (s["assistOpp"] or s["assisted"])], key=lambda s: (s["startFrame"], s["id"])):
                named = s["passerId"]
                other = named is not None and C(named) != C(s["shooterId"])
                P = [p for p in d["passes"] if p["offTeamId"] == t and p["id"] not in used and p["complete"] and p["possessionId"] == s["possessionId"]
                     and p["endFrame"] is not None and p["passerId"] != p["receiverId"] and C(p["receiverId"]) == C(s["shooterId"])
                     and 0 <= s["startFrame"] - p["endFrame"] <= 125 and (not other or C(p["passerId"]) == C(named))]
                if P:
                    b = max(P, key=lambda p: (p["endFrame"], p["id"]))
                    mine_links[s["id"]] = b["id"]
                    used.add(b["id"])
                else:
                    unlinked.append((g, s))
        dis = [(sid, mine_links.get(sid), jl.get(sid)) for sid in sorted(set(mine_links) | set(jl)) if mine_links.get(sid) != jl.get(sid)]
        n_shots = sum(1 for g in gs_ for s in EV[g]["shots"] if s["offTeamId"] == t and (s["assistOpp"] or s["assisted"]))
        print(f"  {TEAMS[t]}: shots with assistOpp or assisted {n_shots}; mine linked {len(mine_links)}, json linked {len(jl)}; disagreements {len(dis)} {dis}")
        cmp(f"{TEAMS[t]} assist links vs my rule", len(dis), 0)
        tot["linked"] += len(jl)
        # the unlinked shots: is there really no such pass? look much wider
        for g, s in unlinked:
            d = EV[g]
            wide = [p for p in d["passes"] if p["offTeamId"] == t and p["possessionId"] == s["possessionId"] and C(p["receiverId"]) == C(s["shooterId"]) and p["endFrame"] is not None and p["endFrame"] <= s["startFrame"]]
            wide_nonself = [p for p in wide if p["passerId"] != p["receiverId"]]
            near = min((s["startFrame"] - p["endFrame"] for p in wide_nonself), default=None)
            anyp = [p for p in d["passes"] if p["offTeamId"] == t and p["possessionId"] == s["possessionId"] and p["endFrame"] is not None and 0 <= s["startFrame"] - p["endFrame"] <= 125]
            ti = [x for x in d["touches"] if x["possessionId"] == s["possessionId"] and x["playerId"] == s["shooterId"] and x["endFrame"] <= s["startFrame"] + 3]
            print(f"     unlinked {s['id']}: assisted {s['assisted']} assistOpp {s['assistOpp']} made {s['outcome']} passerId {s['passerId']}; passes received by the shooter earlier in the possession: {len(wide_nonself)} non-self, nearest {None if near is None else f'{near} frames ({near / 25:.1f} s)'}; "
                  f"any teammate pass ending within 5 s before the shot: {[(p['id'], p['passerId'], p['receiverId']) for p in anyp]}; shot touchId {s['touchId']}")
            npp = [p for p in d["passes"] if p["offTeamId"] == t and p["possessionId"] == s["possessionId"] and s["passerId"] is not None and p["passerId"] == s["passerId"]
                   and -10 <= s["startFrame"] - p["startFrame"] <= 125 and p["receiverId"] != s["shooterId"]]
            rb = [(r["frame"], r["rebounderId"]) for r in d["rebounds"] if r["possessionId"] == s["possessionId"] and abs(r["frame"] - s["startFrame"]) < 150]
            print(f"        named passer's own passes starting within 5 s before the shot that did not reach the shooter: "
                  f"{[(p['id'], 'complete' if p['complete'] else 'incomplete', 'turnover' if p['turnover'] else '', str(round((s['startFrame'] - p['startFrame']) / 25, 1)) + ' s before') for p in npp]}; rebounds of the possession within 150 frames of the shot: {rb}")
            tot["unlinked"] += 1
            tot["unlinked_with_pass_5s"] += bool([p for p in wide_nonself if s["startFrame"] - p["endFrame"] <= 125])
    print(f"  linked in total {tot['linked']} (before: 220); unlinked assisted/assistOpp shots {tot['unlinked']}; of them with a non-self pass to the shooter within 5 s: {tot['unlinked_with_pass_5s']}")
    for t, gs_ in GAMES_OF.items():
        jd = JS[t]
        sh = {e["id"]: e for e in jd["events"]["shots"]}
        made_prov = sum(1 for e in jd["events"]["shots"] if e["assisted"] and e["made"])
        jas = [e for e in jd["events"]["passes"] if e["assist"]]
        sc = [e for e in jd["events"]["passes"] if e["scoredOffPass"]]
        bad_flag = [e["id"] for e in jas if not (sh[e["shot"]]["assisted"] and sh[e["shot"]]["made"])]
        selfl = [e["id"] for e in jd["events"]["passes"] if e["shot"] and e["selfPass"]]
        print(f"  {TEAMS[t]}: json assist passes {len(jas)} (provider-assisted made shots {made_prov}, of those linked to a pass {len(jas)}, assist flag on a pass whose shot is not provider-assisted+made: {len(bad_flag)}); scoredOffPass {len(sc)}; links landing on a self-pass {len(selfl)}; "
              f"notes {jd['meta']['assist_link_notes_by_reason']}")
        cmp(f"{TEAMS[t]} assist flag consistent with provider", len(bad_flag), 0)
        cmp(f"{TEAMS[t]} no link on a self-pass", len(selfl), 0)
        cmp(f"{TEAMS[t]} shots assisted in json = raw", sum(1 for e in jd["events"]["shots"] if e["assisted"]), sum(1 for g in gs_ for x in EV[g]["shots"] if x["offTeamId"] == t and x["assisted"]))
    for sid, pid in (("shot-114234-2-38", "pass-114234-2-122"), ("shot-191313-2-61", "pass-191313-2-200")):
        got = {e["shot"]: e["id"] for e in JS[1331]["events"]["passes"] if e["shot"]}.get(sid)
        print(f"  the two earlier wrong links: {sid} -> {got} (should be {pid}): {got == pid}")
        cmp(sid, got, pid)
    # ---------------------------------------------------------------- R4 self-passes
    print("\n== R4. self-passes")
    for t, gs_ in GAMES_OF.items():
        jd = JS[t]
        raw_self = {p["id"] for g in gs_ for p in EV[g]["passes"] if p["offTeamId"] == t and p["passerId"] == p["receiverId"]}
        raw_all = {p["id"] for g in gs_ for p in EV[g]["passes"] if p["offTeamId"] == t}
        ev_ids = {e["id"] for e in jd["events"]["passes"]}
        flagged = {e["id"] for e in jd["events"]["passes"] if e["selfPass"]}
        in_players = {jd["events"]["passes"][i]["id"] for pl in jd["players"].values() for i in pl["passes"]}
        in_self = {jd["events"]["passes"][i]["id"] for pl in jd["players"].values() for i in pl["self_passes"]}
        c = jd["meta"]["counts"]["passes"]
        exp_non_self = len(raw_all) - len(raw_self)
        exp_arrows = sum(1 for e in jd["events"]["passes"] if not e["selfPass"] and e["loc"] and e["recv"])
        print(f"  {TEAMS[t]}: events {len(ev_ids)} (raw {len(raw_all)}), selfPass flagged {len(flagged)} (raw {len(raw_self)}); players' passes {len(in_players)} (raw non-self {exp_non_self}); players' self_passes {len(in_self)}; "
              f"meta non_self {c['non_self']}, non_self_located {c['non_self_located']}, non_self_arrows {c['non_self_arrows']} (mine {exp_arrows})")
        cmp(f"{TEAMS[t]} self flagged = raw", flagged, raw_self)
        cmp(f"{TEAMS[t]} events keep all passes", ev_ids, raw_all)
        cmp(f"{TEAMS[t]} players' passes exclude self", in_players, raw_all - raw_self)
        cmp(f"{TEAMS[t]} self_passes list", in_self, raw_self)
        cmp(f"{TEAMS[t]} meta non_self", c["non_self"], exp_non_self)
        cmp(f"{TEAMS[t]} meta arrows", c["non_self_arrows"], exp_arrows)
        # a pass the page would draw: no self-pass has a link
        print(f"     self-passes with a shot link {sum(1 for e in jd['events']['passes'] if e['selfPass'] and e['shot'])}")
    print(f"\n== tally: {tally['MATCH']} MATCH, {tally['MISMATCH']} MISMATCH")


if "--re-review" in __import__("sys").argv:
    re_review()
    raise SystemExit(0)

rng = random.Random(1328)
print("== setup")
for g in ALL_GAMES:
    print(f"  game {g}: {GD[g]['homeTeam']['teamName']} v {GD[g]['awayTeam']['teamName']}, tracking frames read {len(TF[g])}, "
          f"events: shots {len(EV[g]['shots'])} passes {len(EV[g]['passes'])} drives {len(EV[g]['drives'])} picks {len(EV[g]['picks'])}")

# ====================================================================== 1. orientation rule vs every shot (all three teams)
print("\n== 1a. orientation rule (tracking normalised by possession leftHoop) vs shot locations, all located shots of the three teams")
for t, gs in GAMES_OF.items():
    errs = {"rule": [], "none": [], "rotate_always": [], "mirror_x": []}
    miss = 0
    for g in gs:
        for s in EV[g]["shots"]:
            if s["offTeamId"] != t or not s.get("location"):
                continue
            fr = TF[g].get(int(s["startFrame"]))
            me = find_player(fr, C(s["shooterId"]))
            if me is None:
                miss += 1
                continue
            x, y = me[1], me[2]
            loc = s["location"]
            left = LEFT[g][s["possessionId"]]
            errs["rule"].append(dist(norm(x, y, left), loc))
            errs["none"].append(dist((x, y), loc))
            errs["rotate_always"].append(dist((-x, -y), loc))
            errs["mirror_x"].append(dist((-x, y), loc))
    n = len(errs["rule"])
    print(f"  {TEAMS[t]}: {n} shots with shooter tracked ({miss} without): rule median {statistics.median(errs['rule']):.2f} ft, "
          f"max {max(errs['rule']):.2f}, over 3 ft {sum(e > 3 for e in errs['rule'])}; alternatives over 3 ft: "
          f"no rotation {sum(e > 3 for e in errs['none'])}, always rotate {sum(e > 3 for e in errs['rotate_always'])}, "
          f"mirror {sum(e > 3 for e in errs['mirror_x'])}")
    tally["MATCH" if max(errs["rule"]) < 3 else "MISMATCH"] += 1
# does leftHoop agree with the sign of the located shots? (attack basket at negative x)
neg = sum(1 for g in ALL_GAMES for s in EV[g]["shots"] if s.get("location") and s["location"][0] < 0)
tot = sum(1 for g in ALL_GAMES for s in EV[g]["shots"] if s.get("location"))
print(f"  all located shots in the four games with event x < 0: {neg} of {tot}")

# ====================================================================== 1b. two players, every layer
SEASON = {}
for r in csv.DictReader(open(SRC / "aggregates" / "acb_shotsaggregates_20252026.csv")):
    SEASON.setdefault(C(r["player_id"]), []).append(r)


def season_rows(pid):
    rows = SEASON.get(pid, [])
    tot_rows = [r for r in rows if r["team_name"] == "total"]
    return tot_rows or rows


def zone_xn(rows, z):
    return {"x": sum(int(float(r[f"zone_{z}_mades"] or 0)) for r in rows), "n": sum(int(float(r[f"zone_{z}_attempts"] or 0)) for r in rows)}


T = 1328
doc = JS[T]
gs = GAMES_OF[T]
shooters = collections.Counter(C(s["shooterId"]) for g in gs for s in EV[g]["shots"] if s["offTeamId"] == T)
passers = collections.Counter(C(p["passerId"]) for g in gs for p in EV[g]["passes"] if p["offTeamId"] == T)
top_shooter, top_passer = shooters.most_common(1)[0][0], passers.most_common(1)[0][0]
print(f"\n== 1b. Dreamland (1328): top shooter {top_shooter} ({shooters[top_shooter]} shots; next {shooters.most_common(3)[1:]}), "
      f"top passer {top_passer} ({passers[top_passer]} passes; next {passers.most_common(3)[1:]})")

# team-level layer counts and id sets
for layer, table, off in (("shots", "shots", "offTeamId"), ("drives", "drives", "offTeamId"), ("passes", "passes", "offTeamId"), ("picks", "picks", "offTeamId")):
    ids = {r["id"] for g in gs for r in EV[g][table] if r[off] == T}
    cmp(f"team {layer} id set", ids, {e["id"] for e in doc["events"][layer]})
print("  team events by layer (mine): " + ", ".join(f"{l} {sum(1 for g in gs for r in EV[g][l] if r['offTeamId'] == T)}" for l in LAYERS)
      + " | json: " + ", ".join(f"{l} {len(doc['events'][l])}" for l in LAYERS))
ch_ids = {c["id"] for g in gs for c in EV[g]["chances"] if c["offTeamId"] == T}
cmp("team chances id set", ch_ids, {c["id"] for c in doc["chances"]})
# chance points from events vs json, and vs final score
for g in gs:
    shots_g = EV[g]["shots"]
    fts = EV[g]["free_throws"]
    pts = collections.defaultdict(int)
    for s in shots_g:
        if s["outcome"] is True and s["offTeamId"] == T:
            pts[s["chanceId"]] += 3 if s["three"] else 2
    for f in fts:
        if f["outcome"] is True and f["offTeamId"] == T:
            pts[f["chanceId"]] += 1
    mine = sum(pts.values())
    jsonpts = sum(c["pts"] for c in doc["chances"] if c["game"] == g)
    side = team_side(g, T)
    final = MATCH[g]["home_score" if side == "home" else "away_score"]
    cmp(f"game {g} Dreamland points: events vs json chances", mine, jsonpts)
    cmp(f"game {g} Dreamland points vs published final", mine, final)
    print(f"  game {g}: Dreamland points from events {mine}, json chance pts {jsonpts}, published final {final}")


def mine_for(pid):
    out = {"shots": [], "drives": [], "passes": [], "picks": [], "screens": []}
    for g in gs:
        d = EV[g]
        out["shots"] += [s for s in d["shots"] if s["offTeamId"] == T and C(s["shooterId"]) == pid]
        out["drives"] += [x for x in d["drives"] if x["offTeamId"] == T and C(x["ballhandlerId"]) == pid]
        out["passes"] += [x for x in d["passes"] if x["offTeamId"] == T and C(x["passerId"]) == pid]
        out["picks"] += [x for x in d["picks"] if x["offTeamId"] == T and C(x["ballhandlerId"]) == pid]
        out["screens"] += [x for x in d["picks"] if x["offTeamId"] == T and C(x["screenerId"]) == pid]
    return out


def fr_for(g, f):
    return TF[g].get(int(f))


def page_loc_from_tracking(g, poss, pid, frame):
    fr = fr_for(g, frame)
    me = find_player(fr, pid)
    if me is None:
        return None
    return norm(me[1], me[2], LEFT[g][poss])


for pid, role in ((top_shooter, "top shooter"), (top_passer, "top passer")):
    P = doc["players"][str(pid)]
    M = mine_for(pid)
    print(f"\n  -- player {pid} {P['name']} ({role})")
    cnt_line = []
    for layer in ("shots", "drives", "passes", "picks", "screens"):
        ok = cmp(f"{pid} {layer} count", len(M[layer]), len(P[layer]))
        cnt_line.append(f"{layer} {len(M[layer])}/{len(P[layer])}")
        if layer != "screens":
            ev_json = {doc["events"][layer][i]["id"] for i in P[layer]}
            cmp(f"{pid} {layer} id set", {r["id"] for r in M[layer]}, ev_json)
        else:
            ev_json = {doc["events"]["picks"][i]["id"] for i in P["screens"]}
            cmp(f"{pid} screens id set", {r["id"] for r in M["screens"]}, ev_json)
    print("     counts mine/json: " + ", ".join(cnt_line))
    # located / ends / endFrame / placed
    print(f"     located: shots {sum(1 for s in M['shots'] if s.get('location'))} (json {sum(1 for i in P['shots'] if doc['events']['shots'][i]['loc'])}), "
          f"drives with endLoc {sum(1 for s in M['drives'] if s.get('endLoc'))} (json {sum(1 for i in P['drives'] if doc['events']['drives'][i]['end'])}), "
          f"passes with endFrame {sum(1 for s in M['passes'] if s['endFrame'] is not None)} (json {sum(1 for i in P['passes'] if doc['events']['passes'][i]['endFrame'] is not None)}), "
          f"picks located {sum(1 for s in M['picks'] if s.get('location'))} (json {sum(1 for i in P['picks'] if doc['events']['picks'][i]['loc'])})")
    cmp(f"{pid} located shots", sum(1 for s in M["shots"] if s.get("location")), sum(1 for i in P["shots"] if doc["events"]["shots"][i]["loc"]))
    cmp(f"{pid} drives with end", sum(1 for s in M["drives"] if s.get("endLoc")), sum(1 for i in P["drives"] if doc["events"]["drives"][i]["end"]))
    # chances (possession log)
    my_ch = sorted(c["id"] for g in gs for c in EV[g]["chances"] if c["offTeamId"] == T and any(C(q) == pid for q in c["offPlayerIds"]))
    cmp(f"{pid} possession log chances", my_ch, sorted(r["c"] for r in P["chances"]))
    print(f"     possession-log chances: mine {len(my_ch)}, json {len(P['chances'])}")
    # per-chance own events
    bad = 0
    chance_of = {}
    for layer in ("shots", "drives", "passes", "picks"):
        for r in M[layer]:
            chance_of.setdefault((layer, r["chanceId"]), set()).add(r["id"])
    for r in M["screens"]:
        chance_of.setdefault(("screens", r["chanceId"]), set()).add(r["id"])
    for row in P["chances"]:
        for layer in ("shots", "drives", "passes", "picks", "screens"):
            src = "picks" if layer == "screens" else layer
            mine_ids = chance_of.get((layer, row["c"]), set())
            json_ids = {doc["events"][src][i]["id"] for i in row.get(layer, [])}
            if mine_ids != json_ids:
                bad += 1
    # every one of his events lies in a chance row he has
    rowset = {r["c"] for r in P["chances"]}
    orphan = sum(1 for (layer, ch), ids in chance_of.items() if ch not in rowset)
    cmp(f"{pid} per-chance event lists", bad, 0)
    cmp(f"{pid} events whose chance is not in his log", orphan, 0)
    print(f"     per-chance event lists differing: {bad}; his events in a chance missing from his log: {orphan}")
    # season zones
    rows = season_rows(pid)
    sz = P["season_zones"]
    if rows:
        zones = {z: zone_xn(rows, z) for z in ("restricted_area", "paint_non_ra", "mid_range", "corner_3", "above_break_3")}
        att = {"x": sum(int(float(r["mades"] or 0)) for r in rows), "n": sum(int(float(r["attempts"] or 0)) for r in rows)}
        cmp(f"{pid} season zones", zones, sz["zones"])
        cmp(f"{pid} season attempts", att, sz["attempts"])
        print(f"     season rows: {[(r['team_name']) for r in rows]}; zones x/n {zones}; all attempts {att}; json equal: {zones == sz['zones'] and att == sz['attempts']}")
    # 5 random events per layer: locations
    for layer in ("shots", "drives", "passes", "picks"):
        evs = [doc["events"][layer][i] for i in P[layer]]
        pick5 = rng.sample(evs, min(5, len(evs)))
        for e in pick5:
            g = e["game"]
            raw = next(r for r in EV[g][layer] if r["id"] == e["id"])
            left = LEFT[g][e["poss"]]
            line = f"     {layer[:-1]} {e['id']} P{e['period']} clock {e['clock']}: "
            if layer == "shots":
                ok = cmp(f"{e['id']} loc", [round(v, 2) for v in raw["location"]] if raw.get("location") else None, e["loc"], tol=0.011) \
                    if raw.get("location") else cmp(f"{e['id']} loc null", None, e["loc"])
                tr = page_loc_from_tracking(g, raw["possessionId"], C(raw["shooterId"]), raw["startFrame"])
                line += f"json {e['loc']} raw {raw.get('location') and [round(v,2) for v in raw['location']]}"
                if tr and raw.get("location"):
                    line += f", shooter tracked at release (page frame) [{tr[0]:.2f}, {tr[1]:.2f}] ({dist(tr, raw['location']):.2f} ft away)"
                line += f"; made {e['made']}=={raw['outcome'] is True} three {e['three']}=={bool(raw['three'])} assisted {e['assisted']}=={bool(raw['assisted'])}"
                cmp(f"{e['id']} made", e["made"], raw["outcome"] is True)
                cmp(f"{e['id']} three", e["three"], bool(raw["three"]))
                cmp(f"{e['id']} period/clock", (e["period"], e["clock"]), (raw["period"], round(raw["startGameClock"], 2)), tol=0)
            elif layer == "drives":
                cmp(f"{e['id']} loc", [round(v, 2) for v in raw["location"]], e["loc"], tol=0.011)
                cmp(f"{e['id']} end", [round(v, 2) for v in raw["endLoc"]], e["end"], tol=0.011)
                a = page_loc_from_tracking(g, raw["possessionId"], C(raw["ballhandlerId"]), raw["startFrame"])
                b = page_loc_from_tracking(g, raw["possessionId"], C(raw["ballhandlerId"]), raw["endFrame"])
                line += f"json start {e['loc']} end {e['end']}; tracked start {a and [round(a[0],2), round(a[1],2)]} ({a and round(dist(a, raw['location']),2)} ft), tracked end {b and [round(b[0],2), round(b[1],2)]} ({b and round(dist(b, raw['endLoc']),2)} ft); endType {raw['endType']} -> {e['endClass']}"
            elif layer == "passes":
                cmp(f"{e['id']} loc", [round(v, 2) for v in raw["passerLoc"]] if raw.get("passerLoc") else None, e["loc"], tol=0.011)
                a = page_loc_from_tracking(g, raw["possessionId"], C(raw["passerId"]), raw["startFrame"])
                line += f"json passer {e['loc']}"
                if a and raw.get("passerLoc"):
                    line += f", passer tracked at release [{a[0]:.2f}, {a[1]:.2f}] ({dist(a, raw['passerLoc']):.2f} ft)"
                if raw["endFrame"] is not None and raw["receiverId"] is not None:
                    b = page_loc_from_tracking(g, raw["possessionId"], C(raw["receiverId"]), raw["endFrame"])
                    line += f", receiver json {e['recv']} mine {b and [round(b[0],2), round(b[1],2)]}"
                    if b and e["recv"]:
                        cmp(f"{e['id']} recv", [round(b[0], 2), round(b[1], 2)], e["recv"], tol=0.011)
                else:
                    line += f", receiver json {e['recv']} (no endFrame or receiver)"
            else:
                cmp(f"{e['id']} loc", [round(v, 2) for v in raw["location"]], e["loc"], tol=0.011)
                h = page_loc_from_tracking(g, raw["possessionId"], C(raw["ballhandlerId"]), raw["frame"])
                s_ = page_loc_from_tracking(g, raw["possessionId"], C(raw["screenerId"]), raw["frame"])
                line += f"json {e['loc']}"
                if h and s_:
                    mid = ((h[0] + s_[0]) / 2, (h[1] + s_[1]) / 2)
                    line += f", handler/screener tracked midpoint [{mid[0]:.2f}, {mid[1]:.2f}] ({dist(mid, raw['location']):.2f} ft from the pick); handler cover {raw['bhrDefType']}=={e['handlerCover']}"
                cmp(f"{e['id']} handlerCover", raw.get("bhrDefType"), e["handlerCover"])
            print(line)
# whole-team location agreement (every located event vs raw)
bad_loc = 0
n_loc = 0
for layer, key, endkey in (("shots", "location", None), ("drives", "location", "endLoc"), ("passes", "passerLoc", None), ("picks", "location", None)):
    for e in doc["events"][layer]:
        raw = next(r for r in EV[e["game"]][layer] if r["id"] == e["id"])
        n_loc += 1
        v = raw.get(key)
        exp = [round(c, 2) for c in v] if v else None
        if exp != e["loc"] and not (exp and e["loc"] and max(abs(exp[0] - e["loc"][0]), abs(exp[1] - e["loc"][1])) <= 0.011):
            bad_loc += 1
        if endkey:
            v2 = raw.get(endkey)
            exp2 = [round(c, 2) for c in v2] if v2 else None
            if exp2 != e["end"] and not (exp2 and e["end"] and max(abs(exp2[0] - e["end"][0]), abs(exp2[1] - e["end"][1])) <= 0.011):
                bad_loc += 1
cmp("Dreamland all events: json loc equals raw event location (page frame, rounded)", bad_loc, 0)
print(f"\n  all {n_loc} Dreamland events: json loc/end differ from the raw event location in {bad_loc}")

# ====================================================================== 1c. pick locations vs tracked handler and screener
print("\n== 1c. pick `location` vs the tracked ballhandler and screener at the pick frame (page frame, builder's rule: leftHoop True keeps tracking, False rotates)")
for t, gs_ in GAMES_OF.items():
    stats = {True: [[], []], False: [[], []]}
    wrong_json = 0
    jd = JS[t]
    by_pick = {e["id"]: e for e in jd["events"]["picks"]}
    for g in gs_:
        for k in EV[g]["picks"]:
            if k["offTeamId"] != t:
                continue
            fr = TF[g].get(int(k["frame"]))
            h, s_ = find_player(fr, C(k["ballhandlerId"])), find_player(fr, C(k["screenerId"]))
            if not (h and s_):
                continue
            L = LEFT[g][k["possessionId"]]
            H, S = norm(h[1], h[2], L), norm(s_[1], s_[2], L)
            mid = ((H[0] + S[0]) / 2, (H[1] + S[1]) / 2)
            e_rule = dist(mid, k["location"])
            e_mir = dist((mid[0], -mid[1]), k["location"])
            stats[L][0].append(e_rule)
            stats[L][1].append(e_mir)
            wrong_json += e_rule > 6 and e_mir < 6
    for L in (True, False):
        a, b = stats[L]
        print(f"  {TEAMS[t]} possessions with leftHoop {L!s:<5}: {len(a)} picks; distance from pick location to the tracked handler/screener midpoint: "
              f"median {statistics.median(a):.1f} ft with the page frame, {statistics.median(b):.1f} ft with y negated; over 6 ft: {sum(x > 6 for x in a)} vs {sum(x > 6 for x in b)}")
    n_all = len(by_pick)
    print(f"     {TEAMS[t]}: picks in the json whose y has the wrong sign (rule distance over 6 ft, negated-y distance under 6 ft): {wrong_json} of {n_all}")
    tally["MATCH" if wrong_json == 0 else "MISMATCH"] += 1
# other interaction/location tables (stretch layers), same test
spec = {"handoffs": ("frame", ["setterId", "receiverId"]), "off_ball_screens": ("frame", ["cutterId", "screenerId"]), "isolations": ("startFrame", ["ballhandlerId"]),
        "posts": ("startFrame", ["ballhandlerId"]), "closeouts": ("touchFrame", ["ballhandlerId"]), "turnovers": ("frame", ["turnedOverId"]), "rebounds": ("frame", ["rebounderId"])}
EXF = {g: read_frames(g, {int(e[fk]) for tb, (fk, _) in spec.items() for e in EV[g][tb] if e.get(fk) is not None}) for g in ALL_GAMES}
print("  other event tables (stretch layers, not built), median distance from `location` to the tracked player(s), page frame / y negated, by possession leftHoop:")
for tb, (fk, idk) in spec.items():
    res = {True: ([], []), False: ([], [])}
    for g in ALL_GAMES:
        for e in EV[g][tb]:
            if not e.get("location") or e.get(fk) is None:
                continue
            fr = EXF[g].get(int(e[fk]))
            for k in idk:
                tr = find_player(fr, C(e[k])) if e.get(k) is not None else None
                if tr:
                    L = LEFT[g][e["possessionId"]]
                    q = norm(tr[1], tr[2], L)
                    res[L][0].append(dist(q, e["location"]))
                    res[L][1].append(dist((q[0], -q[1]), e["location"]))
                    break
    print("     " + f"{tb:<17}" + "; ".join(f"leftHoop {L!s:<5} n {len(res[L][0])}: {statistics.median(res[L][0]):.1f} / {statistics.median(res[L][1]):.1f}" for L in (True, False)))

# ====================================================================== 2. pass receivers
print("\n== 2. pass receivers placed from tracking at the endFrame")
random_report = []


def place(g, p):
    """(page-frame [x, y], reason) with my own rules."""
    if p["endFrame"] is None:
        return None, "no_end_frame"
    if p["receiverId"] is None:
        return None, "no_receiver_id"
    fr = TF[g].get(int(p["endFrame"]))
    if fr is None:
        return None, "frame_absent_from_file"
    if not fr["home"] and not fr["away"]:
        return None, "frame_not_in_tracking"
    me = find_player(fr, C(p["receiverId"]))
    if me is None:
        return None, "receiver_not_in_frame"
    x, y = norm(me[1], me[2], LEFT[g][p["possessionId"]])
    return [round(x, 2), round(y, 2)], None


reasons_all = {}
for t, gs_ in GAMES_OF.items():
    jd = JS[t]
    by_id = {e["id"]: e for e in jd["events"]["passes"]}
    n_cmp = n_ok = n_placed = 0
    my_reasons = collections.Counter()
    unplaced_detail = collections.defaultdict(list)
    wrong_side = 0
    for g in gs_:
        for p in EV[g]["passes"]:
            if p["offTeamId"] != t:
                continue
            e = by_id[p["id"]]
            rec, reason = place(g, p)
            if reason:
                my_reasons[reason] += 1
                unplaced_detail[reason].append((g, p))
                if e["recv"] is not None:
                    print(f"    MISMATCH {p['id']}: json placed it but I find {reason}")
                    tally["MISMATCH"] += 1
            else:
                n_placed += 1
                n_cmp += 1
                if e["recv"] is None or max(abs(rec[0] - e["recv"][0]), abs(rec[1] - e["recv"][1])) > 0.011:
                    print(f"    MISMATCH {p['id']}: mine {rec} json {e['recv']}")
                    tally["MISMATCH"] += 1
                else:
                    n_ok += 1
                    tally["MATCH"] += 1
                fr = TF[g][int(p["endFrame"])]
                me = find_player(fr, C(p["receiverId"]))
                if me[0] != team_side(g, t):
                    wrong_side += 1
    js_reasons = collections.Counter(m["reason"] for m in jd["receivers_not_placed"])
    print(f"  {TEAMS[t]}: placed by me {n_placed}, equal to json {n_ok} of {n_cmp}; receivers on the passer's own side of tracking {n_placed - wrong_side} of {n_placed}")
    print(f"     unplaced by reason, mine {dict(sorted(my_reasons.items()))}; json {dict(sorted(js_reasons.items()))}")
    cmp(f"{TEAMS[t]} unplaced reasons", dict(my_reasons), dict(js_reasons))
    reasons_all[t] = unplaced_detail
    for reason, items in sorted(unplaced_detail.items()):
        prof = collections.Counter((bool(p["complete"]), bool(p["turnover"]), p["receiverId"] is not None, p["endFrame"] is not None, p["toReceiverId"] is not None) for g, p in items)
        print(f"       {reason}: {len(items)} passes; (complete, turnover, has receiverId, has endFrame, has toReceiverId) -> {dict(prof)}")
        if reason == "frame_not_in_tracking":
            info = []
            for g, p in items:
                fr = TF[g].get(int(p["endFrame"]))
                info.append((fr["stopped"], fr["clock"]) if fr else None)
            print(f"          end frames are records with empty player lists; gameClockStopped values {collections.Counter(i[0] for i in info if i)}")

# the 34 frame_not_in_tracking passes: how far is the nearest live (players present) frame, and is the clock running?
fnt = [(t, g, p) for t, dd in reasons_all.items() for g, p in dd.get("frame_not_in_tracking", [])]
gaps, inb, clock_run = [], 0, 0
for g in ALL_GAMES:
    mine_ = [(t, p) for t, gg, p in fnt if gg == g]
    if not mine_:
        continue
    need = set()
    for t, p in mine_:
        need |= set(range(int(p["endFrame"]) - 75, int(p["endFrame"]) + 76))
    fr_ = read_frames(g, need)
    live = sorted(i for i, f in fr_.items() if f["home"] or f["away"])
    for t, p in mine_:
        near = min((abs(i - p["endFrame"]) for i in live), default=None)
        gaps.append(near)
        inb += bool(p["inbounds"])
        clock_run += not fr_[int(p["endFrame"])]["stopped"] if int(p["endFrame"]) in fr_ else 0
print(f"  the {len(fnt)} frame_not_in_tracking passes (all teams): inbounds {inb}; game clock running at the end frame {clock_run}; distance in frames from the end frame to the nearest frame with players: "
      f"min {min(g_ for g_ in gaps if g_ is not None)}, median {statistics.median(g_ for g_ in gaps if g_ is not None):.0f}, max {max(g_ for g_ in gaps if g_ is not None)} (searched +-75 frames; none found {sum(1 for g_ in gaps if g_ is None)})")

# receiver position: end frame vs start frame vs event receiverLoc (dictionary says receiverLoc is at the RELEASE)
d_end, d_start = [], []
for g in GAMES_OF[1328]:
    for p in EV[g]["passes"]:
        if p["offTeamId"] != 1328 or not p.get("receiverLoc") or p["receiverId"] is None or p["endFrame"] is None:
            continue
        rec, reason = place(g, p)
        if reason:
            continue
        d_end.append(dist(rec, p["receiverLoc"]))
        s_ = page_loc_from_tracking(g, p["possessionId"], C(p["receiverId"]), p["startFrame"])
        if s_:
            d_start.append(dist(s_, p["receiverLoc"]))
print(f"  Dreamland: tracked receiver vs event receiverLoc: at endFrame median {statistics.median(d_end):.2f} ft (n {len(d_end)}), "
      f"at the release frame (startFrame) median {statistics.median(d_start):.2f} ft (n {len(d_start)})")

print("\n== 2b. passes whose own team is not the possession's offence team (the possession leftHoop is for the other team)")
flip_rows = []
for t, gs_ in GAMES_OF.items():
    by_id_t = {e["id"]: e for e in JS[t]["events"]["passes"]}
    for g in gs_:
        pm = {p["id"]: p for p in EV[g]["possessions"]}
        for p in EV[g]["passes"]:
            if p["offTeamId"] != t or p["offTeamId"] == pm[p["possessionId"]]["offTeamId"]:
                continue
            e = by_id_t[p["id"]]
            L = LEFT[g][p["possessionId"]]
            right = None
            if p["endFrame"] is not None and p["receiverId"] is not None:
                fr = TF[g].get(int(p["endFrame"]))
                me = find_player(fr, C(p["receiverId"])) if fr else None
                if me:
                    x, y = norm(me[1], me[2], not L)
                    right = [round(x, 2), round(y, 2)]
            flip_rows.append((t, p, e, right))
n_placed_wrong = 0
for t, p, e, right in flip_rows:
    wrong = bool(e["recv"] and right and dist(e["recv"], right) > 1)
    n_placed_wrong += wrong
    print(f"  {TEAMS[t][:3]} {p['id']:<22} passer loc {e['loc']}  json recv {e['recv']}  recv with the passing team's own direction {right}  event receiverLoc {e['recvEvent']}  json wrong: {wrong}")
print(f"  {len(flip_rows)} passes (Dreamland {sum(1 for r in flip_rows if r[0] == 1328)}, Breogan {sum(1 for r in flip_rows if r[0] == 1322)}, Zaragoza {sum(1 for r in flip_rows if r[0] == 1331)}); "
      f"json recv is placed on the wrong end of the court for {n_placed_wrong} of the {sum(1 for r in flip_rows if r[2]['recv'])} that have a recv")
tally["MATCH" if n_placed_wrong == 0 else "MISMATCH"] += 1
# all passes: passer location from tracking (release frame) vs event passerLoc, using the passing team's own direction
off = flat = 0
for t, gs_ in GAMES_OF.items():
    for g in gs_:
        pm = {p["id"]: p for p in EV[g]["possessions"]}
        for p in EV[g]["passes"]:
            if p["offTeamId"] != t or not p.get("passerLoc"):
                continue
            tr = find_player(TF[g].get(int(p["startFrame"])), C(p["passerId"]))
            if not tr:
                continue
            L = LEFT[g][p["possessionId"]] == (p["offTeamId"] == pm[p["possessionId"]]["offTeamId"])
            flat += 1
            off += dist(norm(tr[1], tr[2], L), p["passerLoc"]) > 3
print(f"  every pass with a tracked passer at release ({flat}): event passerLoc vs tracking rotated with the PASSING team's direction, over 3 ft: {off} (with the possession's leftHoop the count was 12)")

# 20 random passes (Dreamland, placed)
cands = [(g, p) for g in GAMES_OF[1328] for p in EV[g]["passes"] if p["offTeamId"] == 1328 and p["endFrame"] is not None and p["receiverId"] is not None]
sample = rng.sample(cands, 20)
by_id = {e["id"]: e for e in JS[1328]["events"]["passes"]}
print("  20 random Dreamland passes with an endFrame and a receiver (mine vs json, page frame, ft):")
for g, p in sample:
    rec, reason = place(g, p)
    e = by_id[p["id"]]
    print(f"    {p['id']:<22} end {p['endFrame']:>6} recv {C(p['receiverId'])}: mine {rec if rec else reason} json {e['recv']} event receiverLoc "
          f"{[round(v, 2) for v in p['receiverLoc']] if p.get('receiverLoc') else None}"
          + (f" (mine to event {dist(rec, p['receiverLoc']):.1f} ft)" if rec and p.get("receiverLoc") else ""))
    if reason:
        cmp(f"sample {p['id']} unplaced", e["recv"], None)
    else:
        cmp(f"sample {p['id']} placed", rec, e["recv"], tol=0.011)

# ====================================================================== 3. assist linking
print("\n== 3. assist linking: builder rule A vs provider-passerId rules")
print("  A (builder): assistOpp pass, same possession, receiver == shooter, endFrame <= shot start, latest")
print("  B: assistOpp pass, same possession, passerId == shot.passerId, endFrame <= shot start, latest")
print("  C: any pass, same possession, passerId == shot.passerId AND receiver == shooter, endFrame <= shot start, latest")
tot_cnt = collections.Counter()
for t, gs_ in GAMES_OF.items():
    for g in gs_:
        d = EV[g]
        touch = {x["id"]: x for x in d["touches"]}
        passes_t = [p for p in d["passes"] if p["offTeamId"] == t]
        for s in d["shots"]:
            if s["offTeamId"] != t:
                continue
            if not (s["assistOpp"] or s["assisted"]):
                continue
            tot_cnt[t, "shots"] += 1
            tot_cnt[t, "assistOpp" if s["assistOpp"] else "assisted_only"] += 1
            tot_cnt[t, "passerId null"] += s["passerId"] is None
            P = [p for p in passes_t if p["possessionId"] == s["possessionId"] and p["endFrame"] is not None and p["endFrame"] <= s["startFrame"]]

            def latest(cs):
                return max(cs, key=lambda p: (p["endFrame"], p["id"]))["id"] if cs else None
            a = latest([p for p in P if p["assistOpp"] and C(p["receiverId"]) == C(s["shooterId"])]) if s["assistOpp"] else None
            b = latest([p for p in P if p["assistOpp"] and s["passerId"] is not None and C(p["passerId"]) == C(s["passerId"])])
            c_ = latest([p for p in P if s["passerId"] is not None and C(p["passerId"]) == C(s["passerId"]) and C(p["receiverId"]) == C(s["shooterId"])])
            if a != b or a != c_:
                tot_cnt[t, "A != B or C"] += 1
                print(f"  {TEAMS[t]} {s['id']}: shooter {s['shooterId']} passer(shot) {s['passerId']} made {s['outcome']} assisted {s['assisted']} assistOpp {s['assistOpp']} start {s['startFrame']}: A {a} | B {b} | C {c_}")
                for lab, pid_ in (("A", a), ("B", b), ("C", c_)):
                    if pid_ is None or (lab != "A" and pid_ == a):
                        continue
                    q = next(x for x in passes_t if x["id"] == pid_)
                    pt_ = [x for x in touch.values() if x["possessionId"] == q["possessionId"] and x["playerId"] == q["passerId"] and abs(x["endFrame"] - q["startFrame"]) <= 3]
                    print(f"       {lab} = {pid_}: {q['passerId']} -> {q['receiverId']}, gap to the shot {s['startFrame'] - q['endFrame']} frames ({(s['startFrame'] - q['endFrame']) / 25:.1f} s), pass assistOpp {q['assistOpp']} ledToShot {q['ledToShot']} complete {q['complete']}; passer's touch outcomes {[x['outcomes'] for x in pt_]}")
for t in TEAMS:
    jd = JS[t]
    links_json = {e["shot"]: e["id"] for e in jd["events"]["passes"] if e["shot"]}
    print(f"  {TEAMS[t]}: shots with assistOpp or assisted: {tot_cnt[t, 'shots']} (assistOpp {tot_cnt[t, 'assistOpp']}, assisted without assistOpp {tot_cnt[t, 'assisted_only']}), "
          f"differ between A and B/C: {tot_cnt[t, 'A != B or C']}; json linked shots {len(links_json)}")
# the full story on the three divergent shots and the json's link
print("  Self-check of the builder's links vs provider: json assist (made & linked) vs provider `assisted` flag of the same made shots")
for t, gs_ in GAMES_OF.items():
    jd = JS[t]
    sh = {s["id"]: s for g in gs_ for s in EV[g]["shots"]}
    made_linked = [e for e in jd["events"]["passes"] if e["assist"]]
    prov = [e for e in made_linked if sh[e["shot"]]["assisted"]]
    prov_all = sum(1 for g in gs_ for s in EV[g]["shots"] if s["offTeamId"] == t and s["assisted"] and s["outcome"] is True)
    print(f"  {TEAMS[t]}: json assists {len(made_linked)}; of them provider-assisted {len(prov)}; provider assisted made shots {prov_all}; "
          f"json assists the provider does not call assisted {len(made_linked) - len(prov)}; provider-assisted made shots without a json link {prov_all - len(prov)}")
# shot.passerId vs json pass.player for linked shots
mis = []
for t in TEAMS:
    jd = JS[t]
    sh = {e["id"]: e for e in jd["events"]["shots"]}
    for e in jd["events"]["passes"]:
        if e["shot"] and sh[e["shot"]]["passer"] != e["player"]:
            mis.append((t, e["id"], e["shot"], e["player"], sh[e["shot"]]["passer"], e["selfPass"]))
print(f"  json links where the pass's passer is not the shot's passerId: {len(mis)}: {mis}")
for t, gs_ in GAMES_OF.items():
    for g in gs_:
        for s in EV[g]["shots"]:
            if s["offTeamId"] == t and s["assistOpp"] and s["passerId"] == s["shooterId"]:
                print(f"  shot names the shooter as his own passer: {s['id']} (shooter {s['shooterId']}, passer {s['passerId']}): the provider's own shot row is self-referential here")
cnt = collections.Counter()
for t, gs_ in GAMES_OF.items():
    for g in gs_:
        d = EV[g]
        for s in d["shots"]:
            if s["offTeamId"] == t and (s["assistOpp"] or s["assisted"]):
                P = [p for p in d["passes"] if p["offTeamId"] == t and p["possessionId"] == s["possessionId"] and p["endFrame"] is not None and p["endFrame"] <= s["startFrame"]
                     and s["passerId"] is not None and C(p["passerId"]) == C(s["passerId"]) and C(p["receiverId"]) == C(s["shooterId"])]
                cnt["with C link"] += bool(P)
                cnt["assisted+made"] += bool(s["assisted"] and s["outcome"] is True)
                cnt["assisted+made with C link"] += bool(P and s["assisted"] and s["outcome"] is True)
print(f"  rule C (shot passerId + receiver == shooter) finds a pass for {cnt['with C link']} of the 236 assistOpp-or-assisted shots; provider-assisted made shots {cnt['assisted+made']}, of which rule C links {cnt['assisted+made with C link']}")
# rule E: what the data supports for every case: latest NON-self pass received by the shooter, at most 5 s before the shot, preferring the shot's passerId
print("  Rule E: latest pass with receiver == shooter and passer != shooter, ending <= shot start and at most 125 frames (5 s) before it; if the shot names a passer other than the shooter, only that passer's passes count")
eres = collections.Counter()
for t, gs_ in GAMES_OF.items():
    jd = JS[t]
    link_a = {e["shot"]: e["id"] for e in jd["events"]["passes"] if e["shot"]}
    for g in gs_:
        d = EV[g]
        for s in d["shots"]:
            if s["offTeamId"] != t or not (s["assistOpp"] or s["assisted"]):
                continue
            P = [p for p in d["passes"] if p["offTeamId"] == t and p["possessionId"] == s["possessionId"] and p["endFrame"] is not None and p["endFrame"] <= s["startFrame"]
                 and s["startFrame"] - p["endFrame"] <= 125 and C(p["receiverId"]) == C(s["shooterId"]) and p["passerId"] != p["receiverId"]]
            if s["passerId"] is not None and C(s["passerId"]) != C(s["shooterId"]):
                P = [p for p in P if C(p["passerId"]) == C(s["passerId"])]
            e_ = max(P, key=lambda p: (p["endFrame"], p["id"]))["id"] if P else None
            a_ = link_a.get(s["id"])
            eres["shots"] += 1
            if e_ == a_:
                eres["same as the builder's link"] += 1
            else:
                eres["differs"] += 1
                eres[f"differs: builder {'none' if a_ is None else 'a pass'}, E {'none' if e_ is None else 'a pass'}"] += 1
                if a_ is not None:
                    print(f"     {s['id']}: builder links {a_}, rule E {e_}")
            eres["E links"] += e_ is not None
            eres["E links on provider-assisted made shots"] += bool(e_ and s["assisted"] and s["outcome"] is True)
            eres["provider-assisted made shots"] += bool(s["assisted"] and s["outcome"] is True)
            if a_ is not None:
                ap = next(p for p in d["passes"] if p["id"] == a_)
                eres["builder links to a self-pass"] += ap["passerId"] == ap["receiverId"]
print(f"  rule E vs builder over the 236 shots: {dict(eres)}")
print("  Timing of the three divergent cases is analysed in the review (touches table: touch-114234-2-173 carries AST on the shooter's own touch).")

# ====================================================================== 4. passes with passer == receiver
print("\n== 4. passes with passer == receiver")
selfp = []
for t, gs_ in GAMES_OF.items():
    for g in gs_:
        for p in EV[g]["passes"]:
            if p["offTeamId"] == t and p["passerId"] == p["receiverId"]:
                selfp.append((t, g, p))
print(f"  count: {len(selfp)} ({', '.join(f'{TEAMS[t]} {sum(1 for x in selfp if x[0] == t)}' for t in TEAMS)}); json selfPass flags {sum(1 for t in TEAMS for e in JS[t]['events']['passes'] if e['selfPass'])}")
alias_equal = sum(1 for t, g, p in selfp if p["passerId"] != p["receiverId"])
print(f"  raw ids equal in all 27 (alias merge is not the cause: ids differing before aliasing {alias_equal}); other passes where canonical ids are equal but raw differ: "
      f"{sum(1 for g in ALL_GAMES for p in EV[g]['passes'] if p['passerId'] != p['receiverId'] and p['receiverId'] is not None and C(p['passerId']) == C(p['receiverId']))}")
print("  attribute profile: " + str(dict(collections.Counter((bool(p['inbounds']) if p['inbounds'] is not None else None, bool(p['complete']), bool(p['turnover']), bool(p['assistOpp']), bool(p['ledToShot'])) for t, g, p in selfp))))
print("   (inbounds, complete, turnover, assistOpp, ledToShot) -> count")
print(f"  distance field: {collections.Counter(p['distance'] if p['distance'] is None else round(p['distance'], 1) for t, g, p in selfp)}; passerLoc == receiverLoc in {sum(1 for t, g, p in selfp if p['passerLoc'] and p['passerLoc'] == p['receiverLoc'])}; no location {sum(1 for t, g, p in selfp if not p['passerLoc'])}")
durs = [p["endFrame"] - p["startFrame"] for t, g, p in selfp]
print(f"  pass duration frames: min {min(durs)} median {statistics.median(durs)} max {max(durs)} (all other passes: median {statistics.median(p['endFrame'] - p['startFrame'] for g in ALL_GAMES for p in EV[g]['passes'] if p['endFrame'] is not None and p['passerId'] != p['receiverId']):.0f})")
# neighbouring events: touches (same player before and after?), handoffs/picks with the player in that possession
nb = collections.Counter()
ball_move = []
player_move = []
for t, g, p in selfp:
    d = EV[g]
    ts = sorted([x for x in d["touches"] if x["possessionId"] == p["possessionId"]], key=lambda x: x["startFrame"])
    before = [x for x in ts if x["endFrame"] <= p["startFrame"] + 2 and x["playerId"] == p["passerId"]]
    after = [x for x in ts if x["startFrame"] >= p["endFrame"] - 2 and x["playerId"] == p["passerId"]]
    nb["touch of same player ends at the release"] += bool(before and abs(before[-1]["endFrame"] - p["startFrame"]) <= 2)
    nb["touch of same player starts at the reception"] += bool(after and abs(after[0]["startFrame"] - p["endFrame"]) <= 2)
    sh_next = [s for s in d["shots"] if s["possessionId"] == p["possessionId"] and p["endFrame"] <= s["startFrame"] <= p["endFrame"] + 100 and s["shooterId"] == p["receiverId"]]
    nb["same player shoots within 4 s"] += bool(sh_next)
    ho = [h for h in d["handoffs"] if h["possessionId"] == p["possessionId"] and abs(h["frame"] - p["startFrame"]) < 60]
    nb["handoff in the same possession within 60 frames"] += bool(ho)
    nb["handoff where this player is setter or receiver"] += any(h["setterId"] == p["passerId"] or h["receiverId"] == p["passerId"] for h in ho)
    a, b = TF[g].get(int(p["startFrame"])), TF[g].get(int(p["endFrame"]))
    if a and b and a["ball"] and b["ball"]:
        ball_move.append(dist(a["ball"], b["ball"]))
    pa, pb = find_player(a, C(p["passerId"])), find_player(b, C(p["passerId"]))
    if pa and pb:
        player_move.append(dist(pa[1:3], pb[1:3]))
print(f"  neighbouring events (of {len(selfp)}): {dict(nb)}")
print(f"  ball displacement start->end (ft): n {len(ball_move)}, median {statistics.median(ball_move):.1f}, max {max(ball_move):.1f}; passer displacement: median {statistics.median(player_move):.1f}, max {max(player_move):.1f}")
by_e = {e["id"]: e for t in TEAMS for e in JS[t]["events"]["passes"]}
arrow = [dist(by_e[p["id"]]["loc"], by_e[p["id"]]["recv"]) for t, g, p in selfp if by_e[p["id"]]["loc"] and by_e[p["id"]]["recv"]]
print(f"  page arrow length (json loc -> recv) for self passes: n {len(arrow)}, median {statistics.median(arrow):.1f} ft, max {max(arrow):.1f}, under 1 ft {sum(a < 1 for a in arrow)}")
print("  detail (team, id, inbounds, complete, assistOpp, frames, ball ft, passer ft, json arrow ft):")
for t, g, p in selfp:
    a, b = TF[g].get(int(p["startFrame"])), TF[g].get(int(p["endFrame"]))
    bm = dist(a["ball"], b["ball"]) if a and b and a["ball"] and b["ball"] else None
    pa, pb = find_player(a, C(p["passerId"])), find_player(b, C(p["passerId"]))
    pm = dist(pa[1:3], pb[1:3]) if pa and pb else None
    e = by_e[p["id"]]
    ar = dist(e["loc"], e["recv"]) if e["loc"] and e["recv"] else None
    print(f"     {TEAMS[t][:3]} {p['id']:<22} inb {p['inbounds']!s:<5} cmp {p['complete']!s:<5} aOpp {p['assistOpp']!s:<5} frames {p['endFrame'] - p['startFrame']:>3} ball {bm and round(bm, 1)} passer {pm and round(pm, 1)} arrow {ar and round(ar, 1)}")
passes_total = sum(len(JS[t]["events"]["passes"]) for t in TEAMS)
print(f"  share of all json passes: {len(selfp)} of {passes_total}; of the 27, passes that are on the page's assist links: {sum(1 for t, g, p in selfp if by_e[p['id']]['shot'])}")

# ====================================================================== 5. replay
print("\n== 5. replay clips")


def decode(g, period):
    j = json.loads((OUT / "replay" / str(g) / f"track_p{period}.json").read_text())
    raw = base64.b64decode(j["b64"])
    n = j["n"]
    idx = struct.unpack(f"<{n}i", raw[:4 * n])
    rows = [struct.unpack("<27h", raw[4 * n + 54 * i: 4 * n + 54 * (i + 1)]) for i in range(n)]
    return idx, rows, j


RD = {}
for g in ALL_GAMES:
    RD[g] = json.loads((OUT / "replay" / str(g) / "game.json").read_text())
    print(f"  game {g}: clips {len(RD[g]['possessions'])}, raw possessions {len(EV[g]['possessions'])}, lineups {len(RD[g]['lineups'])}, periods {RD[g]['periods']}")
    cmp(f"{g} clip count = possession count", len(RD[g]["possessions"]), len(EV[g]["possessions"]))
    cmp(f"{g} clip ids = possession ids", sorted(c["id"] for c in RD[g]["possessions"]), sorted(p["id"] for p in EV[g]["possessions"]))
DEC = {}
for g in ALL_GAMES:
    for per in RD[g]["periods"]:
        DEC[g, per] = decode(g, per)

# coverage of every clip and 'frames inside the possession' for every clip (mine, from raw events)
POSS_TABLES = ("shots", "free_throws", "rebounds", "turnovers", "fouls", "picks", "drives", "closeouts", "isolations", "handoffs", "posts", "off_ball_screens")
all_ok_f0 = all_ok_cov = 0
n_clips = 0
min_frames = 10 ** 9
f1_disagree = []
for g in ALL_GAMES:
    last = collections.defaultdict(int)
    for tb in POSS_TABLES:
        for e in EV[g][tb]:
            f = e.get("frame") or e.get("startFrame") or e.get("touchFrame")
            if tb == "drives" and e.get("endFrame"):
                f = max(f, e["endFrame"])
            last[e["possessionId"]] = max(last[e["possessionId"]], int(f))
    pmap = {p["id"]: p for p in EV[g]["possessions"]}
    for c in RD[g]["possessions"]:
        n_clips += 1
        p = pmap[c["id"]]
        exp_f1 = max(p["endFrame"], last[p["id"]]) + 38
        if c["f0"] != p["startFrame"] or c["f1"] != exp_f1:
            f1_disagree.append((c["id"], c["f0"], p["startFrame"], c["f1"], exp_f1))
        idx, rows, _ = DEC[g, c["period"]]
        k = sum(1 for i in idx if c["f0"] <= i <= c["f1"])
        min_frames = min(min_frames, k)
        all_ok_cov += k >= 8
print(f"  all {n_clips} clips: f0 = possession startFrame and f1 = max(end frame, last event frame) + 38 per my recomputation: {n_clips - len(f1_disagree)} agree, {len(f1_disagree)} differ {f1_disagree[:3]}; "
      f"packed frames inside the span: min {min_frames}, clips with >= 8: {all_ok_cov} of {n_clips}")
cmp("clips f0/f1 agree with raw", len(f1_disagree), 0)
cmp("every clip has >= 8 packed frames", all_ok_cov, n_clips)
# are all events of the possession inside its clip?
out_list = []
n_ev = 0
for g in ALL_GAMES:
    cm = {c["id"]: c for c in RD[g]["possessions"]}
    for tb in POSS_TABLES:
        for e in EV[g][tb]:
            f = int(e.get("frame") or e.get("startFrame") or e.get("touchFrame"))
            c = cm[e["possessionId"]]
            n_ev += 1
            if not (c["f0"] <= f <= c["f1"]):
                out_list.append((tb, e["id"], f, c["f0"], c["f1"]))
print(f"  events of the 12 possession tables in the four games: {n_ev}; lying outside their own clip's [f0, f1]: {len(out_list)}")
for o in out_list:
    print(f"     {o}")
print("   (both are off_ball_screens rows, a table L1 does not use; the provider's frame is ~8,000 frames away from its possession)")
cmp("events of the layers L1 builds (shots, drives, picks, free throws...) outside their clip", sum(1 for o in out_list if o[0] != "off_ball_screens"), 0)

# 3 random clips decoded and checked against raw tracking
crng = random.Random(20261118)
picked = [(g, c) for g in ALL_GAMES for c in RD[g]["possessions"]]
for g, c in crng.sample(picked, 3):
    idx, rows, j = DEC[g, c["period"]]
    sel = [(i, r) for i, r in zip(idx, rows) if c["f0"] <= i <= c["f1"]]
    wanted = {i for i, _ in sel}
    raw = read_frames(g, wanted)
    lu = RD[g]["lineups"]
    pl = RD[g]["players"]
    poss = next(p for p in EV[g]["possessions"] if p["id"] == c["id"])
    print(f"\n  clip {c['id']} (game {g}, period {c['period']}, {c['team']} offence, start {c['start']}, outcome {c['outcome']}, pts {c['pts']}, leftHoop {c['leftHoop']}): "
          f"span {c['f0']}..{c['f1']}, {len(sel)} packed frames")
    clocks = [r[0] / 10 for _, r in sel]
    print(f"     frame indices in span: first {sel[0][0]}, last {sel[-1][0]}, step {collections.Counter(b - a for (a, _), (b, _) in zip(sel, sel[1:])).most_common(3)}; "
          f"clock {clocks[0]:.1f} -> {clocks[-1]:.1f}; possession clock {poss['startGameClock']:.1f} -> {poss['endGameClock']:.1f}; "
          f"period of tracking at the frames: {sorted({raw[i]['period'] for i in wanted})}")
    five = 0
    coord_missing = 0
    exact = 0
    cmpn = 0
    maxdiff = 0.0
    on_off = set()
    for i, r in sel:
        h_ids, a_ids = lu[r[2]]
        if len(h_ids) == 5 and len(a_ids) == 5:
            five += 1
        vals = r[4:24]
        coord_missing += sum(1 for v in vals if v == -32768)
        rec = raw[i]
        if set(h_ids) != set(rec["home"]) or set(a_ids) != set(rec["away"]):
            print(f"     lineup differs from raw at frame {i}")
        # compare positions in lineup order (sorted by id, home then away)
        for k, pid in enumerate(sorted(h_ids) + sorted(a_ids)):
            src = rec["home"].get(pid) or rec["away"].get(pid)
            dx, dy = r[4 + 2 * k] / 10 - src[0], r[5 + 2 * k] / 10 - src[1]
            maxdiff = max(maxdiff, abs(dx), abs(dy))
            cmpn += 1
        on_off |= set(h_ids if c["team"] == "H" else a_ids)
    print(f"     five a side (5 home + 5 away in the lineup, all 10 coordinates present): {five} of {len(sel)} frames; missing coordinates {coord_missing}; "
          f"decoded positions vs raw tracking over {cmpn} player-frames: max abs difference {maxdiff:.3f} ft (packing rounds to 0.1 ft)")
    off_set = set(poss["offPlayerIds"])
    print(f"     possession offPlayerIds {sorted(off_set)} all appear on the offence side in the clip's frames: {off_set <= on_off} (side players seen {len(on_off)})")
    inside = [min(max(raw[i]["clock"], 0), 10000) for i in wanted]
    ok_in = c["f0"] <= sel[0][0] and sel[-1][0] <= c["f1"] and five == len(sel) and coord_missing == 0 and maxdiff <= 0.051
    tally["MATCH" if ok_in else "MISMATCH"] += 1
    # a shot of the possession: shooter's decoded position (rotated with leftHoop) vs the shot location
    for s in [s for s in EV[g]["shots"] if s["possessionId"] == c["id"]][:2]:
        near = min(sel, key=lambda t: abs(t[0] - s["startFrame"]))
        h_ids, a_ids = lu[near[1][2]]
        order = sorted(h_ids) + sorted(a_ids)
        if s["shooterId"] in order:
            k = order.index(s["shooterId"])
            x, y = near[1][4 + 2 * k] / 10, near[1][5 + 2 * k] / 10
            pg = norm(x, y, c["leftHoop"])
            print(f"     shot {s['id']}: frame {s['startFrame']} nearest packed frame {near[0]}; shooter rotated with leftHoop [{pg[0]:.1f}, {pg[1]:.1f}] vs shot location "
                  f"[{s['location'][0]:.1f}, {s['location'][1]:.1f}] ({dist(pg, s['location']):.1f} ft)" if s.get("location") else f"     shot {s['id']}: no location")
# five-a-side and decoding over every packed frame of the four games
bad5 = tot_f = 0
mism_lineup = 0
for (g, per), (idx, rows, j) in DEC.items():
    lu = RD[g]["lineups"]
    for r in rows:
        tot_f += 1
        h, a = lu[r[2]]
        if len(h) != 5 or len(a) != 5 or any(v == -32768 for v in r[4:24]):
            bad5 += 1
print(f"\n  every packed frame in the four games: {tot_f}; not five a side or with a missing coordinate: {bad5}")
cmp("packed frames not 5v5", bad5, 0)
# every kept frame is 5v5 in raw too? (raw: frames with players, frameIdx %3 == 0) -- done for 114234 only through the packed frames compare above;
# G7 (independent) on one game
print("\n  G7 independent, game 188630:")
g = 188630
d = EV[g]
pts = collections.defaultdict(int)
for s in d["shots"]:
    if s["outcome"] is True:
        pts[s["possessionId"]] += 3 if s["three"] else 2
for f in d["free_throws"]:
    if f["outcome"] is True:
        pts[f["possessionId"]] += 1
dis = [(p["id"], pts.get(p["id"], 0), p["ptsScored"]) for p in d["possessions"] if pts.get(p["id"], 0) != p["ptsScored"]]
known = {p["id"] for p in d["possessions"]}
orph = [e["id"] for tb in POSS_TABLES for e in d[tb] if e.get("possessionId") not in known]
print(f"  possessions {len(known)}; points from made shots + made free throws equal ptsScored in {len(known) - len(dis)}; disagreeing {dis}; events without a possession {orph}")
home_pts = sum((3 if s["three"] else 2) for s in d["shots"] if s["outcome"] is True and s["offTeamId"] == GD[g]["homeTeam"]["teamId"]) + sum(1 for f in d["free_throws"] if f["outcome"] is True and f["offTeamId"] == GD[g]["homeTeam"]["teamId"])
away_pts = sum((3 if s["three"] else 2) for s in d["shots"] if s["outcome"] is True and s["offTeamId"] != GD[g]["homeTeam"]["teamId"]) + sum(1 for f in d["free_throws"] if f["outcome"] is True and f["offTeamId"] != GD[g]["homeTeam"]["teamId"])
print(f"  score from events {home_pts}-{away_pts}; published {MATCH[g]['home_score']}-{MATCH[g]['away_score']}")
cmp("G7 disagreeing possessions", len(dis), 0)
cmp("G7 orphan events", len(orph), 0)
cmp("G1 home", home_pts, MATCH[g]["home_score"])
cmp("G1 away", away_pts, MATCH[g]["away_score"])
def off_pts(c):
    return sum((3 if s["three"] else 2) for s in d["shots"] if s["possessionId"] == c["id"] and s["outcome"] is True and s["offTeamId"] == c["offTeamId"]) \
        + sum(1 for f in d["free_throws"] if f["possessionId"] == c["id"] and f["outcome"] is True and f["offTeamId"] == c["offTeamId"])


cmp("clip pts (offence side) vs my recomputation, clips that differ", sum(1 for c in RD[g]["possessions"] if c["pts"] != off_pts(c)), 0)

print(f"\n== tally: {tally['MATCH']} MATCH, {tally['MISMATCH']} MISMATCH (the mismatches are the findings printed above: pick y sign x3 teams, 2b pass receivers x1)")
