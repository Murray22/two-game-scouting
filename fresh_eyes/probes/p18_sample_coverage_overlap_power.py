"""PROBE 18 (action quality, feasibility): coverage of shotQuality / location / shot type, the sample chain, the overlap
(positivity) of action groups across shot-type cells, the residual spread of shotQuality given the proposed
location-and-shot-type baseline (no action variable involved), and the minimum detectable differences those imply.
DESCRIPTIVE ONLY: shotQuality is summarised ONLY marginally (overall, or its residual from a baseline that contains no action
information). It is NOT summarised by action group, and no outcome model contains an action variable.
Make rate used for the make/miss MDE is the overall 606 of 1,459 (probe 05), nothing by group."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
import aq_links as A

T = A.load_tables(); S = A.build_chain(T); E = A.build_events(T)
M = A.link_events(S, E, hops=(0, 1))
lab, _ = A.assign_labels(M, S, window_frames=200, hops=(0, 1))
S = S.set_index("id"); S["label"] = lab
ch = T["chances"].set_index("id")
S["transition"] = S.chanceId.map(ch.transition).astype(bool); S["startType"] = S.chanceId.map(ch.startType)
B = A.baseline_frame(S)
S = pd.concat([S, B.add_prefix("b_")], axis=1)

print("(1) coverage of the outcome and baseline columns (1,459 shots)")
for c in ["shotQuality", "location", "region", "distance", "complexShotType", "shotType", "three", "closestDefDist", "catchAndShoot"]:
    print(f"  {c:16s} non-null {int(S[c].notna().sum()):5d}  ({S[c].notna().mean():.3f})")
miss = S[S.shotQuality.isna()]
print("  shotQuality null:", len(miss), "| of those also missing location:", int(miss.location.isna().sum()), "| missing complexShotType:", int(miss.complexShotType.isna().sum()))
print("  location null but shotQuality present:", int((S.location.isna() & S.shotQuality.notna()).sum()))
print("  distance == sqrt((x+40.75)^2+y^2): max abs diff", float((np.sqrt((S.location.dropna().map(lambda l: l[0]) - A.HOOP_X) ** 2 + S.location.dropna().map(lambda l: l[1]) ** 2) - S.loc[S.location.notna(), "distance"]).abs().max()))
print("  collapsed shot-type levels (all shots):", S.b_type.value_counts(dropna=False).to_dict())

print("\n(2) sample chain for the proposed primary (counts only)")
n0 = len(S); s1 = S[S.touch0.notna()]; s2 = s1[s1.shotQuality.notna() & s1.b_dist.notna() & s1.b_type.notna()]
s3 = s2[~s2.transition]; s4 = s3[~s3.startType.isin(["FGORB", "FTORB"])]
print(f"  all shots {n0} | with a shot touch {len(s1)} | with shotQuality, location and shot type {len(s2)} | half-court (chance.transition false) {len(s3)} | not a second chance (startType not FGORB/FTORB) {len(s4)}")
print("  transition shots in s2:", int(s2.transition.sum()), "| second-chance among half-court:", int(s3.startType.isin(['FGORB', 'FTORB']).sum()))
print("  label counts in the final sample:", s4.label.value_counts().to_dict())
ACT = ["PNR", "OBS", "HAND", "DRV_KICK"]
s4 = s4.assign(grp=np.where(s4.label.isin(ACT), "ACT", np.where(s4.label == "NONE", "NONE", "OTHER")))
print("  groups:", s4.grp.value_counts().to_dict())
print("  per game ACT / NONE / OTHER:", pd.crosstab(s4.gid, s4.grp).to_dict("index"))

print("\n(3) overlap: cells = collapsed shot type x two/three. Share of each group's shots whose cell holds >= 10 NONE shots")
cell = s4.b_type + "_" + s4.three.map({True: "3", False: "2"})
s4 = s4.assign(cell=cell)
nn = s4[s4.label == "NONE"].cell.value_counts()
for g in ["ACT"] + ACT + ["ISO", "POST", "DRV_SELF"]:
    d = s4[(s4.grp == "ACT") if g == "ACT" else (s4.label == g)]
    ok = d.cell.map(nn).fillna(0) >= 10
    print(f"  {g:9s} n {len(d):4d} | share in cells with >=10 NONE shots {ok.mean():.3f} | shots in cells with zero NONE {int((d.cell.map(nn).fillna(0)==0).sum())}")
a = s4[s4.label.isin(["OBS", "DRV_KICK"])]; b = s4[s4.label.isin(["ISO", "POST", "DRV_SELF"])]
nb = b.cell.value_counts()
print(f"  (the first idea, A = OBS+DRV_KICK vs B = ISO+POST+DRV_SELF): n_A {len(a)}, n_B {len(b)}; share of A in cells with >=10 B shots {(a.cell.map(nb).fillna(0) >= 10).mean():.3f}; share of B in cells with >=10 A shots {(b.cell.map(a.cell.value_counts()).fillna(0) >= 10).mean():.3f}")
print("  cell table (label groups x cell), counts:")
print(pd.crosstab(s4.cell, s4.grp).to_string())

print("\n(4) residual spread of shotQuality given the baseline (NO action variable in the model)")
def ols_resid(df, X):
    y = df.shotQuality.values.astype(float); Xm = X.loc[df.index].values.astype(float)
    beta, *_ = np.linalg.lstsq(Xm, y, rcond=None); r = y - Xm @ beta
    return r, 1 - r.var() / y.var()
Xfull = A.design_matrix(s2[["b_dist", "b_dist2", "b_ang", "b_three", "b_type"]].rename(columns=lambda c: c[2:]))
y_sd = s2.shotQuality.std()
r, r2 = ols_resid(s2, Xfull)
print(f"  sample s2 (n={len(s2)}): SD of shotQuality {y_sd:.2f} | baseline (distance, distance^2, angle, three, shot type) R^2 {r2:.3f}, residual SD {r.std(ddof=Xfull.shape[1]):.2f}")
r_, r2_ = ols_resid(s2, Xfull.loc[:, ["const", "dist", "dist2"]])
print(f"  distance only (+square): R^2 {r2_:.3f}, residual SD {r_.std(ddof=3):.2f}")
r_, r2_ = ols_resid(s2, A.design_matrix(s2[["b_dist", "b_dist2", "b_ang", "b_three", "b_type"]].rename(columns=lambda c: c[2:]).assign(type="LAYUP")))
print(f"  location only (shot type set constant): R^2 {r2_:.3f}")
Xd = pd.concat([Xfull, s2[["closestDefDist"]].astype(float)], axis=1)
r_, r2_ = ols_resid(s2, Xd)
print(f"  baseline + closestDefDist (the secondary's covariate): R^2 {r2_:.3f}, residual SD {r_.std(ddof=Xd.shape[1]):.2f}")
sd_res_s2 = r.std(ddof=Xfull.shape[1])
r4, r24 = ols_resid(s4, A.design_matrix(s4[["b_dist", "b_dist2", "b_ang", "b_three", "b_type"]].rename(columns=lambda c: c[2:])))
print(f"  final sample (n={len(s4)}: half-court, not second-chance, touch present): baseline R^2 {r24:.3f}, residual SD {r4.std(ddof=Xfull.shape[1]):.2f}")
sd_res = r4.std(ddof=Xfull.shape[1])

print("\n(5) game-level clustering of the baseline residual (one-way ANOVA ICC, 10 games)")
g = pd.Series(r, index=s2.index).groupby(s2.gid)
msb = g.mean().sub(r.mean()).pow(2).mul(g.size()).sum() / (g.ngroups - 1)
msw = (pd.Series(r, index=s2.index) - g.transform("mean")).pow(2).sum() / (len(r) - g.ngroups)
k0 = (len(r) - (g.size() ** 2).sum() / len(r)) / (g.ngroups - 1)
icc = (msb - msw) / (msb + (k0 - 1) * msw)
print(f"  ICC(1) of residual shotQuality by game: {icc:.4f} (mean cluster size {len(r)/g.ngroups:.0f}); design effect for within-game-balanced contrasts is smaller than 1 + (m-1) ICC = {1+(len(r)/g.ngroups-1)*max(icc,0):.2f}; planning uses it as an upper bound")

print("\n(6) minimum detectable differences implied by group sizes (planning approximations: MDE = 2.8 x SE; SE = residual SD x sqrt(1/nA + 1/nB) x sqrt(design effect))")
deff = 1 + (len(r) / g.ngroups - 1) * max(icc, 0)
nN = int((s4.label == "NONE").sum()); nA_ = int((s4.grp == "ACT").sum())
def mde_q(na, nb): return 2.8 * sd_res * np.sqrt(1 / na + 1 / nb) * np.sqrt(deff)
print(f"  residual SD used {sd_res:.2f} (final sample; the wider 1,358-shot sample gives {sd_res_s2:.2f}), design effect used {deff:.2f}")
print(f"  primary ACT ({nA_}) vs NONE ({nN}): MDE {mde_q(nA_, nN):.2f} shotQuality points (d = {mde_q(nA_, nN)/sd_res:.2f})")
for f in ACT + ["ISO", "POST", "DRV_SELF"]:
    n = int((s4.label == f).sum()); print(f"  {f:9s} ({n:3d}) vs NONE ({nN}): MDE {mde_q(n, nN):.2f} points")
p = 606 / 1459; pq = p * (1 - p)
def mde_make(na, nb): return 2.8 * np.sqrt((1 / na + 1 / nb) / pq) * np.sqrt(deff)
print(f"  make/miss, ACT vs NONE (log-odds scale, unadjusted approximation at overall make rate {p:.3f}): SE-based MDE {mde_make(nA_, nN):.3f} = OR {np.exp(mde_make(nA_, nN)):.2f}; in percentage points about {100*2.8*np.sqrt(pq*(1/nA_+1/nN))*np.sqrt(deff):.1f}")
print("  (review 2.4: shotQuality is close to a calibrated make probability, mean 43.2 vs FG 41.7; if so a difference of a few shotQuality points is a few points of make rate, far below the make/miss MDE above)")

print("\n(7) family sizes in the final sample: per game, and by two/three")
print(pd.crosstab(s4.label, s4.gid).assign(total=lambda d: d.sum(axis=1)).to_string())
print(pd.crosstab(s4.label, s4.three.map({True: "three", False: "two"})).to_string())
print("  games with at least 5 NONE shots:", int((pd.crosstab(s4.label, s4.gid).loc['NONE'] >= 5).sum()), "of 10; smallest NONE per game:", int(pd.crosstab(s4.label, s4.gid).loc['NONE'].min()))
