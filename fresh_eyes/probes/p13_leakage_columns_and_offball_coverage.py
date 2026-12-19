"""PROBE 13: (a) which shot columns are defined by the result (leakage risk); (b) how many of the 10 players are detected at release (off-ball context coverage)."""
import numpy as np, pandas as pd
from pathlib import Path
NPZ = Path.home()/".cache/basketball-fresh-eyes/npz"
S = pd.read_pickle(Path.home()/".cache/basketball-fresh-eyes/shots.pkl")
print("(a) make rate by label that is partly or wholly post-release:")
print("  contestLevel=='blocked':", int((S.contestLevel == "blocked").sum()), "shots, made =", int(S[S.contestLevel == "blocked"].outcome.sum()))
print("  blocked==True:", int(S.blocked.sum()), "shots, made =", int(S[S.blocked].outcome.sum()))
print("  fouled==True:", int(S.fouled.sum()), "shots, made =", int(S[S.fouled].outcome.sum()), "(and-ones) ; make rate of fouled", round(S[S.fouled].outcome.mean(), 3), "vs not fouled", round(S[~S.fouled].outcome.mean(), 3))
print("  assisted==True make rate", round(S[S.assisted].outcome.mean(), 3), "vs not", round(S[~S.assisted].outcome.mean(), 3), "(assisted is only possible on a made shot by the box-score definition? assisted&missed count =", int((S.assisted & ~S.outcome).sum()), ")")
print("  shotType dunk/tip make rates:", S[S.complexShotType.isin(["dunk", "tip"])].groupby("complexShotType").outcome.agg(["size", "mean"]).round(3).to_dict("index"))
print("  distance max for 'heave':", S[S.shotType == "heave"].distance.max())
print("\n(b) detected players of the 10 at the release frame")
FRC = "frameIdx wallClock gameClock shotClock stopped period nHome nAway bx by bz bspeed bdet bpe".split()
tot = []
for g in sorted(S.gid.unique()):
    z = np.load(NPZ/f"{g}.npz"); fr, pl = z["fr"], z["pl"]
    idx = {int(f): i for i, f in enumerate(fr[:, 0])}
    # player rows are 10 per active frame, in frame order
    act = np.where((fr[:, 6] + fr[:, 7]) > 0)[0]; pos = {int(fr[i, 0]): k for k, i in enumerate(act)}
    for f in S[S.gid == g].startFrame:
        k = pos.get(int(f))
        if k is not None: tot.append(int(pl[10*k:10*k+10, 7].sum()))
t = np.array(tot); print("  shots", len(t), "| all 10 detected:", round((t == 10).mean(), 3), "| >=8 detected:", round((t >= 8).mean(), 3), "| median detected:", int(np.median(t)), "| >=6:", round((t >= 6).mean(), 3))
