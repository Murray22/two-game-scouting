#!/usr/bin/env python3
"""Scouting data layer (spec: SCOUTING_SCOPE.md; metric definitions T1-T6: TWO_GAME_RECOVERY_SCOPE.md).

One deterministic command writes outputs/scouting_<teamId>.json for each team with two tracked games:
Leche Rio Breogan (1322), Casademont Zaragoza (1331), Dreamland Gran Canaria (1328).
Run from the repo root: .venv/bin/python -I scripts/scouting.py [--teams 1328 ...] [--out-dir DIR]

Raw counts only. Every rate-like quantity is stored as {"x": successes, "n": trials}; no shrinkage here.
Gates (tests/test_scouting.py proves each can fail):
  G1  tracked <= season for T1-T6 per player; inconsistent pairs are REPORTED (gates.G1), never failed on.
  G2  two runs give byte-identical JSON (sorted keys, floats rounded to 2 dp).
  G3  every rate-like field has x and n (find_bare_ratios walks the JSON).
  Sanity  sum of players' possessions vs 5 x team possessions (reported, with the gap).
  Orientation  normalised tracking equals the event location of each shot (fails loudly).
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from basketball_shot_trace.config import OUTPUTS_DIR, SOURCE_DIR, TRACKING_DIR  # noqa: E402
from basketball_shot_trace.dataset import event_bundle, list_games  # noqa: E402
from basketball_shot_trace.shot_trace import player_positions  # noqa: E402

TEAMS = {1322: [114234, 191313], 1331: [114234, 191313], 1328: [114086, 188630]}
FLOAT_DP = 2
UNLABELLED = "unlabelled"
SEASON_FILES = ("shots", "drives", "picks")
METRICS = ("T1", "T2", "T3", "T4", "T5", "T6")
# Floats are allowed only under these keys (positions, distances); everything else is an int or a string.
FLOAT_OK_KEYS = {"median_x", "median_y", "p25_x", "p75_x", "p25_y", "p75_y", "cov_xx", "cov_xy", "cov_yy", "mean", "median",
                 "peak_x", "peak_y", "bin_ft", "sigma_ft", "radius_ft"}
# Lists under these keys are court coordinates (feet), so they may hold floats.
FLOAT_OK_LIST_KEYS = {"core_region"}
RATE_WORDS = ("rate", "pct", "percent", "share", "ratio", "prop", "frac", "freq")
ORIENT_MAX_MEDIAN_ERR_FT = 0.5
ORIENT_MAX_BAD_FRACTION_NUM, ORIENT_MAX_BAD_FRACTION_DEN = 1, 50  # more than 2% of shots off by > 3 ft fails
ZONE_STEP = 0.5
ZONE_X = (-53.0, 53.0)
ZONE_Y = (-32.0, 32.0)
ZONE_K = 5
# Most common spot: a 2D density of the player's frames on a fixed half-court grid (definitions.usual_spot_peak)
PEAK_BIN = 2.0                 # ft
PEAK_SIGMA = 3.0               # ft, Gaussian smoothing
PEAK_X = (-47.0, 1.0)          # grid edges, attack frame (attacked basket at negative x); 24 x 25 bins
PEAK_Y = (-25.0, 25.0)
PEAK_RADIUS = 6.0              # ft, peak_share counts frames within this distance of the peak
CORE_MASS = 0.5                # core_region: the highest-density cells holding this share of the smoothed mass
CORE_MAX_POINTS = 40           # per polygon, after simplification

DEFINITIONS = {
    "ids": "All player ids are canonical ids from data/raw/source/data/player_id_aliases.csv, applied to the event tables, "
           "the tracking frames and the season files. Season rows of alias ids of one canonical player are summed.",
    "team_players": "Players listed per team: every player on the team's game_data roster in its two tracked games, plus any "
                    "id appearing in the team's possession lineups. Players with zero possessions have all-zero tracked counts.",
    "possessions": "Offensive possessions = rows of the possessions table with offTeamId == team; defensive = defTeamId == team. "
                   "A player's possession count is the number of those possessions whose offPlayerIds (defPlayerIds) "
                   "contain him. The lineup lists every player on court at any time in the possession, so the sum over "
                   "players can exceed 5 x team possessions (reported in gates.possession_sanity).",
    "orientation": "Tracking x,y is in a fixed court frame (teams swap ends at half time). Event locations are already in an "
                   "attack frame: the attacked basket is at negative x for every team. A possession's leftHoop flag says which "
                   "tracking end the offence attacks. Tracking (x, y) is normalised by (x, y) if leftHoop else (-x, -y), "
                   "a 180 degree rotation (not a mirror), which reproduces the event location of every shot "
                   "(gates.orientation). In this frame the attacked basket is at the negative-x end, 'left' and 'right' "
                   "are as the event tables use them (right = negative y).",
    "usual_spot_frames": "Frames counted: tracking frames of the team's chances with usable == True and transition == False, "
                         "from frontcourtFrame (startFrame if frontcourtFrame is missing) to endFrame inclusive, for each "
                         "of the team's players on court in that frame (5 per frame). A frame in two chances counts once, "
                         "for the earlier chance. Positions include extrapolated (isDetected 0) frames, counted in "
                         "usual_spot.detected_frames.",
    "usual_spot_median": "median_x and median_y are separate medians over those frames, in the normalised frame, in feet.",
    "usual_spot_peak": "Most common spot. peak_x, peak_y: centre of the highest cell of a 2D density of the same frames: a "
                       "histogram on a fixed grid of 2 ft bins (x from -47 to 1, y from -25 to 25; frames outside the grid "
                       "are left out of the histogram), smoothed by a Gaussian with sigma 3 ft (truncated at 4 sigma, zero "
                       "outside the grid). Ties go to the lowest x, then the lowest y. peak_share = {x: frames within 6 ft of "
                       "the peak, n: frames counted}. core_region: the 50% highest-density region of the same smoothed grid "
                       "(the highest cells holding half its mass), traced by marching squares (contourpy) at that density "
                       "level and simplified (Ramer-Douglas-Peucker, tolerance raised until each polygon has at most 40 "
                       "points); a list of polygons, each a list of [x, y] in feet, not closed (last point != first).",
    "usual_spot_spread": "p25_x, p75_x, p25_y, p75_y are the 25th and 75th percentiles (linear interpolation) of x and y over "
                         "the same frames; cov_xx, cov_xy, cov_yy are the sample (n-1) covariance matrix of (x, y), in "
                         "square feet.",
    "defender_spot": "defense.players[id].spot has the same fields as offence usual_spot, over frames of the OPPONENT's "
                     "usable, non-transition chances (same frame bounds as usual_spot_frames), for the team's players "
                     "on court. Positions use the opponent possession's rotation, so the basket the team defends is at "
                     "the negative-x end, the same end the offence map uses.",
    "zones": "Zones are SkillCorner's own region labels. For every event row with a location and a region (all event tables "
             "plus passer and receiver locations of passes, all 10 games) the (x, y) -> region pairs form the training set. "
             "A 0.5 ft grid over the court is labelled by the majority of the 5 nearest training points (ties go to the "
             "nearest point); a tracking point takes its nearest grid cell's label. Nothing is hand-drawn. "
             "usual_spot.zones[region] = {x: frames in zone, n: frames counted}. definitions.zone_derivation records the "
             "training-set size and a leave-one-out check.",
    "T1-T6": "As in TWO_GAME_RECOVERY_SCOPE.md. T1 three-point share: shots with three / shots (shooterId). T2 left drives: "
             "direction == left / drives with direction left or right. T3 kickout drives: endType == kickout / drives. "
             "T4 rim drives: endType == shotNearBasket / drives. T5 pick drives: category == pick / drives. "
             "T6 handler rate: picks with ballhandlerId == player / offensive possessions with the player in offPlayerIds "
             "(may exceed 1). Tracked events are the team's own offence (offTeamId == team) in its two games. Season "
             "x/n: T1 three_attempts/attempts; T2 direction_left_count/(left+right); T3 end_type_kickout_count/total_drives; "
             "T4 end_type_shot_near_basket_count/total_drives; T5 category_pick_count/total_drives; "
             "T6 handler_total_picks/possessions_played (picks file).",
    "T6_direct": "Post hoc (spec-flaw note in TWO_GAME_RECOVERY_SCOPE.md): T6 with the tracked numerator restricted to picks with "
                 "direct == True as ballhandler, over the same possessions as T6. The season side is T6's own x/n "
                 "(handler_total_picks matches direct picks). Not part of the registered primary; not in G1.",
    "season_rows": "Aggregates files acb_{shots,drives,picks}aggregates_20252026.csv. For a player id with a 'total' row "
                   "(traded players: team_name == 'total', team_id empty) that row is used; otherwise the single team row. "
                   "Count columns only; missing counts read as 0. games_played and possessions_played are given per file.",
    "season_shots": "catch_and_shoot / off_dribble use the cns_* and od_* columns (names read as catch-and-shoot / off-dribble). "
                    "This is an assumption from the column names: the tracked catchAndShoot flag is at most cns_attempts "
                    "for 99.5% of players (190 of 191 with both). The narrower cst_catch_and_shoot_* and "
                    "cst_dribble_pull_up_* columns are also given.",
    "season_picks": "Handler and screener results against each coverage use the columns that exist: handler "
                    "blitz/ice/over/switch/under; screener blitz/ice/show/soft/switch. n = picks against that coverage; "
                    "other keys are counts of that result among them.",
    "G1": "A player-metric pair is consistent when season x >= tracked x and season n >= tracked n (the study's rule). "
          "Pairs with tracked n >= 1 that fail are listed in gates.G1.inconsistent_pairs; players with no season row for "
          "the metric's file are listed separately. Nothing fails on them.",
    "defense_scope": "Defence is the two tracked games only. The season aggregates are offence-only player files, so no "
                     "season defensive profile exists in this data.",
    "picks_defended": "Picks with defTeamId == team. by_coverage keys are 'bhrDefType|scrDefType' (the pick's two "
                      "coverage labels); a missing label is 'unlabelled'. by_defender: as_ball_defender counts "
                      "ballhandlerDefId by bhrDefType, as_screener_defender counts screenerDefId by scrDefType; "
                      "by_defender_pair keys are 'ballhandlerDefId|screenerDefId'.",
    "matchups": "Matchups table rows whose possession has defTeamId == team. pairs['defender|offensive'] = possessions: "
                "distinct possessions with at least one row for that pair; frames: sum of (endFrame - startFrame) of "
                "those rows (rows overlap, so frames can exceed possession length).",
    "switch_definition": "Literal from the matchups table: a (possession, offensive player) pair is a switch pair when its rows "
                   "name two or more distinct defPlayerId. switch_pairs = {x: pairs with >= 2 distinct defenders, "
                   "n: pairs with >= 1 row}. defender_changes = {x: times consecutive rows (ordered by startFrame) of the "
                   "same pair change defender, n: consecutive row pairs}. Defender substitutions are not removed, so "
                   "a substitution mid-possession counts as a change. Per defender: x = pairs he is in that are "
                   "switch pairs, n = pairs he is in. pick_label_switch counts bhrDefType == 'switch' among picks "
                   "defended (picks table, a different source).",
    "closeouts": "Closeouts table rows with defTeamId == team, grouped by ballhandlerDefId (the closing defender; the table "
                 "has this id, so the breakdown is per defender, with a team total). Distances in feet: n non-missing, "
                 "mean, median of startDistance, touchDistance, endDistance.",
    "opponent_shots": "Shots with defTeamId == team, by region label: x made, n attempts. Region missing -> 'unlabelled'.",
    "season_vs_tracked": "Tracked counts come from the two games only; season counts come from the aggregates.",
}


# ---------------------------------------------------------------- generic helpers
def rnd(v):
    return round(float(v), FLOAT_DP)


def render(obj) -> str:
    """Canonical serialisation: sorted keys, fixed indent, trailing newline."""
    return json.dumps(obj, sort_keys=True, indent=1, ensure_ascii=False) + "\n"


def xn(x, n):
    return {"x": int(x), "n": int(n)}


def label(v):
    return UNLABELLED if v is None or (isinstance(v, float) and np.isnan(v)) else str(v)


def counter_dict(values):
    return {str(k): int(v) for k, v in sorted(Counter(values).items(), key=lambda kv: str(kv[0]))}


def find_bare_ratios(obj, path="$"):
    """G3: return paths of bare ratios. A rate-like key (name contains rate/pct/share/...) must hold a dict with
    x and n; any float must sit under a key in FLOAT_OK_KEYS; any dict with an 'x' must also have an 'n'."""
    bad = []
    if isinstance(obj, dict):
        if "x" in obj and "n" not in obj:
            bad.append(f"{path}: x without n")
        for k, v in obj.items():
            key = str(k)
            low = key.lower()
            if any(w in low for w in RATE_WORDS):
                if not (isinstance(v, dict) and "x" in v and "n" in v):
                    bad.append(f"{path}.{key}: rate-like key without x and n")
            if isinstance(v, float) and key not in FLOAT_OK_KEYS:
                bad.append(f"{path}.{key}: bare float {v}")
            if key in FLOAT_OK_LIST_KEYS and isinstance(v, list):
                bad.extend(_coordinate_list_problems(v, f"{path}.{key}"))
                continue
            bad.extend(find_bare_ratios(v, f"{path}.{key}"))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            if isinstance(v, float):
                bad.append(f"{path}[{i}]: bare float {v}")
            bad.extend(find_bare_ratios(v, f"{path}[{i}]"))
    return bad


def _coordinate_list_problems(obj, path) -> list[str]:
    """Inside a coordinate list only numbers and lists are allowed (no dicts, so no rate can hide there)."""
    if isinstance(obj, list):
        return [b for i, v in enumerate(obj) for b in _coordinate_list_problems(v, f"{path}[{i}]")]
    return [] if isinstance(obj, (int, float)) and not isinstance(obj, bool) else [f"{path}: not a coordinate ({obj!r})"]


def g1_pairs(players: dict) -> dict:
    """G1: compare tracked and season (x, n) for T1-T6. Reports, never raises."""
    inconsistent, no_season, checked = [], [], 0
    for pid in sorted(players, key=int):
        p = players[pid]
        for m in METRICS:
            t = p["tracked"][m]
            if t["n"] < 1:
                continue
            s = (p.get("season") or {}).get("metrics", {}).get(m)
            if s is None:
                no_season.append({"player": pid, "metric": m})
                continue
            checked += 1
            if s["x"] < t["x"] or s["n"] < t["n"]:
                inconsistent.append({"player": pid, "metric": m, "tracked": t, "season": s})
    return {
        "pairs_with_tracked_trials": checked + len(no_season),
        "pairs_checked_against_season": checked,
        "inconsistent_pairs": inconsistent,
        "n_inconsistent": len(inconsistent),
        "pairs_without_season_row": no_season,
    }


def possession_sanity(player_counts: dict, team_possessions: int) -> dict:
    total = int(sum(player_counts.values()))
    target = 5 * team_possessions
    gap = total - target
    return {
        "sum_player_possessions": total,
        "team_possessions": int(team_possessions),
        "gap": xn(abs(gap), target),
        "signed_gap": int(gap),
        "within_tolerance": bool(abs(gap) * 50 <= target),
        "tolerance": "gap at most 2 percent of target",
    }


# ---------------------------------------------------------------- ids and season files
def load_aliases(source_dir: Path) -> tuple[dict, dict]:
    df = pd.read_csv(source_dir / "data" / "player_id_aliases.csv")
    canon = {int(a): int(b) for a, b in zip(df.player_id, df.canonical_player_id)}
    names = {int(a): str(b) for a, b in zip(df.canonical_player_id, df.canonical_player_name)}
    return canon, names


def load_season(source_dir: Path, canon: dict) -> tuple[dict, dict]:
    """{file: {canonical id: [selected rows (dicts)]}}, plus a record of how rows were chosen."""
    out, info = {}, {}
    for name in SEASON_FILES:
        df = pd.read_csv(source_dir / "data" / "aggregates" / f"acb_{name}aggregates_20252026.csv")
        chosen: dict[int, list] = defaultdict(list)
        n_total_rows, n_multi = 0, 0
        for pid, grp in df.groupby("player_id", sort=True):
            totals = grp[grp.team_name.astype(str).str.lower() == "total"]
            if len(totals) == 1:
                row = totals.iloc[0]
                n_total_rows += 1
            elif len(grp) == 1:
                row = grp.iloc[0]
            else:
                raise SystemExit(f"{name}: player {pid} has {len(grp)} team rows and no total row")
            chosen[canon.get(int(pid), int(pid))].append(row.to_dict())
        n_multi = sum(1 for v in chosen.values() if len(v) > 1)
        out[name] = dict(chosen)
        info[name] = {"rows": int(len(df)), "players_using_total_row": n_total_rows,
                      "canonical_players_with_alias_rows_summed": n_multi}
    return out, info


def sumcol(rows: list, col: str) -> int:
    total = 0
    for r in rows:
        if col not in r:
            raise KeyError(f"season column missing: {col}")
        v = r[col]
        total += 0 if v is None or (isinstance(v, float) and np.isnan(v)) else int(round(float(v)))
    return total


# ---------------------------------------------------------------- zones
def collect_zone_training(bundles: dict) -> tuple[np.ndarray, np.ndarray]:
    pts, labs = [], []
    for g in sorted(bundles):
        for table in sorted(bundles[g]):
            for r in bundles[g][table]:
                if not isinstance(r, dict):
                    continue
                if r.get("location") and r.get("region"):
                    pts.append((r["location"][0], r["location"][1]))
                    labs.append(r["region"])
                if table == "passes":
                    if r.get("passerLoc") and r.get("passerRegion"):
                        pts.append((r["passerLoc"][0], r["passerLoc"][1]))
                        labs.append(r["passerRegion"])
                    if r.get("receiverLoc") and r.get("receiverRegion"):
                        pts.append((r["receiverLoc"][0], r["receiverLoc"][1]))
                        labs.append(r["receiverRegion"])
    order = sorted(range(len(pts)), key=lambda i: (pts[i][0], pts[i][1], labs[i]))
    return np.array([pts[i] for i in order], dtype=float), np.array([labs[i] for i in order])


def knn_label(points: np.ndarray, X: np.ndarray, L: np.ndarray, vocab: list, k: int = ZONE_K,
              exclude_self: bool = False) -> np.ndarray:
    """Majority label of the k nearest training points (ties -> nearest point's label); deterministic."""
    li = np.searchsorted(vocab, L)
    out = np.empty(len(points), dtype=np.int64)
    for s in range(0, len(points), 512):
        chunk = points[s:s + 512]
        d = ((chunk[:, None, :] - X[None, :, :]) ** 2).sum(axis=2)
        if exclude_self:
            d[np.arange(len(chunk)), s + np.arange(len(chunk))] = np.inf
        part = np.argpartition(d, k - 1, axis=1)[:, :k]
        order = np.argsort(np.take_along_axis(d, part, axis=1), axis=1, kind="stable")
        labs = li[np.take_along_axis(part, order, axis=1)]  # nearest first
        votes = np.stack([(labs == labs[:, [j]]).sum(axis=1) for j in range(k)], axis=1)
        out[s:s + len(chunk)] = labs[np.arange(len(chunk)), votes.argmax(axis=1)]  # first max = nearest winner
    return out


class ZoneMap:
    def __init__(self, bundles: dict):
        X, L = collect_zone_training(bundles)
        self.vocab = sorted(set(L.tolist()))
        gx = np.arange(ZONE_X[0], ZONE_X[1] + ZONE_STEP / 2, ZONE_STEP)
        gy = np.arange(ZONE_Y[0], ZONE_Y[1] + ZONE_STEP / 2, ZONE_STEP)
        cells = np.array([(x, y) for x in gx for y in gy])
        self.gx, self.gy = gx, gy
        self.grid = knn_label(cells, X, L, self.vocab).reshape(len(gx), len(gy))
        sub = np.arange(0, len(X), 10)
        # leave-one-out on a 1-in-10 subsample, the point itself masked, same k-nearest rule
        li = np.searchsorted(self.vocab, L)
        masked = np.empty(len(sub), dtype=np.int64)
        for j, i in enumerate(sub):
            d = ((X - X[i]) ** 2).sum(axis=1)
            d[i] = np.inf
            part = np.argpartition(d, ZONE_K - 1)[:ZONE_K]
            part = part[np.argsort(d[part], kind="stable")]
            labs = li[part]
            votes = [int((labs == l).sum()) for l in labs]
            masked[j] = labs[int(np.argmax(votes))]
        self.derivation = {
            "training_points": int(len(X)),
            "training_points_per_region": {k: int(v) for k, v in sorted(Counter(L.tolist()).items())},
            "grid_step": f"{ZONE_STEP} ft",
            "k": ZONE_K,
            "leave_one_out_agreement": xn((masked == li[sub]).sum(), len(sub)),
            "leave_one_out_note": "every 10th training point, its own row excluded, same k-nearest rule",
        }

    def classify(self, x: np.ndarray, y: np.ndarray) -> np.ndarray:
        ix = np.clip(np.rint((x - ZONE_X[0]) / ZONE_STEP).astype(int), 0, len(self.gx) - 1)
        iy = np.clip(np.rint((y - ZONE_Y[0]) / ZONE_STEP).astype(int), 0, len(self.gy) - 1)
        return self.grid[ix, iy]


# ---------------------------------------------------------------- tracking pass
def read_game_info(source_dir: Path, game_id: int) -> dict:
    return json.loads((source_dir / "data" / "matches" / str(game_id) / f"{game_id}_game_data.json").read_text())


def stream_wanted_frames(path: Path, wanted: set):
    """Yield (frameIdx, record) for wanted frames only, parsing JSON just for those lines."""
    last = max(wanted) if wanted else -1
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            if line.startswith('{"frameIdx": '):
                idx = int(line[13:line.index(",", 13)])
            else:
                rec = json.loads(line)
                idx = rec.get("frameIdx")
                if idx in wanted:
                    yield idx, rec
                continue
            if idx in wanted:
                yield idx, json.loads(line)
            if idx > last:
                break


def normalise(x, y, left_hoop: bool):
    return (x, y) if left_hoop else (-x, -y)


def tracking_pass(game_id: int, bundle: dict, info: dict, teams: list[int], canon: dict, tracking_dir: Path) -> dict:
    """Per (team, role): frames of every player of the team in usable non-transition chances (normalised): role "off" in
    the team's own chances, role "def" in the opponent's chances; plus the orientation check."""
    home_id, away_id = info["homeTeam"]["teamId"], info["awayTeam"]["teamId"]
    left_of = {p["id"]: bool(p["leftHoop"]) for p in bundle["possessions"]}
    frame_to: dict[int, tuple[int, int, bool]] = {}  # frame -> (offTeamId, defTeamId, leftHoop of the offence)
    collisions = 0
    for c in sorted(bundle["chances"], key=lambda c: (c["startFrame"], c["id"])):
        if (c["offTeamId"] not in teams and c["defTeamId"] not in teams) or not c["usable"] or c["transition"]:
            continue
        start = c["frontcourtFrame"] if c["frontcourtFrame"] is not None else c["startFrame"]
        for f in range(int(start), int(c["endFrame"]) + 1):
            if f in frame_to:
                collisions += 1
                continue
            frame_to[f] = (c["offTeamId"], c["defTeamId"], left_of[c["possessionId"]])
    shot_frames: dict[int, list] = defaultdict(list)
    for s in bundle["shots"]:
        if s["offTeamId"] in teams and s.get("location"):
            shot_frames[int(s["startFrame"])].append((s["shooterId"], s["location"], left_of[s["possessionId"]], s["offTeamId"]))
    wanted = set(frame_to) | set(shot_frames)
    # acc[(team, role)][pid] -> xs, ys, detected; role "off" = the team's own usable non-transition chances,
    # role "def" = the OPPONENT's usable non-transition chances (same rotation, so the defended basket is at -x)
    acc = {(t, role): defaultdict(lambda: ([], [], [])) for t in teams for role in ("off", "def")}
    orient_err: dict[int, list[float]] = {t: [] for t in teams}
    for idx, rec in stream_wanted_frames(tracking_dir / f"{game_id}_tracking_data.jsonl.gz", wanted):
        players = {}
        for side, tid in (("homePlayers", home_id), ("awayPlayers", away_id)):
            for p in rec.get(side) or []:
                if p.get("xyz"):
                    players[p["playerId"]] = (tid, float(p["xyz"][0]), float(p["xyz"][1]), int(p.get("isDetected", 0)))
        if idx in frame_to:
            off_team, def_team, left = frame_to[idx]
            for pid, (tid, x, y, det) in players.items():
                if tid == off_team and (tid, "off") in acc:
                    key = (tid, "off")
                elif tid == def_team and (tid, "def") in acc:
                    key = (tid, "def")
                else:
                    continue
                nx, ny = normalise(x, y, left)
                xs, ys, ds = acc[key][canon.get(pid, pid)]
                xs.append(nx)
                ys.append(ny)
                ds.append(det)
        for shooter, loc, left, shot_team in shot_frames.get(idx, []):
            if shooter in players:
                nx, ny = normalise(players[shooter][1], players[shooter][2], left)
                orient_err[shot_team].append(float(np.hypot(nx - loc[0], ny - loc[1])))
    return {"acc": acc, "orient_err": orient_err, "collisions": collisions, "frames": len(frame_to)}


def orientation_summary(errs: list[float], n_shots: int) -> dict:
    e = np.array(errs) if errs else np.array([np.inf])
    bad = int((e > 3.0).sum())
    return {
        "shots_with_location": int(n_shots),
        "shots_with_tracked_shooter": int(len(errs)),
        "median_error_ft": {"median": rnd(np.median(e))},
        "shots_over_3ft_off": xn(bad, len(errs)),
    }


def check_orientation(summary: dict) -> None:
    """Fails loudly when normalised tracking does not reproduce event locations."""
    n = summary["shots_over_3ft_off"]["n"]
    bad = summary["shots_over_3ft_off"]["x"]
    med = summary["median_error_ft"]["median"]
    if n == 0 or med > ORIENT_MAX_MEDIAN_ERR_FT or bad * ORIENT_MAX_BAD_FRACTION_DEN > n * ORIENT_MAX_BAD_FRACTION_NUM:
        raise SystemExit(f"orientation gate failed: {summary}")


# ---------------------------------------------------------------- most common spot
def _gauss_kernel(sigma_bins: float) -> np.ndarray:
    r = int(np.ceil(4 * sigma_bins))
    t = np.arange(-r, r + 1, dtype=float)
    k = np.exp(-0.5 * (t / sigma_bins) ** 2)
    return k / k.sum()


def _smooth(h: np.ndarray, sigma_bins: float) -> np.ndarray:
    """Separable Gaussian, zero outside the grid (same-size output)."""
    k = _gauss_kernel(sigma_bins)
    out = np.apply_along_axis(lambda v: np.convolve(v, k, mode="same"), 0, h)
    return np.apply_along_axis(lambda v: np.convolve(v, k, mode="same"), 1, out)


def peak_grid(xa: np.ndarray, ya: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Smoothed 2D density on the fixed half-court grid: (bin centres x, bin centres y, density[ix, iy])."""
    ex = np.arange(PEAK_X[0], PEAK_X[1] + PEAK_BIN / 2, PEAK_BIN)
    ey = np.arange(PEAK_Y[0], PEAK_Y[1] + PEAK_BIN / 2, PEAK_BIN)
    h, _, _ = np.histogram2d(xa, ya, bins=[ex, ey])
    return (ex[:-1] + ex[1:]) / 2, (ey[:-1] + ey[1:]) / 2, _smooth(h, PEAK_SIGMA / PEAK_BIN)


def _rdp(pts: np.ndarray, tol: float) -> np.ndarray:
    """Ramer-Douglas-Peucker on an open polyline (keeps both ends)."""
    if len(pts) < 3:
        return pts
    a, b = pts[0], pts[-1]
    ab = b - a
    L = float(np.hypot(*ab))
    rel = pts[1:-1] - a
    d = np.abs(ab[0] * rel[:, 1] - ab[1] * rel[:, 0]) / L if L > 0 else np.hypot(rel[:, 0], rel[:, 1])
    i = int(np.argmax(d))
    if d[i] <= tol:
        return np.array([a, b])
    left = _rdp(pts[:i + 2], tol)
    right = _rdp(pts[i + 1:], tol)
    return np.vstack([left[:-1], right])


def simplify_ring(ring: np.ndarray, max_points: int = CORE_MAX_POINTS) -> np.ndarray:
    """Closed ring (no repeated end point) simplified by RDP; tolerance starts at 0.1 ft and grows by half until it fits."""
    if len(ring) <= max_points:
        return ring
    far = int(np.argmax(np.hypot(*(ring - ring[0]).T)))
    tol = 0.1
    while True:
        a = _rdp(np.vstack([ring[:far + 1]]), tol)
        b = _rdp(np.vstack([ring[far:], ring[:1]]), tol)
        out = np.vstack([a[:-1], b[:-1]])
        if len(out) <= max_points:
            return out
        tol *= 1.5


def core_polygons(gx: np.ndarray, gy: np.ndarray, dens: np.ndarray, mass: float = CORE_MASS) -> list:
    """The highest-density region holding `mass` of the smoothed grid, as simplified polygons in court feet."""
    import contourpy
    flat = np.sort(dens.ravel())[::-1]
    total = flat.sum()
    if total <= 0:
        return []
    level = float(flat[int(np.searchsorted(np.cumsum(flat), mass * total))])
    # zero border so every contour closes; contourpy takes z[y, x]
    z = np.pad(dens, 1).T
    px = np.concatenate([[gx[0] - PEAK_BIN], gx, [gx[-1] + PEAK_BIN]])
    py = np.concatenate([[gy[0] - PEAK_BIN], gy, [gy[-1] + PEAK_BIN]])
    gen = contourpy.contour_generator(px, py, z, name="serial", line_type=contourpy.LineType.Separate)
    out = []
    for line in gen.lines(level):
        ring = np.asarray(line, dtype=float)
        if len(ring) > 1 and np.allclose(ring[0], ring[-1]):
            ring = ring[:-1]
        if len(ring) < 3:
            continue
        ring = simplify_ring(ring)
        out.append([[rnd(x), rnd(y)] for x, y in ring])
    out.sort(key=lambda poly: (min(p[0] for p in poly), min(p[1] for p in poly)))
    return out


def density_peak(xs, ys) -> dict:
    """Most common spot (peak of the smoothed density), the share of frames within PEAK_RADIUS of it, and the core region."""
    xa, ya = np.asarray(xs, dtype=float), np.asarray(ys, dtype=float)
    gx, gy, dens = peak_grid(xa, ya)
    ix, iy = np.unravel_index(int(np.argmax(dens)), dens.shape)   # first maximum in C order: lowest x, then lowest y
    px, py = float(gx[ix]), float(gy[iy])
    near = int((np.hypot(xa - px, ya - py) <= PEAK_RADIUS).sum())
    return {"peak_x": rnd(px), "peak_y": rnd(py), "peak_share": xn(near, len(xa)), "core_region": core_polygons(gx, gy, dens)}


# ---------------------------------------------------------------- per-team build
def spot_block(xs, ys, ds, zones) -> dict:
    """Usual spot of one player from his normalised frames: median, spread (25th/75th percentiles, covariance), zones, and
    the most common spot (density peak, share of frames near it, core region)."""
    if not len(xs):
        return {"frames": 0, "detected_frames": 0, "zones": {}}
    xa, ya = np.asarray(xs, dtype=float), np.asarray(ys, dtype=float)
    lab = zones.classify(xa, ya)
    counts = np.bincount(lab, minlength=len(zones.vocab))
    cov = np.cov(xa, ya) if len(xa) > 1 else np.zeros((2, 2))
    return {
        "frames": len(xa),
        "detected_frames": int(sum(ds)),
        "median_x": rnd(np.median(xa)),
        "median_y": rnd(np.median(ya)),
        "p25_x": rnd(np.percentile(xa, 25)),
        "p75_x": rnd(np.percentile(xa, 75)),
        "p25_y": rnd(np.percentile(ya, 25)),
        "p75_y": rnd(np.percentile(ya, 75)),
        "cov_xx": rnd(cov[0, 0]),
        "cov_xy": rnd(cov[0, 1]),
        "cov_yy": rnd(cov[1, 1]),
        "zones": {zones.vocab[i]: xn(c, len(xa)) for i, c in enumerate(counts) if c > 0},
        **density_peak(xa, ya),
    }


def dist_stats(values: list[float]) -> dict:
    v = [x for x in values if x is not None and not np.isnan(x)]
    if not v:
        return {"n": 0}
    return {"n": len(v), "mean": rnd(np.mean(v)), "median": rnd(np.median(v))}


def tracked_block(shots, drives, picks, poss_n, p):
    """Tracked T1-T6 and action counts for one canonical player; inputs already filtered to the team's offence.

    T6_direct (post hoc, TWO_GAME_RECOVERY_SCOPE.md spec-flaw note): T6 with the numerator restricted to picks with
    direct == True, the same possessions as T6; the season side is T6's (handler_total_picks matches direct picks)."""
    my_shots = [s for s in shots if s["_shooter"] == p]
    my_drives = [d for d in drives if d["_bh"] == p]
    drives_lr = [d for d in my_drives if d.get("direction") in ("left", "right")]
    my_picks = [k for k in picks if k["_bh"] == p]
    T = {
        "T1": xn(sum(1 for s in my_shots if s["three"]), len(my_shots)),
        "T2": xn(sum(1 for d in drives_lr if d["direction"] == "left"), len(drives_lr)),
        "T3": xn(sum(1 for d in my_drives if d.get("endType") == "kickout"), len(my_drives)),
        "T4": xn(sum(1 for d in my_drives if d.get("endType") == "shotNearBasket"), len(my_drives)),
        "T5": xn(sum(1 for d in my_drives if d.get("category") == "pick"), len(my_drives)),
        "T6": xn(len(my_picks), poss_n),
        "T6_direct": xn(sum(1 for k in my_picks if k.get("direct") == True), poss_n),  # noqa: E712
    }
    return T


def build_team(team_id: int, games: list[int], ctx: dict) -> dict:
    canon, alias_names = ctx["canon"], ctx["alias_names"]
    bundles, infos, tracks, matches, zones, season = (ctx[k] for k in
                                                      ("bundles", "infos", "tracks", "matches", "zones", "season"))
    C = lambda pid: canon.get(pid, pid)  # noqa: E731

    team_name, game_meta, roster, raw_ids = None, [], {}, defaultdict(set)
    off_poss = {}
    def_poss = {}
    for g in games:
        b, info, m = bundles[g], infos[g], matches[g]
        side = "homeTeam" if info["homeTeam"]["teamId"] == team_id else "awayTeam"
        opp_side = "awayTeam" if side == "homeTeam" else "homeTeam"
        team_name = info[side]["teamName"]
        for p in info[side]["players"]:
            cid = C(p["playerId"])
            roster.setdefault(cid, f"{p['firstName']} {p['lastName']}")
            raw_ids[cid].add(p["playerId"])
        pos = b["possessions"]
        mine_off = [p for p in pos if p["offTeamId"] == team_id]
        mine_def = [p for p in pos if p["defTeamId"] == team_id]
        off_poss[g], def_poss[g] = mine_off, mine_def
        chances = [c for c in b["chances"] if c["offTeamId"] == team_id]
        game_meta.append({
            "game_id": g,
            "date": info["date"],
            "home": info["homeTeam"]["teamId"] == team_id,
            "opponent_id": info[opp_side]["teamId"],
            "opponent_name": info[opp_side]["teamName"],
            "offensive_possessions": len(mine_off),
            "defensive_possessions": len(mine_def),
            "chances": len(chances),
            "usable_halfcourt_chances": sum(1 for c in chances if c["usable"] and not c["transition"]),
        })
    for g in games:
        for p in off_poss[g]:
            for pid in p["offPlayerIds"]:
                raw_ids[C(pid)].add(pid)
        for p in def_poss[g]:
            for pid in p["defPlayerIds"]:
                raw_ids[C(pid)].add(pid)
    for cid in raw_ids:
        roster.setdefault(cid, f"player {cid}")
    pids = sorted(roster)

    # possessions per player
    off_n = {p: 0 for p in pids}
    def_n = {p: 0 for p in pids}
    games_with = {p: set() for p in pids}
    for g in games:
        for poss in off_poss[g]:
            for pid in poss["offPlayerIds"]:
                off_n[C(pid)] += 1
                games_with[C(pid)].add(g)
        for poss in def_poss[g]:
            for pid in poss["defPlayerIds"]:
                def_n[C(pid)] += 1
                games_with[C(pid)].add(g)
    team_off = sum(len(off_poss[g]) for g in games)
    team_def = sum(len(def_poss[g]) for g in games)

    # events of the team's offence (canonical ids attached)
    def own(table):
        rows = []
        for g in games:
            for r in bundles[g][table]:
                if r["offTeamId"] == team_id:
                    rows.append(r)
        return rows

    shots = [dict(s, _shooter=C(s["shooterId"])) for s in own("shots")]
    drives = [dict(d, _bh=C(d["ballhandlerId"])) for d in own("drives")]
    picks = [dict(k, _bh=C(k["ballhandlerId"]), _scr=C(k["screenerId"])) for k in own("picks")]
    handoffs = [dict(h, _set=C(h["setterId"]), _rec=C(h["receiverId"])) for h in own("handoffs")]
    isos = [dict(i, _bh=C(i["ballhandlerId"])) for i in own("isolations")]
    posts = [dict(p, _bh=C(p["ballhandlerId"])) for p in own("posts")]
    obs = [dict(o, _cut=C(o["cutterId"]), _scr=C(o["screenerId"])) for o in own("off_ball_screens")]

    # frames per player and role ("off": own usable non-transition chances; "def": the opponent's)
    pools = {role: defaultdict(lambda: ([], [], [])) for role in ("off", "def")}
    for g in games:
        for role in ("off", "def"):
            for cid, (xs, ys, ds) in tracks[(g, team_id)][role].items():
                fx, fy, fd = pools[role][cid]
                fx.extend(xs)
                fy.extend(ys)
                fd.extend(ds)
    players = {}
    for p in pids:
        tracked = tracked_block(shots, drives, picks, off_n[p], p)
        spot = spot_block(*pools["off"].get(p, ([], [], [])), zones)
        my_shots = [s for s in shots if s["_shooter"] == p]
        my_drives = [d for d in drives if d["_bh"] == p]
        as_h = [k for k in picks if k["_bh"] == p]
        as_s = [k for k in picks if k["_scr"] == p]
        by_region = defaultdict(list)
        for s in my_shots:
            by_region[label(s.get("region"))].append(s)
        actions = {
            "picks_as_handler": {"n": len(as_h), "by_bhrDefType": counter_dict(label(k.get("bhrDefType")) for k in as_h)},
            "picks_as_screener": {"n": len(as_s),
                                  "by_bhrDefType": counter_dict(label(k.get("bhrDefType")) for k in as_s),
                                  "by_scrDefType": counter_dict(label(k.get("scrDefType")) for k in as_s)},
            "handoffs_as_setter": {"n": sum(1 for h in handoffs if h["_set"] == p),
                                   "by_setterDefType": counter_dict(label(h.get("setterDefType")) for h in handoffs if h["_set"] == p)},
            "handoffs_as_receiver": {"n": sum(1 for h in handoffs if h["_rec"] == p),
                                     "by_receiverDefType": counter_dict(label(h.get("receiverDefType")) for h in handoffs if h["_rec"] == p)},
            "isolations": {"n": sum(1 for i in isos if i["_bh"] == p),
                           "by_outcome": counter_dict(o for i in isos if i["_bh"] == p for o in (i.get("bhrOutcomes") or []))},
            "posts": {"n": sum(1 for q in posts if q["_bh"] == p),
                      "by_section": counter_dict(label(q.get("section")) for q in posts if q["_bh"] == p)},
            "off_ball_screens_as_cutter": {"n": sum(1 for o in obs if o["_cut"] == p),
                                           "by_cutterDefType": counter_dict(label(o.get("cutterDefType")) for o in obs if o["_cut"] == p)},
            "off_ball_screens_as_screener": {"n": sum(1 for o in obs if o["_scr"] == p),
                                             "by_screenerDefType": counter_dict(label(o.get("screenerDefType")) for o in obs if o["_scr"] == p)},
            "drives": {
                "n": len(my_drives),
                "by_category": counter_dict(label(d.get("category")) for d in my_drives),
                "by_endType": counter_dict(label(d.get("endType")) for d in my_drives),
                "by_direction": counter_dict(label(d.get("direction")) for d in my_drives),
                "blowby": xn(sum(1 for d in my_drives if d.get("blowby")), len(my_drives)),
            },
            "shots": {
                "field_goals": xn(sum(1 for s in my_shots if s["outcome"]), len(my_shots)),
                "three": xn(sum(1 for s in my_shots if s["three"] and s["outcome"]), sum(1 for s in my_shots if s["three"])),
                "catch_and_shoot": xn(sum(1 for s in my_shots if s["catchAndShoot"] and s["outcome"]),
                                      sum(1 for s in my_shots if s["catchAndShoot"])),
                "not_catch_and_shoot": xn(sum(1 for s in my_shots if not s["catchAndShoot"] and s["outcome"]),
                                          sum(1 for s in my_shots if not s["catchAndShoot"])),
                "by_region": {r: xn(sum(1 for s in v if s["outcome"]), len(v)) for r, v in sorted(by_region.items())},
            },
        }
        players[str(p)] = {
            "name": alias_names.get(p, roster[p]),
            "raw_ids": sorted(raw_ids[p]),
            "tracked_games": sorted(games_with[p]),
            "possessions": {"offense": off_n[p], "defense": def_n[p]},
            "usual_spot": spot,
            "tracked": tracked,
            "actions": actions,
            "season": season_profile(p, season),
        }

    # ---- defence
    defense = build_defense(team_id, games, ctx, pids, def_n, C, {p: spot_block(*pools["def"].get(p, ([], [], [])), zones) for p in pids})

    gates = {
        "G1": g1_pairs({k: v for k, v in players.items()}),
        "possession_sanity": {
            "offense": possession_sanity({p: off_n[p] for p in pids}, team_off),
            "defense": possession_sanity({p: def_n[p] for p in pids}, team_def),
        },
        "orientation": ctx["orientation"][team_id],
        "frame_collisions": int(sum(ctx["collisions"][(g, team_id)] for g in games)),
    }
    return {
        "meta": {
            "team_id": team_id,
            "team_name": team_name,
            "tracked_game_ids": games,
            "games": game_meta,
            "offensive_possessions": team_off,
            "defensive_possessions": team_def,
            "usable_halfcourt_chances": sum(m["usable_halfcourt_chances"] for m in game_meta),
            "players": len(pids),
            "players_with_season_row": sum(1 for p in pids if players[str(p)]["season"]["present"]),
            "season_row_selection": ctx["season_info"],
            "spot_peak": {"bin_ft": rnd(PEAK_BIN), "sigma_ft": rnd(PEAK_SIGMA), "radius_ft": rnd(PEAK_RADIUS),
                          "core_mass": xn(round(CORE_MASS * 100), 100)},
            "source": "SkillCorner open basketball data (provided set only); season: acb_*aggregates_20252026.csv",
        },
        "definitions": dict(DEFINITIONS, zone_derivation=ctx["zones"].derivation),
        "offense": {"players": players},
        "defense": defense,
        "gates": gates,
    }


def season_profile(p: int, season: dict) -> dict:
    rows = {f: season[f].get(p) for f in SEASON_FILES}
    if all(v is None for v in rows.values()):
        return {"present": False, "files_present": []}
    S, D, K = rows["shots"], rows["drives"], rows["picks"]
    prof = {"present": True, "files_present": [f for f in SEASON_FILES if rows[f]]}
    prof["games_played"] = {f: sumcol(rows[f], "games_played") for f in SEASON_FILES if rows[f]}
    prof["possessions_played"] = {f: sumcol(rows[f], "possessions_played") for f in ("drives", "picks", "shots")
                                  if rows[f] and "possessions_played" in rows[f][0]}
    metrics = {}
    if S:
        metrics["T1"] = xn(sumcol(S, "three_attempts"), sumcol(S, "attempts"))
    if D:
        left, right = sumcol(D, "direction_left_count"), sumcol(D, "direction_right_count")
        td = sumcol(D, "total_drives")
        metrics["T2"] = xn(left, left + right)
        metrics["T3"] = xn(sumcol(D, "end_type_kickout_count"), td)
        metrics["T4"] = xn(sumcol(D, "end_type_shot_near_basket_count"), td)
        metrics["T5"] = xn(sumcol(D, "category_pick_count"), td)
    if K:
        metrics["T6"] = xn(sumcol(K, "handler_total_picks"), sumcol(K, "possessions_played"))
        metrics["T6_direct"] = dict(metrics["T6"])
    prof["metrics"] = metrics
    if S:
        att = sumcol(S, "attempts")
        pairs = lambda made, att_col: xn(sumcol(S, made), sumcol(S, att_col))  # noqa: E731
        zone_cols = sorted(c[len("zone_"):-len("_attempts")] for c in S[0] if c.startswith("zone_") and c.endswith("_attempts"))
        prof["shots"] = {
            "field_goals": pairs("mades", "attempts"),
            "three": pairs("three_mades", "three_attempts"),
            "two": pairs("two_mades", "two_attempts"),
            "catch_and_shoot": pairs("cns_mades", "cns_attempts"),
            "off_dribble": pairs("od_mades", "od_attempts"),
            "catch_and_shoot_attempt_mix": xn(sumcol(S, "cns_attempts"), att),
            "off_dribble_attempt_mix": xn(sumcol(S, "od_attempts"), att),
            "cst_catch_and_shoot": pairs("cst_catch_and_shoot_mades", "cst_catch_and_shoot_attempts"),
            "cst_dribble_pull_up": pairs("cst_dribble_pull_up_mades", "cst_dribble_pull_up_attempts"),
            "contested": pairs("contested_mades", "contested_attempts"),
            "uncontested": pairs("uncontested_mades", "uncontested_attempts"),
            "by_zone": {z: pairs(f"zone_{z}_mades", f"zone_{z}_attempts") for z in zone_cols},
        }
    if D:
        td = sumcol(D, "total_drives")
        pre = lambda prefix: sorted(c[len(prefix):-len("_count")] for c in D[0]  # noqa: E731
                                    if c.startswith(prefix) and c.endswith("_count"))
        prof["drives"] = {
            "total": td,
            "direction": {"left": xn(sumcol(D, "direction_left_count"),
                                     sumcol(D, "direction_left_count") + sumcol(D, "direction_right_count")),
                          "right": xn(sumcol(D, "direction_right_count"),
                                      sumcol(D, "direction_left_count") + sumcol(D, "direction_right_count"))},
            "end_type": {e: xn(sumcol(D, f"end_type_{e}_count"), td) for e in pre("end_type_")},
            "category": {c: xn(sumcol(D, f"category_{c}_count"), td) for c in pre("category_")},
            "zone": {z: xn(sumcol(D, f"zone_{z}_count"), td) for z in pre("zone_")},
            "blowby": xn(sumcol(D, "blowby_count"), td),
            "successful": xn(sumcol(D, "successful_drives"), td),
        }
    if K:
        stats = ["score", "miss", "assist", "turnover", "foul", "block", "pass", "shot_taken",
                 "successful_pick", "unsuccessful_pick", "points"]

        def side(prefix):
            cov = sorted(c[len(f"{prefix}_picks_vs_"):] for c in K[0] if c.startswith(f"{prefix}_picks_vs_"))
            out = {"picks": sumcol(K, f"{prefix}_total_picks"),
                   "results": {s: sumcol(K, f"{prefix}_{s}") for s in stats},
                   "vs_coverage": {}}
            for cv in cov:
                d = {"n": sumcol(K, f"{prefix}_picks_vs_{cv}")}
                d.update({s: sumcol(K, f"{prefix}_{s}_vs_{cv}") for s in stats})
                out["vs_coverage"][cv] = d
            return out
        prof["picks"] = {"handler": side("handler"), "screener": side("screener")}
    return prof


def build_defense(team_id, games, ctx, pids, def_n, C, def_spots) -> dict:
    bundles = ctx["bundles"]
    picks = [k for g in games for k in bundles[g]["picks"] if k["defTeamId"] == team_id]
    cover = counter_dict(f"{label(k.get('bhrDefType'))}|{label(k.get('scrDefType'))}" for k in picks)
    by_def: dict[int, dict] = {}

    def slot(cid):
        return by_def.setdefault(cid, {"as_ball_defender": {"n": 0, "by_bhrDefType": Counter()},
                                       "as_screener_defender": {"n": 0, "by_scrDefType": Counter()}})
    pair_counter = Counter()
    for k in picks:
        b, s = C(k["ballhandlerDefId"]), C(k["screenerDefId"])
        sb = slot(b)["as_ball_defender"]
        sb["n"] += 1
        sb["by_bhrDefType"][label(k.get("bhrDefType"))] += 1
        ss = slot(s)["as_screener_defender"]
        ss["n"] += 1
        ss["by_scrDefType"][label(k.get("scrDefType"))] += 1
        pair_counter[f"{b}|{s}"] += 1
    by_defender = {}
    for cid in sorted(by_def):
        v = by_def[cid]
        by_defender[str(cid)] = {
            "as_ball_defender": {"n": v["as_ball_defender"]["n"],
                                 "by_bhrDefType": {k: int(c) for k, c in sorted(v["as_ball_defender"]["by_bhrDefType"].items())}},
            "as_screener_defender": {"n": v["as_screener_defender"]["n"],
                                     "by_scrDefType": {k: int(c) for k, c in sorted(v["as_screener_defender"]["by_scrDefType"].items())}},
        }
    picks_defended = {
        "n": len(picks),
        "by_coverage": cover,
        "by_bhrDefType": counter_dict(label(k.get("bhrDefType")) for k in picks),
        "by_scrDefType": counter_dict(label(k.get("scrDefType")) for k in picks),
        "by_defender": by_defender,
        "by_defender_pair": {k: int(v) for k, v in sorted(pair_counter.items())},
        "pick_label_switch": xn(sum(1 for k in picks if k.get("bhrDefType") == "switch"), len(picks)),
    }

    # matchups
    rows = []
    for g in games:
        poss_def = {p["id"]: p["defTeamId"] for p in bundles[g]["possessions"]}
        for m in bundles[g]["matchups"]:
            if poss_def.get(m["possessionId"]) == team_id:
                rows.append(m)
    rows.sort(key=lambda m: (m["possessionId"], m["offPlayerId"], m["startFrame"], m["defPlayerId"]))
    groups: dict[tuple, list] = defaultdict(list)
    for m in rows:
        groups[(m["possessionId"], C(m["offPlayerId"]))].append(m)
    pair_poss, pair_frames = defaultdict(set), Counter()
    switch_pairs = 0
    changes = 0
    consecutive = 0
    per_def_pairs, per_def_switch = Counter(), Counter()
    for (pos, off), ms in sorted(groups.items()):
        defs = [C(m["defPlayerId"]) for m in ms]
        distinct = sorted(set(defs))
        is_switch = len(distinct) >= 2
        switch_pairs += int(is_switch)
        for a, b in zip(defs, defs[1:]):
            consecutive += 1
            changes += int(a != b)
        for d in distinct:
            pair_poss[(d, off)].add(pos)
            per_def_pairs[d] += 1
            per_def_switch[d] += int(is_switch)
        for m in ms:
            pair_frames[(C(m["defPlayerId"]), off)] += int(m["endFrame"]) - int(m["startFrame"])
    matchups = {
        "rows": len(rows),
        "pairs": {f"{d}|{o}": {"possessions": len(v), "frames": int(pair_frames[(d, o)])}
                  for (d, o), v in sorted(pair_poss.items())},
        "switch_pairs": xn(switch_pairs, len(groups)),
        "defender_changes": xn(changes, consecutive),
        "by_defender_switch_pairs": {str(d): xn(per_def_switch[d], per_def_pairs[d]) for d in sorted(per_def_pairs)},
    }

    # closeouts
    cos = [c for g in games for c in bundles[g]["closeouts"] if c["defTeamId"] == team_id]

    def co_block(rows_):
        return {"n": len(rows_),
                "start_distance": dist_stats([c.get("startDistance") for c in rows_]),
                "touch_distance": dist_stats([c.get("touchDistance") for c in rows_]),
                "end_distance": dist_stats([c.get("endDistance") for c in rows_])}
    per = defaultdict(list)
    for c in cos:
        per[C(c["ballhandlerDefId"])].append(c)
    closeouts = {
        "grouped_by": "per defender (ballhandlerDefId exists in the closeouts table); team total alongside",
        "team": co_block(cos),
        "by_defender": {str(d): co_block(v) for d, v in sorted(per.items())},
    }

    # opponent shots allowed
    shots = [s for g in games for s in bundles[g]["shots"] if s["defTeamId"] == team_id]
    reg = defaultdict(list)
    for s in shots:
        reg[label(s.get("region"))].append(s)
    shots_allowed = {
        "all": xn(sum(1 for s in shots if s["outcome"]), len(shots)),
        "three": xn(sum(1 for s in shots if s["three"] and s["outcome"]), sum(1 for s in shots if s["three"])),
        "by_region": {r: xn(sum(1 for s in v if s["outcome"]), len(v)) for r, v in sorted(reg.items())},
    }
    return {
        "scope_note": DEFINITIONS["defense_scope"],
        "players": {str(p): {"possessions": def_n[p], "spot": def_spots[p]} for p in pids},
        "picks_defended": picks_defended,
        "matchups": matchups,
        "closeouts": closeouts,
        "opponent_shots_allowed": shots_allowed,
    }


# ---------------------------------------------------------------- driver
def build_context(team_ids: list[int], source_dir: Path = SOURCE_DIR, tracking_dir: Path = TRACKING_DIR) -> dict:
    canon, alias_names = load_aliases(source_dir)
    season, season_info = load_season(source_dir, canon)
    all_games = sorted(list_games(source_dir))
    bundles = {g: event_bundle(source_dir, g) for g in all_games}
    zones = ZoneMap(bundles)
    matches = {int(m["id"]): m for m in json.loads((source_dir / "data" / "matches.json").read_text())}
    infos = {g: read_game_info(source_dir, g) for g in all_games}
    tracks, collisions = {}, {}
    errs: dict[int, list] = defaultdict(list)
    nshots: Counter = Counter()
    for g in sorted({g for t in team_ids for g in TEAMS[t]}):
        teams_here = [t for t in team_ids if g in TEAMS[t]]
        res = tracking_pass(g, bundles[g], infos[g], teams_here, canon, tracking_dir)
        for t in teams_here:
            tracks[(g, t)] = {role: res["acc"][(t, role)] for role in ("off", "def")}
            collisions[(g, t)] = res["collisions"]
            errs[t].extend(res["orient_err"][t])
            nshots[t] += sum(1 for s in bundles[g]["shots"] if s["offTeamId"] == t and s.get("location"))
    orientation = {t: orientation_summary(errs[t], nshots[t]) for t in team_ids}
    return {"canon": canon, "alias_names": alias_names, "season": season, "season_info": season_info,
            "bundles": bundles, "zones": zones, "matches": matches, "infos": infos, "tracks": tracks,
            "orientation": orientation, "collisions": collisions}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--teams", nargs="*", type=int, default=sorted(TEAMS))
    ap.add_argument("--out-dir", type=Path, default=OUTPUTS_DIR)
    args = ap.parse_args(argv)
    ctx = build_context(args.teams)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    for t in args.teams:
        doc = build_team(t, TEAMS[t], ctx)
        check_orientation(doc["gates"]["orientation"])
        bare = find_bare_ratios(doc)
        if bare:
            raise SystemExit("G3 failed: " + "; ".join(bare[:10]))
        path = args.out_dir / f"scouting_{t}.json"
        path.write_text(render(doc), encoding="utf-8")
        m = doc["meta"]
        print(f"{t} {m['team_name']}: players {m['players']} (season rows {m['players_with_season_row']}), "
              f"off poss {m['offensive_possessions']}, def poss {m['defensive_possessions']}, "
              f"G1 inconsistent {doc['gates']['G1']['n_inconsistent']}, "
              f"sanity off gap {doc['gates']['possession_sanity']['offense']['signed_gap']} "
              f"def gap {doc['gates']['possession_sanity']['defense']['signed_gap']} -> {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
