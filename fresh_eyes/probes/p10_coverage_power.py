"""PROBE 10: (a) live-clock coverage of tracking per game; (b) per-player event counts (drives, picks, closeouts, touches); (c) power table. Power uses the Fisher-z normal approximation, alpha=.05 two-sided, power=.80."""
import json, math, numpy as np, pandas as pd
from pathlib import Path
from collections import Counter
NPZ = Path.home()/".cache/basketball-fresh-eyes/npz"; SRC = Path.home()/"projects/analytics-cup-basketball/data/raw/source/data/matches"
GAMES = ["114243","114234","114169","114099","114086","178442","179612","184439","188630","191313"]
FR = "frameIdx wallClock gameClock shotClock stopped period nHome nAway bx by bz bspeed bdet bpe".split()
print("(a) game clock covered by tracked frames (10 players present, game clock running) vs expected seconds of running clock")
for g in GAMES:
    F = dict(zip(FR, np.load(NPZ/f"{g}.npz")["fr"].T)); act = (F["nHome"] + F["nAway"]) > 0
    run = (F["stopped"] == 0)
    periods = sorted(set(F["period"].astype(int)))
    tot_run = run.sum()/25; tr = (run & act).sum()/25
    # clock seconds spanned: for each period, 600 (or 300 OT) minus last running clock value
    exp = 0
    for p in periods:
        m = (F["period"] == p) & run
        exp += (F["gameClock"][m].max() - F["gameClock"][m].min()) if m.any() else 0
    print(f"  {g} clock-running video s={tot_run:.0f}  of which with players tracked s={tr:.0f} ({tr/tot_run:.3f});  clock span in running frames {exp:.0f}s; tracked-and-running = {tr/60:.1f} min")
print("\n(b) per-player counts in the 10 games (event tables)")
cnt = {k: Counter() for k in ["drives", "picks_handler", "picks_screener", "closeouts", "touches", "passes", "free_throws"]}
for g in GAMES:
    ev = json.load(open(SRC/g/f"{g}_dynamic_events.json"))
    for d in ev["drives"]: cnt["drives"][d.get("ballhandlerId", d.get("playerId"))] += 1
    for d in ev["picks"]: cnt["picks_handler"][d.get("ballhandlerId")] += 1; cnt["picks_screener"][d.get("screenerId")] += 1
    for d in ev["closeouts"]: cnt["closeouts"][d.get("defPlayerId", d.get("ballhandlerId"))] += 1
    for d in ev["touches"]: cnt["touches"][d["playerId"]] += 1
    for d in ev["passes"]: cnt["passes"][d.get("passerId")] += 1
    for d in ev["free_throws"]: cnt["free_throws"][d.get("shooterId")] += 1
    if g == GAMES[0]:
        for k in ("drives", "picks", "closeouts", "free_throws"): print("   keys", k, sorted(ev[k][0].keys())[:60])
for k, c in cnt.items():
    v = np.array([n for pid, n in c.items() if pid is not None]); print(f"  {k:15s} players={len(v):3d} median={np.median(v):.0f} p90={np.percentile(v,90):.0f} max={v.max()}  players>=10: {(v>=10).sum()}  >=20: {(v>=20).sum()}  >=30: {(v>=30).sum()}")
print("\n(c) power (two-sided alpha .05, 80% power)")
def rmin(n): return math.tanh((1.959964 + 0.841621) / math.sqrt(n - 3))
for lab, n in [("shots with tracking-derived context (10 games)", 1433), ("player-games (>=2 min both halves)", 201), ("shooters (>=1 shot; 191, mostly 1 game)", 191), ("shooters with >=10 shots", 56), ("shooters with >=20 shots", 6),
               ("team-games (2 per game)", 20), ("teams (17)", 17), ("games (10)", 10), ("season aggregates: player-rows (all 321)", 321), ("season aggregates: >=100 attempts", 176), ("season aggregates: >=300 attempts", 16)]:
    print(f"  r_min at n={n:5d} units  {lab:50s} -> |r| >= {rmin(n):.3f}" if n > 3 else "")
# shot-level logistic: smallest standardized log-odds slope; deff for clustering by shooter (mean cluster 7.5)
p = 606/1459
for lab, n, icc in [("shot-level, ignoring clustering", 1433, 0.0), ("shot-level, shooter clusters (m=7.5) with a PRIOR ICC of 0.10 in the covariate", 1433, 0.10)]:
    deff = 1 + (7.5 - 1) * icc; ne = n / deff; b = (1.959964 + 0.841621) / math.sqrt(ne * p * (1 - p))
    print(f"  logistic slope per 1 SD of covariate, n_eff={ne:.0f}: min detectable |b|={b:.3f} (OR {math.exp(b):.2f})")
# two-proportion difference at n per arm (e.g. open vs contested FG%)
def mde_prop(n1, n2, p0=0.415): 
    return (1.959964 + 0.841621) * math.sqrt(p0 * (1 - p0) * (1 / n1 + 1 / n2))
S = pd.read_pickle(Path.home()/".cache/basketball-fresh-eyes/shots.pkl")
n_open = int((S.contestLevel == "open").sum()); n_plus = int((S.contestLevel == "plus").sum())
print(f"  FG% difference open (n={n_open}) vs plus (n={n_plus}) min detectable ~{mde_prop(n_open, n_plus)*100:.1f} pct points (before clustering)")
# per-player FG%: reliability under a PRIOR SD of true skill
for sd in (0.03, 0.05):
    for n in (7.6, 20, 118, 300):
        var_t = sd**2; rel = var_t / (var_t + 0.243 / n); print(f"  PRIOR true-FG% SD {sd:.2f}, n={n:5.1f} shots -> reliability of a player's observed FG% = {rel:.2f}")
print("  (observed within-sample shooter ICC of FG% from probe 09 is ~0, consistent with near-zero reliability at n~7)")
for n in (50, 100, 150, 300):
    print(f"  two-group continuous outcome, n={n} per group: min detectable Cohen d = {(1.959964 + 0.841621) * math.sqrt(2 / n):.2f}")
