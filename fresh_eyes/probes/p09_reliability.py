"""PROBE 09: split-half / ICC reliability of measures an entry would plausibly use. Halves = periods 1-2 vs 3-4 (OT dropped).
Spearman-Brown correction is reported next to the raw correlation. Nothing here relates any measure to an outcome."""
import numpy as np, pandas as pd, json
from pathlib import Path
NPZ = Path.home()/".cache/basketball-fresh-eyes/npz"
GAMES = ["114243","114234","114169","114099","114086","178442","179612","184439","188630","191313"]
FR = "frameIdx wallClock gameClock shotClock stopped period nHome nAway bx by bz bspeed bdet bpe".split()
PL = "frameIdx team pid x y z speed det pe jersey".split()
rows = []; team_rows = []
for g in GAMES:
    z = np.load(NPZ/f"{g}.npz"); F = dict(zip(FR, z["fr"].T)); pl = z["pl"]
    act = (F["nHome"] + F["nAway"]) > 0; per = F["period"][act]; fidx = F["frameIdx"][act]
    assert len(pl) == 10*act.sum()
    A = pl.reshape(-1, 10, pl.shape[1])           # (frames, 10, cols) home first then away
    x = A[:,:,3]; y = A[:,:,4]; sp = A[:,:,6]; det = A[:,:,7]; pid = A[:,:,2]
    dx = x[:,:,None]-x[:,None,:]; dy = y[:,:,None]-y[:,None,:]; D = np.hypot(dx, dy)
    opp = np.full((10,10), np.inf); opp[:5,5:] = 0; opp[5:,:5] = 0
    Dopp = np.where(np.isfinite(opp), D, np.inf); nn = Dopp.min(axis=2)                    # nearest opponent distance per player-frame
    detpair = (det[:,:,None]==1) & (det[:,None,:]==1)
    Dopp_det = np.where(np.isfinite(opp) & detpair, D, np.inf); nn_det = Dopp_det.min(axis=2)   # nearest opponent, both ends detected
    half = np.where(per <= 2, 1, np.where(per <= 4, 2, 0))
    for j in range(10):
        for h in (1, 2):
            m = half == h
            if m.sum() < 3000: continue
            pid_j = np.unique(pid[m][:, j]); 
            for p in pid_j:
                mm = m & (pid[:, j] == p)
                if mm.sum() < 3000: continue
                dm = mm & (det[:, j] == 1) & np.isfinite(nn_det[:, j])
                rows.append(dict(g=g, pid=int(p), half=h, n=int(mm.sum()), speed=float(sp[mm, j].mean()), speed_det=float(sp[dm, j].mean()) if dm.sum() > 500 else np.nan,
                                 nn_opp=float(nn[mm, j].mean()), nn_opp_det=float(nn_det[dm, j].mean()) if dm.sum() > 500 else np.nan, det_rate=float(det[mm, j].mean()),
                                 x_abs=float(np.abs(x[mm, j]).mean()), y_abs=float(np.abs(y[mm, j]).mean())))
    # team spacing: mean distance of each player to own-team centroid, per half (all active frames) -- n=20 team-games
    for t, sl in ((0, slice(0,5)), (1, slice(5,10))):
        cx = x[:, sl].mean(1, keepdims=True); cy = y[:, sl].mean(1, keepdims=True)
        spread = np.hypot(x[:, sl]-cx, y[:, sl]-cy).mean(1)
        for h in (1, 2):
            m = half == h; team_rows.append(dict(g=g, team=t, half=h, spread=float(spread[m].mean()), n=int(m.sum())))
R = pd.DataFrame(rows); T = pd.DataFrame(team_rows)
def sh(df, col, key=["g","pid"]):
    w = df.pivot_table(index=key, columns="half", values=col).dropna()
    r = np.corrcoef(w[1], w[2])[0,1]; return len(w), r, 2*r/(1+r)
print("PLAYER-GAME split-half (H1=periods 1-2 vs H2=3-4; each half >=3000 tracked frames = 2 min); n, raw r, Spearman-Brown full-game")
for c in ["speed", "speed_det", "nn_opp", "nn_opp_det", "det_rate", "x_abs", "y_abs"]:
    n, r, sb = sh(R, c); print(f"  {c:12s} n={n:3d} r={r:+.3f}  SB={sb:+.3f}")
print("TEAM-GAME split-half team spread (mean dist to own centroid, all active frames) n,r:", sh(T, "spread", ["g","team"])[:2])
# ICC(1) of shot-level variables by shooter and by shooter-game
S = pd.read_pickle(Path.home()/".cache/basketball-fresh-eyes/shots.pkl")
def icc1(df, col, grp):
    d = df.dropna(subset=[col]); g = d.groupby(grp)[col]; k = g.ngroup().max()+1; n_i = g.size().values; N = len(d)
    gm = g.transform("mean"); ssw = ((d[col]-gm)**2).sum(); ssb = (n_i*(g.mean().values - d[col].mean())**2).sum()
    msb = ssb/(k-1); msw = ssw/(N-k); n0 = (N - (n_i**2).sum()/N)/(k-1)
    return (msb-msw)/(msb+(n0-1)*msw), k, N
S["outcome_f"] = S.outcome.astype(float); S["cns"] = S.catchAndShoot.astype(float); S["gt"] = S.gid + "_" + S.offTeamId.astype(str)
print("ICC(1) between-shooter share of variance (shooters with >=2 shots counted), and between team-game:")
for c in ["closestDefDist", "shotQuality", "distance", "outcome_f", "cns", "releaseTime"]:
    a = icc1(S, c, "shooterId"); b = icc1(S, c, "gt"); print(f"  {c:15s} shooter ICC={a[0]:+.3f} (groups {a[1]}, shots {a[2]})   team-game ICC={b[0]:+.3f} (groups {b[1]})")
# team-game H1/H2 of mean shotQuality
S["half"] = np.where(S.period <= 2, 1, np.where(S.period <= 4, 2, 0)); T2 = S[S.half > 0]
for c in ["shotQuality", "closestDefDist", "outcome_f"]:
    w = T2.pivot_table(index=["gid","offTeamId"], columns="half", values=c, aggfunc="mean").dropna(); r = np.corrcoef(w[1], w[2])[0,1]
    print(f"TEAM-GAME offense shot-level split-half {c:15s} n={len(w)} r={r:+.3f} SB={2*r/(1+r):+.3f}   (shots per half per team-game ~{len(T2)/len(w)/2:.1f})")
