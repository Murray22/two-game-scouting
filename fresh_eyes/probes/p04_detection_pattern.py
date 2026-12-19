"""PROBE 04: who/when/where players are extrapolated (isDetected==0). Camera coverage vs behaviour."""
import numpy as np, json
from pathlib import Path
NPZ = Path.home()/".cache/basketball-fresh-eyes/npz"
GAMES = ["114243","114234","114169","114099","114086","178442","179612","184439","188630","191313"]
FR = "frameIdx wallClock gameClock shotClock stopped period nHome nAway bx by bz bspeed bdet bpe".split()
PL = "frameIdx team pid x y z speed det pe jersey".split()
dist_edges = [0, 8, 16, 24, 32, 48, 200]
ydet = {}; ddet = {}; rl_all = []; per_player = []; home_away = []; by_clock = {}
tot = dict(n=0)
agg_dist = np.zeros((len(dist_edges)-1, 3)); agg_absy = np.zeros((6, 3)); agg_absx = np.zeros((6, 3))
for g in GAMES:
    z = np.load(NPZ/f"{g}.npz"); F = dict(zip(FR, z["fr"].T)); P = dict(zip(PL, z["pl"].T))
    # frame -> ball position lookup via searchsorted
    idx = F["frameIdx"]; pos = np.searchsorted(idx, P["frameIdx"])
    bx = F["bx"][pos]; by = F["by"][pos]
    dball = np.hypot(P["x"]-bx, P["y"]-by); det = P["det"]; pe = P["pe"]
    ok = ~np.isnan(dball)
    for i in range(len(dist_edges)-1):
        m = ok & (dball >= dist_edges[i]) & (dball < dist_edges[i+1])
        agg_dist[i] += [m.sum(), det[m].sum(), pe[m].sum()]
    ay = np.abs(P["y"]); ax = np.abs(P["x"])
    for i, (lo, hi) in enumerate([(0,5),(5,10),(10,15),(15,20),(20,25),(25,99)]):
        m = (ay >= lo) & (ay < hi); agg_absy[i] += [m.sum(), det[m].sum(), pe[m].sum()]
        m = (ax >= lo*2) & (ax < hi*2 if hi < 99 else True) if False else (ax >= lo*2) & (ax < (hi*2 if hi < 99 else 999)); agg_absx[i] += [m.sum(), det[m].sum(), pe[m].sum()]
    # per team
    for t in (0, 1):
        m = P["team"] == t; home_away.append((g, t, float(det[m].mean())))
    # per player
    for pid in np.unique(P["pid"]):
        m = P["pid"] == pid; per_player.append((g, int(pid), int(m.sum()), float(det[m].mean())))
    # run lengths of consecutive undetected frames, per player (consecutive frame idx)
    order = np.lexsort((P["frameIdx"], P["pid"]))
    pid = P["pid"][order]; fi = P["frameIdx"][order]; d = det[order]
    start = np.r_[True, (pid[1:] != pid[:-1]) | (fi[1:] - fi[:-1] != 1)]
    seg = np.cumsum(start)
    # runs of d==0 within segments
    change = np.r_[True, (d[1:] != d[:-1]) | start[1:]]
    rid = np.cumsum(change); lens = np.bincount(rid)[1:]; vals = d[change]
    rl_all.append(lens[vals == 0] / 25.0)
    # by game clock bucket (period-relative elapsed seconds; regulation quarters 600s)
    gc = F["gameClock"][pos]; per = F["period"][pos]
    for q in (1, 2, 3, 4):
        for lo, hi in ((0, 200), (200, 400), (400, 601)):
            m = (per == q) & (gc >= lo) & (gc < hi)
            k = (q, lo); by_clock.setdefault(k, np.zeros(2)); by_clock[k] += [m.sum(), det[m].sum()]
rl = np.concatenate(rl_all)
print("UNDETECTED RUN LENGTHS (s): n_runs", len(rl), "p50", np.percentile(rl, 50), "p90", np.percentile(rl, 90), "p99", np.percentile(rl, 99), "max", rl.max(), "share of undetected frames in runs >2s:", float(rl[rl > 2].sum()/rl.sum()))
print("DETECTION by distance to ball (ft):")
for i in range(len(dist_edges)-1): print("  ", dist_edges[i], dist_edges[i+1], "n", int(agg_dist[i,0]), "det", round(agg_dist[i,1]/agg_dist[i,0],3), "mean predErr", round(agg_dist[i,2]/agg_dist[i,0],2))
print("DETECTION by |y| (ft from centerline; sideline at 25):")
for i, lab in enumerate(["0-5","5-10","10-15","15-20","20-25","25+"]): print("  ", lab, "n", int(agg_absy[i,0]), "det", round(agg_absy[i,1]/agg_absy[i,0],3))
print("DETECTION by |x| (ft from midcourt; baseline at 47):")
for i, lab in enumerate(["0-10","10-20","20-30","30-40","40-50","50+"]): print("  ", lab, "n", int(agg_absx[i,0]), "det", round(agg_absx[i,1]/agg_absx[i,0],3))
print("HOME vs AWAY detection:")
for g in GAMES:
    h = [v for (gg, t, v) in home_away if gg == g]; print("  ", g, [round(x,3) for x in h])
pp = np.array([(n, d) for (_, _, n, d) in per_player])
big = pp[pp[:,0] > 20000]
print("PLAYER-GAME detection rates (>=20000 tracked frames = ~13 min): n", len(big), "mean", big[:,1].mean().round(3), "sd", big[:,1].std().round(3), "min", big[:,1].min().round(3), "max", big[:,1].max().round(3))
# binomial expectation of SD if detection were iid: sqrt(p(1-p)/n) is tiny; so SD reflects real heterogeneity (or serial correlation)
print("DETECTION by clock bucket (period, gameClock lo):")
for k in sorted(by_clock): print("  ", k, round(by_clock[k][1]/by_clock[k][0],3), int(by_clock[k][0]))
json.dump(dict(per_player=per_player), open(Path.home()/".cache/basketball-fresh-eyes/p04_per_player.json", "w"))
