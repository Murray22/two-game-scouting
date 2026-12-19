"""PROBE 11: can pre-release windows be built? Coverage of the 2.0 s (50 frames) before each shot's startFrame: continuity, shooter/nearest-defender detection."""
import numpy as np, pandas as pd
from pathlib import Path
NPZ = Path.home()/".cache/basketball-fresh-eyes/npz"
GAMES = ["114243","114234","114169","114099","114086","178442","179612","184439","188630","191313"]
PL = "frameIdx team pid x y z speed det pe jersey".split()
S = pd.read_pickle(Path.home()/".cache/basketball-fresh-eyes/shots.pkl")
out = []
for g in GAMES:
    z = np.load(NPZ/f"{g}.npz"); fr, pl = z["fr"], z["pl"]; fidx = fr[:, 0].astype(int)
    P = pd.DataFrame(pl, columns=PL); P["frameIdx"] = P.frameIdx.astype(int); P["pid"] = P.pid.astype(int)
    key = {(f, p): i for i, (f, p) in enumerate(zip(P.frameIdx.values, P.pid.values))}
    present = set(fidx[(fr[:, 6] + fr[:, 7]) > 0])
    for _, s in S[S.gid == g].iterrows():
        f0 = int(s.startFrame); win = range(f0 - 50, f0 + 1)
        cont = all(f in present for f in win)
        sdet = np.mean([P.det.values[key[(f, int(s.shooterId))]] for f in win if (f, int(s.shooterId)) in key]) if cont else np.nan
        cdet = np.nan
        if cont and pd.notna(s.closestDefId):
            cid = int(s.closestDefId); vals = [P.det.values[key[(f, cid)]] for f in win if (f, cid) in key]; cdet = np.mean(vals) if vals else np.nan
        out.append(dict(gid=g, jumper=s.shotType == "jumper", cont=cont, sdet=sdet, cdet=cdet))
O = pd.DataFrame(out)
print("shots", len(O), "| 2 s window fully present in tracking:", round(O.cont.mean(), 3))
for lab, d in (("all shots", O), ("jumpers (shotType=='jumper')", O[O.jumper])):
    c = d[d.cont]
    print(f"{lab}: n={len(d)}; window continuous n={len(c)}; shooter detected in 100% of the 51 frames: {(c.sdet==1).mean():.3f}; >=80%: {(c.sdet>=.8).mean():.3f}; nearest defender (at release) detected in 100%: {(c.cdet==1).mean():.3f}; >=80%: {(c.cdet>=.8).mean():.3f}; BOTH >=80% detected: {((c.sdet>=.8)&(c.cdet>=.8)).mean():.3f} -> n={int(((c.sdet>=.8)&(c.cdet>=.8)).sum())}")
