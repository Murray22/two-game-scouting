"""PROBE 14 (phase 2, after reading the draft): independent checks of the draft's headline numbers and of what its design cannot rule out.
Uses the draft's own `build_jumper_dataset` READ-ONLY (no outputs written to the repo; cache pickle goes to ~/.cache).
Descriptive geometry only: no make/miss or shotQuality outcome analysis."""
import sys, pickle, numpy as np, pandas as pd
from pathlib import Path
ROOT = Path.home()/"projects/analytics-cup-basketball"; CACHE = Path.home()/".cache/basketball-fresh-eyes"
sys.path.insert(0, str(ROOT/"src"))
from basketball_shot_trace.dataset import build_jumper_dataset
from basketball_shot_trace.config import SOURCE_DIR, TRACKING_DIR
pk = CACHE/"draft_jumpers.pkl"
if pk.exists(): J = pd.read_pickle(pk)
else:
    J = build_jumper_dataset(SOURCE_DIR, TRACKING_DIR); J.to_pickle(pk)
C = J[J.family == "catch-and-shoot"]; D = J[J.family == "dribble-created"]
print("n", len(J), len(C), len(D), "other", len(J)-len(C)-len(D))
for nm, g in (("C&S", C), ("dribble", D)):
    R = g.d_m05 - g.d_rel
    print(f"{nm}: median onset(0.5s) {g.d_m05.median():.2f} release {g.d_rel.median():.2f} R {R.median():.2f}  share R>=2: {(R>=2).mean():.3f}")
print("corr onset(0.5s) vs release, all:", round(J[["d_m05","d_rel"]].corr().iloc[0,1],3), "| within C&S:", round(C[["d_m05","d_rel"]].corr().iloc[0,1],3), "| within dribble:", round(D[["d_m05","d_rel"]].corr().iloc[0,1],3))
# -- (1) is "onset" before the catch? releaseTime = seconds from touch start to release
S = pd.read_pickle(CACHE/"shots.pkl")[["id","releaseTime","dribblesBefore"]].rename(columns={"id":"shotId"})
M = J.merge(S, on="shotId", how="left")
for nm in ("catch-and-shoot","dribble-created"):
    g = M[M.family == nm]; rt = g.releaseTime.dropna()
    print(f"(1) {nm}: releaseTime<0.5s (0.5 s lead precedes the touch): {(rt<0.5).mean():.3f} (n={int((rt<0.5).sum())} of {len(rt)}); <0.8s: {(rt<0.8).mean():.3f}; median releaseTime {rt.median():.2f}")
# -- (2) corr(d at lead L, d_release) over L: is 0.83 special?
print("(2) corr(d at lead L, release distance), all jumpers; L seconds:", {L: round(float(np.corrcoef(*np.array([[tr[len(tr)-1-round(L*25)], tr[-1]] for tr in J.distance_trace if tr[len(tr)-1-round(L*25)] is not None and tr[-1] is not None]).T)[0,1]),3) for L in (0.08,0.2,0.4,0.5,0.8,1.0,1.5,2.0)})
# -- (3) timing placebo: median change in distance over a 0.5 s window ending at lead L (positive = defender closing)
def prof(g):
    out = {}
    for L in (0.0, 0.25, 0.5, 1.0, 1.5):
        a = []; 
        for tr in g.distance_trace:
            i0 = len(tr)-1-round((L+0.5)*25); i1 = len(tr)-1-round(L*25)
            if i0 >= 0 and tr[i0] is not None and tr[i1] is not None: a.append(tr[i0]-tr[i1])
        out[L] = (round(float(np.median(a)),2), round(float(np.mean(np.array(a)>=2)),3))
    return out
print("(3) median closing (ft) and share>=2ft over a 0.5 s window ending L s before release; C&S:", prof(C)); print("    dribble-created:", prof(D))
# -- (4) block bootstrap over games for the headline shares
rng = np.random.default_rng(0); games = J.gameId.unique()
def stat(df):
    c = df[df.family=="catch-and-shoot"]; d = df[df.family=="dribble-created"]
    return [((c.d_m05-c.d_rel)>=2).mean(), ((d.d_m05-d.d_rel)>=2).mean(),
            c[c.d_m05>=6].contested.eq(True).mean(), d[d.d_m05>=6].contested.eq(True).mean()]
bs = np.array([stat(pd.concat([J[J.gameId==g] for g in rng.choice(games, len(games))])) for _ in range(1000)])
print("(4) game-block bootstrap 95% (10 games, 1000 resamples): C&S R>=2", np.percentile(bs[:,0],[2.5,97.5]).round(3), "| dribble R>=2", np.percentile(bs[:,1],[2.5,97.5]).round(3),
      "| C&S contested|open-onset", np.percentile(bs[:,2],[2.5,97.5]).round(3), "| dribble", np.percentile(bs[:,3],[2.5,97.5]).round(3))
# -- (5) extrapolation: rebuild detection flags for shooter and for the nearest opponent at lead 0.5 s and at release, from the tracking cache
NPZ = CACHE/"npz"; PLc = "frameIdx team pid x y z speed det pe jersey".split()
S2 = pd.read_pickle(CACHE/"shots.pkl").set_index("id")
rows = []
for g, gd in J.groupby("gameId"):
    z = np.load(NPZ/f"{g}.npz"); fr, pl = z["fr"], z["pl"]
    act = np.where((fr[:,6]+fr[:,7])>0)[0]; pos = {int(fr[i,0]): k for k, i in enumerate(act)}
    def snap(f, shooter):
        k = pos.get(int(f))
        if k is None: return None
        A = pl[10*k:10*k+10]; sh = A[A[:,2]==shooter]
        if len(sh)!=1: return None
        sh = sh[0]; opp = A[A[:,1]!=sh[1]]; d = np.hypot(opp[:,3]-sh[3], opp[:,4]-sh[4]); j = int(np.argmin(d))
        return dict(d=float(d[j]), sdet=sh[7], ddet=opp[j,7], pe=float(np.sqrt(sh[8]**2+opp[j,8]**2)))
    for s in gd.itertuples():
        f = int(S2.loc[s.shotId].startFrame); a = snap(f-12, s.shooterId); b = snap(f, s.shooterId)
        if a and b: rows.append(dict(shotId=s.shotId, family=s.family, R=a["d"]-b["d"], clean=bool(a["sdet"]==1 and a["ddet"]==1 and b["sdet"]==1 and b["ddet"]==1), pe_rss=float(np.sqrt(a["pe"]**2+b["pe"]**2))))
Q = pd.DataFrame(rows)
print("(5) own re-derivation (nearest opponent from tracking) n=", len(Q), "; all four endpoint positions detected (shooter+nearest defender at 0.5 s lead and at release):", round(Q.clean.mean(),3))
for nm in ("catch-and-shoot","dribble-created"):
    q = Q[Q.family==nm]
    print(f"    {nm}: median R all {q.R.median():.2f} | clean subset {q[q.clean].R.median():.2f} (n={int(q.clean.sum())}) | not clean {q[~q.clean].R.median():.2f} (n={int((~q.clean).sum())}); share R>=2 all {(q.R>=2).mean():.3f} clean {(q[q.clean].R>=2).mean():.3f}; median root-sum-square predError of the 4 positions {q.pe_rss.median():.2f} ft; share |R|<predError-rss {(q.R.abs()<q.pe_rss).mean():.3f}")
# -- (6) caption check: figure 1 values at the 0.5 s lead
for sid in ("shot-114099-4-126","shot-114243-2-41"):
    r = J[J.shotId==sid].iloc[0]; tr = r.distance_trace
    print("(6)", sid, "family", r.family, "d at lead 0.5 s (index 38):", round(tr[38],2), "| d at index 37/39:", round(tr[37],2), round(tr[39],2), "| release", round(tr[-1],2), "| max over window", round(max(x for x in tr if x is not None),2), "release frame", int(S2.loc[sid].startFrame))
# -- (7) result-defined label inside the draft's 'contested' flag; vendor score usage
print("(7) jumpers with contestLevel=='blocked' (counted as contested at release; result-defined, probe 13):", int((J.contestLevel=="blocked").sum()), "of", len(J), "; in 'open at onset, contested at release' cell:", int(((J.d_m05>=6)&(J.contestLevel=="blocked")).sum()))
print("    jumpers with onset/release distance missing:", int(J.d_m05.isna().sum()), int(J.d_rel.isna().sum()))
vc = J.groupby("shooterId").size().sort_values(ascending=False)
print("(8) jumpers per shooter across the 10 games: max", int(vc.max()), "; shooters with >=20:", int((vc>=20).sum()), "; >=10:", int((vc>=10).sum()), "; shooters", len(vc))
