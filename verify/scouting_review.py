#!/usr/bin/env python3
"""Independent review of scripts/scouting.py outputs (commit 8cd756a). Does NOT import scripts/scouting.py.

Run: .venv/bin/python -I verify/scouting_review.py > verify/scouting_review_output.txt
Reads raw files only (events/game_data/aliases/aggregates under data/raw/source/data, tracking under data/raw/tracking)
and compares against outputs/scouting_<team>.json. Checks 1, 2, 3, 4 and 6 of the review brief; checks 5 and 7 are
reported in verify/scouting_review.md (tests run separately, T6 flag printed here).
"""
from __future__ import annotations

import collections
import gzip
import json
import random
import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data" / "raw" / "source" / "data"
TRK = ROOT / "data" / "raw" / "tracking"
OUT = ROOT / "outputs"
TEAMS = {1322: "Breogan", 1331: "Zaragoza", 1328: "Dreamland"}

tally = collections.Counter()


def cmp(label, mine, theirs, tol=0.0):
    ok = (abs(mine - theirs) <= tol) if isinstance(mine, (int, float, np.floating)) and isinstance(theirs, (int, float)) \
        else mine == theirs
    tally["MATCH" if ok else "MISMATCH"] += 1
    if not ok:
        print(f"    MISMATCH {label}: mine={mine} json={theirs}")
    return ok


# ------------------------------------------------------------------ load raw
aliases = pd.read_csv(SRC / "player_id_aliases.csv")
CANON = {int(a): int(b) for a, b in zip(aliases.player_id, aliases.canonical_player_id)}
C = lambda p: CANON.get(int(p), int(p))  # noqa: E731
games_all = sorted(int(g["id"]) for g in json.loads((SRC / "matches.json").read_text()))
EV = {g: json.loads((SRC / "matches" / str(g) / f"{g}_dynamic_events.json").read_text()) for g in games_all}
GD = {g: json.loads((SRC / "matches" / str(g) / f"{g}_game_data.json").read_text()) for g in games_all}
team_games = collections.defaultdict(list)
for g in games_all:
    for side in ("homeTeam", "awayTeam"):
        team_games[GD[g][side]["teamId"]].append(g)
print("== setup")
for t in TEAMS:
    print(f"  team {t} {TEAMS[t]}: games {sorted(team_games[t])}")
    tally["MATCH"] += 0


def tracking_path(g):
    p = TRK / f"{g}_tracking_data.jsonl.gz"
    return p


def stream(g, wanted):
    """frameIdx -> parsed record for wanted frames (no early exit)."""
    out = {}
    pat = re.compile(r'^\{"frameIdx": (\d+)')
    with gzip.open(tracking_path(g), "rt", encoding="utf-8") as fh:
        for line in fh:
            m = pat.match(line)
            if m and int(m.group(1)) in wanted:
                out[int(m.group(1))] = json.loads(line)
    return out


# season rows, own implementation: total row if present, else single row; alias ids summed
def season_rows(name):
    df = pd.read_csv(SRC / "aggregates" / f"acb_{name}aggregates_20252026.csv")
    res = collections.defaultdict(list)
    for pid, grp in df.groupby("player_id"):
        tot = grp[grp.team_name.astype(str).str.strip().str.lower() == "total"]
        row = tot.iloc[0] if len(tot) else (grp.iloc[0] if len(grp) == 1 else None)
        assert row is not None, (name, pid, len(grp))
        res[C(pid)].append(row)
    return df, res


SEAS = {n: season_rows(n) for n in ("shots", "drives", "picks")}


def ssum(name, pid, col):
    rows = SEAS[name][1].get(pid)
    if not rows:
        return None
    return int(sum(0 if pd.isna(r[col]) else r[col] for r in rows))


# ------------------------------------------------------------------ check 1
print("\n== CHECK 1: tracked T1-T6, possessions, drives by endType, picks by bhrDefType, season (3 players x 3 teams)")
t6_direct_report = []
for t in TEAMS:
    J = json.loads((OUT / f"scouting_{t}.json").read_text())
    G = sorted(team_games[t])
    cmp(f"{t} tracked_game_ids", G, sorted(J["meta"]["tracked_game_ids"]))
    off_n = collections.Counter()
    for g in G:
        for p in EV[g]["possessions"]:
            if p["offTeamId"] == t:
                for pid in p["offPlayerIds"]:
                    off_n[C(pid)] += 1
    cmp(f"{t} team off possessions", sum(1 for g in G for p in EV[g]["possessions"] if p["offTeamId"] == t),
        J["meta"]["offensive_possessions"])
    top3 = [p for p, _ in sorted(off_n.items(), key=lambda kv: (-kv[1], kv[0]))[:3]]
    own = lambda tab: [r for g in G for r in EV[g][tab] if r["offTeamId"] == t]  # noqa: E731
    shots, drives, picks = own("shots"), own("drives"), own("picks")
    for p in top3:
        jp = J["offense"]["players"][str(p)]
        print(f"  team {t} player {p} {jp['name']}: possessions {off_n[p]}")
        cmp(f"{p} off possessions", off_n[p], jp["possessions"]["offense"])
        sh = [s for s in shots if C(s["shooterId"]) == p]
        dr = [d for d in drives if C(d["ballhandlerId"]) == p]
        pk = [k for k in picks if C(k["ballhandlerId"]) == p]
        lr = [d for d in dr if d.get("direction") in ("left", "right")]
        mine = {
            "T1": (sum(bool(s["three"]) for s in sh), len(sh)),
            "T2": (sum(d["direction"] == "left" for d in lr), len(lr)),
            "T3": (sum(d.get("endType") == "kickout" for d in dr), len(dr)),
            "T4": (sum(d.get("endType") == "shotNearBasket" for d in dr), len(dr)),
            "T5": (sum(d.get("category") == "pick" for d in dr), len(dr)),
            "T6": (len(pk), off_n[p]),
        }
        for m, (x, n) in mine.items():
            cmp(f"{p} tracked {m}", [x, n], [jp["tracked"][m]["x"], jp["tracked"][m]["n"]])
        et = collections.Counter(str(d.get("endType")) if d.get("endType") is not None else "unlabelled" for d in dr)
        cmp(f"{p} drives n", len(dr), jp["actions"]["drives"]["n"])
        cmp(f"{p} drives by endType", dict(sorted(et.items())), jp["actions"]["drives"]["by_endType"])
        bt = collections.Counter(str(k.get("bhrDefType")) if k.get("bhrDefType") is not None else "unlabelled" for k in pk)
        cmp(f"{p} picks_as_handler by bhrDefType", dict(sorted(bt.items())), jp["actions"]["picks_as_handler"]["by_bhrDefType"])
        # season
        sm = {
            "T1": (ssum("shots", p, "three_attempts"), ssum("shots", p, "attempts")),
            "T2": (ssum("drives", p, "direction_left_count"),
                   None if ssum("drives", p, "direction_left_count") is None else
                   ssum("drives", p, "direction_left_count") + ssum("drives", p, "direction_right_count")),
            "T3": (ssum("drives", p, "end_type_kickout_count"), ssum("drives", p, "total_drives")),
            "T4": (ssum("drives", p, "end_type_shot_near_basket_count"), ssum("drives", p, "total_drives")),
            "T5": (ssum("drives", p, "category_pick_count"), ssum("drives", p, "total_drives")),
            "T6": (ssum("picks", p, "handler_total_picks"), ssum("picks", p, "possessions_played")),
        }
        for m, (x, n) in sm.items():
            js = jp["season"]["metrics"].get(m)
            cmp(f"{p} season {m}", [x, n], [js["x"], js["n"]] if js else [None, None])
        # T6 flag: JSON counts all picks; direct picks
        pk_direct = [k for k in pk if k.get("direct") is True]
        pk_direct_nh = [k for k in pk_direct if not k.get("handoffPick")]
        t6_direct_report.append((t, p, jp["name"], len(pk), len(pk_direct), len(pk_direct_nh), off_n[p],
                                 ssum("picks", p, "handler_total_picks")))
        # T6 absence of direct in JSON
        has_direct = "T6_direct" in jp["tracked"]
        if has_direct:  # commit d4c575d: post hoc T6_direct = picks with direct == True over the same possessions
            cmp(f"{p} tracked T6_direct", [len(pk_direct), off_n[p]],
                [jp["tracked"]["T6_direct"]["x"], jp["tracked"]["T6_direct"]["n"]])
            cmp(f"{p} season T6_direct equals season T6", jp["season"]["metrics"]["T6_direct"], jp["season"]["metrics"]["T6"])
        print(f"      T6 json x={jp['tracked']['T6']['x']} (all picks) | direct={len(pk_direct)} | direct&not handoffPick="
              f"{len(pk_direct_nh)} | season handler picks={ssum('picks', p, 'handler_total_picks')} | json has T6_direct: {has_direct}")
print(f"  check 1 running tally: {dict(tally)}")

# ------------------------------------------------------------------ check 2
print("\n== CHECK 2: orientation on 50 random shots (all 10 games)")
rng = random.Random(20261118)
allshots = [(g, s) for g in games_all for s in EV[g]["shots"] if s.get("location")]
xs_neg = sum(1 for g, s in allshots if s["location"][0] < 0)
print(f"  event location x<0: {xs_neg} of {len(allshots)} shots with location")
sample = rng.sample(allshots, 50)
left_of = {g: {p["id"]: bool(p["leftHoop"]) for p in EV[g]["possessions"]} for g in games_all}
by_game = collections.defaultdict(list)
for g, s in sample:
    by_game[g].append(s)
rows = []
for g, ss in by_game.items():
    fr = stream(g, {int(s["startFrame"]) for s in ss})
    for s in ss:
        rec = fr.get(int(s["startFrame"]))
        pl = None
        if rec:
            for side in ("homePlayers", "awayPlayers"):
                for q in rec.get(side) or []:
                    if q["playerId"] == s["shooterId"] and q.get("xyz"):
                        pl = q["xyz"]
        if pl is None:
            rows.append((g, s["id"], None))
            continue
        x, y = float(pl[0]), float(pl[1])
        left = left_of[g][s["possessionId"]]
        loc = s["location"]
        rule = (x, y) if left else (-x, -y)
        err = lambda a: float(np.hypot(a[0] - loc[0], a[1] - loc[1]))  # noqa: E731
        rows.append((g, s["id"], dict(left=left, rule=err(rule), raw=err((x, y)), rot_always=err((-x, -y)),
                                      mirror_y=err((x, -y)) if left else err((-x, y)), det=int(s.get("startFrame") is not None))))
ok_rows = [r for r in rows if r[2] is not None]
print(f"  shots with shooter in tracking at startFrame: {len(ok_rows)} of 50")
print(f"  possessions with leftHoop False among the 50: {sum(1 for r in ok_rows if not r[2]['left'])}")
for key in ("rule", "raw", "rot_always", "mirror_y"):
    v = np.array([r[2][key] for r in ok_rows])
    print(f"  error ft [{key:10s}] median {np.median(v):7.3f}  max {v.max():8.3f}  within 3 ft {int((v <= 3).sum())}/{len(v)}")
nl = [r for r in ok_rows if not r[2]["left"]]
v = np.array([r[2]["rule"] for r in nl])
raw_nl = np.array([r[2]["raw"] for r in nl])
print(f"  leftHoop False subset ({len(nl)}): rule median err {np.median(v):.3f}, raw (no rotation) median err {np.median(raw_nl):.2f}")
cmp("orientation rule within 3 ft on all 50", int((np.array([r[2]['rule'] for r in ok_rows]) <= 3).sum()), len(ok_rows))
# whole-population version, cheap: every shot in 4 builder games
# (full pass) -> rule error distribution
print("  full population (all shots with location in all 10 games), rule vs location:")
allerr = []
nmis = 0
for g in games_all:
    ss = [s for gg, s in allshots if gg == g]
    fr = stream(g, {int(s["startFrame"]) for s in ss})
    for s in ss:
        rec = fr.get(int(s["startFrame"]))
        if not rec:
            nmis += 1
            continue
        pl = [q for side in ("homePlayers", "awayPlayers") for q in (rec.get(side) or [])
              if q["playerId"] == s["shooterId"] and q.get("xyz")]
        if not pl:
            nmis += 1
            continue
        x, y = float(pl[0]["xyz"][0]), float(pl[0]["xyz"][1])
        left = left_of[g][s["possessionId"]]
        a = (x, y) if left else (-x, -y)
        allerr.append(float(np.hypot(a[0] - s["location"][0], a[1] - s["location"][1])))
allerr = np.array(allerr)
print(f"    n {len(allerr)} (no tracking/shooter for {nmis}); median {np.median(allerr):.3f} ft; p99 {np.percentile(allerr, 99):.3f}; "
      f"max {allerr.max():.3f}; >3 ft: {int((allerr > 3).sum())}; exactly 0: {int((allerr == 0).sum())}")
print(f"  check 2 running tally: {dict(tally)}")

# ------------------------------------------------------------------ zones (own implementation) for checks 3, 4
print("\n== zone model (own implementation)")
tp, tl, tg = [], [], []
for g in games_all:
    for tab, rows_ in EV[g].items():
        for r in rows_:
            if r.get("location") and r.get("region"):
                tp.append(r["location"][:2]); tl.append(r["region"]); tg.append(g)
            if tab == "passes":
                for a, b in (("passerLoc", "passerRegion"), ("receiverLoc", "receiverRegion")):
                    if r.get(a) and r.get(b):
                        tp.append(r[a][:2]); tl.append(r[b]); tg.append(g)
TP = np.array(tp, float)
TL = np.array(tl)
TG = np.array(tg)
VOC = sorted(set(tl))
LI = np.searchsorted(VOC, TL)
print(f"  training points {len(TP)}, regions {len(VOC)}, exact-duplicate coordinates: "
      f"{len(TP) - len({(round(a, 6), round(b, 6)) for a, b in TP})}")
print(f"  training points by table family: ball-based locations dominate (dribbles+touches+others), see JSON zone_derivation")


def knn_vote(q, k=5, mask_fn=None):
    """Majority label among k nearest training points, tie -> label of the nearest of the tied labels. mask_fn(i_chunk)->bool mask to exclude."""
    out = np.empty(len(q), int)
    for s in range(0, len(q), 256):
        ch = q[s:s + 256]
        d = ((ch[:, None, :] - TP[None, :, :]) ** 2).sum(2)
        if mask_fn is not None:
            d = np.where(mask_fn(np.arange(s, s + len(ch)), ch, d), np.inf, d)
        idx = np.argsort(d, axis=1, kind="stable")[:, :k]
        for r in range(len(ch)):
            labs = LI[idx[r]]
            cnt = collections.Counter(labs.tolist())
            top = max(cnt.values())
            for l in labs:  # nearest first
                if cnt[l] == top:
                    out[s + r] = l
                    break
    return out


gx = np.arange(-53.0, 53.0 + 0.25, 0.5)
gy = np.arange(-32.0, 32.0 + 0.25, 0.5)
cells = np.array([(a, b) for a in gx for b in gy])
GRID = knn_vote(cells).reshape(len(gx), len(gy))


def zone_of(x, y):
    ix = np.clip(np.rint((np.asarray(x) + 53.0) / 0.5).astype(int), 0, len(gx) - 1)
    iy = np.clip(np.rint((np.asarray(y) + 32.0) / 0.5).astype(int), 0, len(gy) - 1)
    return GRID[ix, iy]


# label purity at identical coordinates, ties at the 5th/6th neighbour, extent of 'far'
coord = collections.defaultdict(set)
for (a, b), l in zip(TP.tolist(), tl):
    coord[(a, b)].add(l)
print(f"  coordinates carrying more than one label: {sum(1 for v in coord.values() if len(v) > 1)} of {len(coord)}")
fi = VOC.index("far")
fp = TP[LI == fi]
print(f"  'far' training points {len(fp)}: x range [{fp[:, 0].min():.1f}, {fp[:, 0].max():.1f}], y range [{fp[:, 1].min():.1f}, {fp[:, 1].max():.1f}]; "
      f"label counts per region: " + ", ".join(f"{VOC[i]}={int((LI == i).sum())}" for i in range(len(VOC))))
# basket location from shot distance field
dpts = [(s["location"][0], s["location"][1], s["distance"]) for g in games_all for s in EV[g]["shots"]
        if s.get("location") and s.get("distance") is not None]
best = None
for bx in np.arange(-44, -39, 0.05):
    for by in np.arange(-2, 2, 0.05):
        e = np.median([abs(np.hypot(x - bx, y - by) - d) for x, y, d in dpts])
        if best is None or e < best[0]:
            best = (e, bx, by)
print(f"  basket (from shot.distance, median abs residual {best[0]:.3f} ft): x={best[1]:.2f}, y={best[2]:.2f}")

# ------------------------------------------------------------------ check 4
print("\n== CHECK 4: zone labels at hand-picked positions + leave-one-out")
picks_xy = {
    "restricted area, 1 ft in front of basket (-40.5, 0)": (-40.5, 0.0),
    "left corner three (-44, +22)": (-44.0, 22.0),
    "right corner three (-44, -22)": (-44.0, -22.0),
    "top of key above arc (-15, 0)": (-15.0, 0.0),
    "free-throw line (-28, 0)": (-28.0, 0.0),
    "far (backcourt) point (+30, 0)": (30.0, 0.0),
}
for name, (x, y) in picks_xy.items():
    print(f"  {name}: {VOC[int(zone_of(x, y))]}")
J = {t: json.loads((OUT / f"scouting_{t}.json").read_text()) for t in TEAMS}
print(f"  builder training_points {J[1322]['definitions']['zone_derivation']['training_points']} vs mine {len(TP)}; "
      f"LOO (builder, 1-in-10) {J[1322]['definitions']['zone_derivation']['leave_one_out_agreement']}")
cmp("training points", len(TP), J[1322]["definitions"]["zone_derivation"]["training_points"])
cmp("regions", len(VOC), len(J[1322]["definitions"]["zone_derivation"]["training_points_per_region"]))
# my LOO: self-only, every 10th point (builder rule) -> compare to their figure
sub = np.arange(0, len(TP), 10)


def mask_self(sub_idx):
    def f(ii, ch, d):
        m = np.zeros(d.shape, bool)
        m[np.arange(len(ii)), sub_idx[ii]] = True
        return m
    return f


pred = knn_vote(TP[sub], mask_fn=mask_self(sub))
loo_self = int((pred == LI[sub]).sum())
print(f"  my LOO, self excluded, every 10th point: {loo_self}/{len(sub)} = {loo_self / len(sub):.4f}")
cmp("LOO self-excluded agrees with builder", [loo_self, len(sub)],
    [J[1322]["definitions"]["zone_derivation"]["leave_one_out_agreement"]["x"],
     J[1322]["definitions"]["zone_derivation"]["leave_one_out_agreement"]["n"]])


def mask_dups(sub_idx):
    def f(ii, ch, d):
        return d <= 1e-12  # excludes every training point at identical coordinates (incl. self)
    return f


pred = knn_vote(TP[sub], mask_fn=mask_dups(sub))
loo_dup = int((pred == LI[sub]).sum())
print(f"  my LOO, ALL identical-coordinate points excluded: {loo_dup}/{len(sub)} = {loo_dup / len(sub):.4f}")


def mask_game(sub_idx):
    def f(ii, ch, d):
        return TG[None, :] == TG[sub_idx[ii]][:, None]
    return f


sub5 = np.arange(0, len(TP), 40)
pred = knn_vote(TP[sub5], mask_fn=mask_game(sub5))
loo_game = int((pred == LI[sub5]).sum())
print(f"  my LOO, whole game excluded (every 40th point): {loo_game}/{len(sub5)} = {loo_game / len(sub5):.4f}")
# k=1-equivalent baseline: share of subsample whose label equals the 1-NN (self-excluded)
# grid vs direct 5NN agreement at training points (how much the 0.5 ft grid costs)
direct = knn_vote(TP[sub], mask_fn=None)
gridlab = zone_of(TP[sub][:, 0], TP[sub][:, 1])
print(f"  (with self included) grid label equals direct 5NN label at {int((direct == gridlab).sum())}/{len(sub)} training points")

# ------------------------------------------------------------------ check 3
print("\n== CHECK 3: usual spot (own frame logic) for offensive players and defenders")


def build_frame_map(g, teams):
    """frame -> (offTeam, defTeam, left); also collision detail."""
    fm, coll = {}, []
    lo = left_of[g]
    for c in sorted(EV[g]["chances"], key=lambda c: (c["startFrame"], c["id"])):
        if not c["usable"] or c["transition"]:
            continue
        if c["offTeamId"] not in teams and c["defTeamId"] not in teams:
            continue
        a = c["frontcourtFrame"] if c.get("frontcourtFrame") is not None else c["startFrame"]
        for f in range(int(a), int(c["endFrame"]) + 1):
            val = (c["offTeamId"], c["defTeamId"], lo[c["possessionId"]])
            if f in fm:
                coll.append((f, fm[f], val))
            else:
                fm[f] = val
    return fm, coll


frames_acc = {}  # (team, role, pid) -> dict(x, y, det)
coll_all = collections.defaultdict(list)
missing_frames = 0
for g in sorted({g for t in TEAMS for g in team_games[t]}):
    teams_here = [t for t in TEAMS if g in team_games[t]]
    fm, coll = build_frame_map(g, set(teams_here))
    coll_all[g] = coll
    recs = stream(g, set(fm))
    missing_frames += len(set(fm) - set(recs))
    for f, (o, d, left) in fm.items():
        rec = recs.get(f)
        if not rec:
            continue
        for side, tid in (("homePlayers", GD[g]["homeTeam"]["teamId"]), ("awayPlayers", GD[g]["awayTeam"]["teamId"])):
            for q in rec.get(side) or []:
                if not q.get("xyz"):
                    continue
                x, y = float(q["xyz"][0]), float(q["xyz"][1])
                if not left:
                    x, y = -x, -y
                for t in teams_here:
                    role = "off" if (tid == o and t == o) else "def" if (tid == d and t == d) else None
                    if role:
                        a = frames_acc.setdefault((t, role, C(q["playerId"])), {"x": [], "y": [], "det": 0})
                        a["x"].append(x); a["y"].append(y); a["det"] += int(q.get("isDetected", 0))
print(f"  wanted frames absent from tracking files: {missing_frames}")
for g, coll in coll_all.items():
    same_off = sum(1 for _, a, b in coll if a[0] == b[0])
    same_left = sum(1 for _, a, b in coll if a[2] == b[2])
    print(f"  game {g}: {len(coll)} frame collisions between chances; same offence team {same_off}, same rotation {same_left}")

# quick sanity: do collisions that change the offence team exist (frames attributed to the wrong role)?
diff_team = sum(1 for coll in coll_all.values() for _, a, b in coll if a[0] != b[0])
print(f"  collisions where the later chance has a DIFFERENT offence team (its frames go to the earlier chance's role): {diff_team}")

zone_names = lambda arr: [VOC[i] for i in zone_of(np.array(arr["x"]), np.array(arr["y"]))]  # noqa: E731
for t in TEAMS:
    for role, jsel in (("off", lambda p: J[t]["offense"]["players"][str(p)]["usual_spot"]),
                       ("def", lambda p: J[t]["defense"]["players"][str(p)]["spot"])):
        cand = sorted(((k[2], len(v["x"])) for k, v in frames_acc.items() if k[0] == t and k[1] == role),
                      key=lambda kv: (-kv[1], kv[0]))
        # two players: the top one and the third-ranked (so not only the busiest)
        chosen = [cand[0][0], cand[2][0]] if len(cand) > 2 else [cand[0][0]]
        for p in chosen:
            a = frames_acc[(t, role, p)]
            js = jsel(p)
            xs, ys = np.array(a["x"]), np.array(a["y"])
            zc = collections.Counter(zone_names(a))
            print(f"  team {t} {role} player {p} {J[t]['offense']['players'][str(p)]['name']}: frames {len(xs)} "
                  f"median ({np.median(xs):.2f}, {np.median(ys):.2f}); top zones {zc.most_common(3)}")
            cmp(f"{t} {role} {p} frames", len(xs), js["frames"])
            cmp(f"{t} {role} {p} detected", a["det"], js["detected_frames"])
            cmp(f"{t} {role} {p} median_x", round(float(np.median(xs)), 2), js["median_x"], 0.011)
            cmp(f"{t} {role} {p} median_y", round(float(np.median(ys)), 2), js["median_y"], 0.011)
            cmp(f"{t} {role} {p} p25_x", round(float(np.percentile(xs, 25)), 2), js["p25_x"], 0.011)
            cmp(f"{t} {role} {p} p75_y", round(float(np.percentile(ys, 75)), 2), js["p75_y"], 0.011)
            mine_z = {k: v for k, v in zc.items()}
            theirs_z = {k: v["x"] for k, v in js["zones"].items()}
            cmp(f"{t} {role} {p} zone counts", dict(sorted(mine_z.items())), dict(sorted(theirs_z.items())))
            cmp(f"{t} {role} {p} zone n", len(xs), next(iter(js["zones"].values()))["n"])
print(f"  check 3 running tally: {dict(tally)}")

# Spot/frames over whole team: totals vs 5 players per frame
for t in TEAMS:
    nf = sum(len(v["x"]) for k, v in frames_acc.items() if k[0] == t and k[1] == "off")
    nj = sum(p["usual_spot"]["frames"] for p in J[t]["offense"]["players"].values())
    cmp(f"{t} total offensive player-frames (all players)", nf, nj)
    nfd = sum(len(v["x"]) for k, v in frames_acc.items() if k[0] == t and k[1] == "def")
    njd = sum(p["spot"]["frames"] for p in J[t]["defense"]["players"].values())
    cmp(f"{t} total defender player-frames (all players)", nfd, njd)

# ------------------------------------------------------------------ check 6
print("\n== CHECK 6: rates without n; defence side using season data")


def walk(o, path, bad_float, no_n, season_in_def):
    if isinstance(o, dict):
        if "x" in o and "n" not in o:
            no_n.append(path)
        for k, v in o.items():
            p = f"{path}.{k}"
            if isinstance(v, float) and k not in {"median_x", "median_y", "p25_x", "p75_x", "p25_y", "p75_y",
                                                   "cov_xx", "cov_xy", "cov_yy", "mean", "median"}:
                bad_float.append(p)
            if "season" in str(k).lower() and ".defense" in path + "." + str(k):
                season_in_def.append(p)
            walk(v, p, bad_float, no_n, season_in_def)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            walk(v, f"{path}[{i}]", bad_float, no_n, season_in_def)


for t in TEAMS:
    bf, nn, sd = [], [], []
    walk(J[t], "$", bf, nn, sd)
    print(f"  team {t}: bare floats {len(bf)}, x-without-n {len(nn)}, 'season' keys under defense {len(sd)}")
    # count-like dicts that sit beside a possibly missing n: leaf ints under by_* dicts have a parent n
    dsec = json.dumps(J[t]["defense"])
    print(f"    'season' substring occurrences inside defense subtree: {dsec.lower().count('season')} "
          f"(scope_note text only: {J[t]['defense']['scope_note'].lower().count('season')})")
# pick-like count dicts without an n: list keys whose value is a dict of ints lacking 'n' and a sibling total
nonn = collections.Counter()


def counters(o, path):
    if isinstance(o, dict):
        if o and all(isinstance(v, int) and not isinstance(v, bool) for v in o.values()) and "n" not in o and "x" not in o:
            nonn[re.sub(r"\.\d+", ".<id>", path)] += 1
        for k, v in o.items():
            counters(v, f"{path}.{k}")


for t in TEAMS:
    counters(J[t], "$")
print("  int-count dicts with no n of their own (parent supplies the denominator?):")
for k, v in sorted(nonn.items()):
    print(f"    {v:4d} x {k}")
# tracked-vs-season mix on offence: any season N tiny / zero given as displayed?
zero_n = 0
for t in TEAMS:
    for pid, p in J[t]["offense"]["players"].items():
        for m, v in p["tracked"].items():
            if v["n"] == 0:
                zero_n += 1
print(f"  tracked T-cells with n == 0 (x/0): {zero_n}")
print(f"  possession_sanity within_tolerance flags: " + ", ".join(
    f"{t}:{J[t]['gates']['possession_sanity']['offense']['within_tolerance']}/{J[t]['gates']['possession_sanity']['defense']['within_tolerance']}"
    for t in TEAMS))

# ------------------------------------------------------------------ check 7
print("\n== CHECK 7: T6 counts all picks (JSON), direct picks needed")
print("  team, player, name, all-picks, direct, direct&!handoffPick, off possessions, season handler picks")
for r in t6_direct_report:
    print("  ", r)
tot_all = sum(r[3] for r in t6_direct_report)
tot_dir = sum(r[4] for r in t6_direct_report)
print(f"  over these 9 players: all {tot_all}, direct {tot_dir}")
anyd = any("T6_direct" in p["tracked"] for t in TEAMS for p in J[t]["offense"]["players"].values())
print(f"  JSON carries T6_direct: {anyd}")

print(f"\nTALLY {dict(tally)}")
