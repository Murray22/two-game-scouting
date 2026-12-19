"""PROBE 08: (a) closestDefDist by detection status at release; (b) is contestLevel a function of distance?; (c) calibration of SkillCorner's own shotQuality field;
(d) how much of shotQuality is reproduced by a handful of public features (IN-SAMPLE, descriptive of the vendor score, NOT a prediction claim)."""
import numpy as np, pandas as pd
from pathlib import Path
S = pd.read_pickle(Path.home()/".cache/basketball-fresh-eyes/shots.pkl"); R = pd.read_pickle(Path.home()/".cache/basketball-fresh-eyes/shot_link.pkl")
M = S.merge(R[["id","sh_det","closest_det","trk_closest_dist"]], on="id", how="left")
M["any_ext"] = (M.sh_det == 0) | (M.closest_det == 0)
print("(a) closestDefDist by extrapolation at release (ft):")
print(M.dropna(subset=["sh_det"]).groupby("any_ext").closestDefDist.describe().round(2).to_string())
print("\n(b) closestDefDist by contestLevel:"); print(M.groupby("contestLevel").closestDefDist.describe().round(2).to_string())
_c = M[M.contestLevel.isin(["open","light","average","plus"])]
print("   non-blocked: Spearman(rank of contest level, -closestDefDist) =", round(float(np.corrcoef(_c.contestLevel.map({"open":0,"light":1,"average":2,"plus":3}).rank(), (-_c.closestDefDist).rank())[0,1]),3))
print("\n(c) shotQuality calibration (SkillCorner field, 0-100):")
Q = M.dropna(subset=["shotQuality"]).copy(); Q["dec"] = pd.qcut(Q.shotQuality, 10, duplicates="drop")
t = Q.groupby("dec", observed=True).agg(n=("outcome","size"), mean_sq=("shotQuality","mean"), make_rate=("outcome","mean")); t["make_rate_x100"] = t.make_rate*100; print(t.round(2).to_string())
print("   corr(shotQuality, make):", round(np.corrcoef(Q.shotQuality, Q.outcome.astype(float))[0,1],3), " | Brier of shotQuality/100 as probability:", round(((Q.shotQuality/100 - Q.outcome.astype(float))**2).mean(),4), " | Brier of constant league rate:", round(((Q.outcome.mean() - Q.outcome.astype(float))**2).mean(),4))
print("   shotQuality mean by shot-type:", Q.groupby("complexShotType").shotQuality.agg(["size","mean"]).round(1).to_dict("index"))
print("   mean make-rate x100 vs mean SQ overall:", round(Q.outcome.mean()*100,1), round(Q.shotQuality.mean(),1))
print("\n(d) reproduction of shotQuality from public columns (in-sample OLS, descriptive):")
X = pd.DataFrame({"dist": Q.distance, "dist2": Q.distance**2, "cdd": Q.closestDefDist.clip(upper=15), "three": Q.three.astype(float), "cns": Q.catchAndShoot.astype(float).fillna(0),
                  "drib": Q.dribblesBefore.fillna(0), "paint": Q.createdFromPaint.astype(float), "shotclock": Q.shotClock.fillna(Q.shotClock.mean())})
for st in ["layup","dunk","floater","hook","tip","stepback","dribblePullUp","offMove","catchAndShoot"]: X["ct_"+st] = (Q.complexShotType == st).astype(float)
X["c"] = 1.0; y = Q.shotQuality.values
b, *_ = np.linalg.lstsq(X.values, y, rcond=None); yh = X.values@b
print("   R2 of SQ on", X.shape[1]-1, "public features:", round(1-((y-yh)**2).sum()/((y-y.mean())**2).sum(),3), " n=", len(y))
dist_only = np.c_[np.ones(len(Q)), Q.distance, Q.distance**2]; b2, *_ = np.linalg.lstsq(dist_only, y, rcond=None); y2 = dist_only@b2
print("   R2 of SQ on distance + distance^2 alone:", round(1-((y-y2)**2).sum()/((y-y.mean())**2).sum(),3))
print("   (residual SD of the vendor score after those public features:", round(float(np.std(y-yh)),1), "SQ points)")
