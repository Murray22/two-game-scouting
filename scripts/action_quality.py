"""ACTION_QUALITY: pre-registered run of ACTION_QUALITY_SCOPE.md (commit db797be).

Run from the repo root:  .venv/bin/python -I scripts/action_quality.py
Writes all stdout to reports/action_quality_output.txt and the two specified figures to figures/.
Reuses fresh_eyes/probes/aq_links.py at commit 6ea3f27 (imported unchanged; the blob hash is asserted below).
Reads only data/raw/source/data/matches/*/*_dynamic_events.json. No tracking, no other data.
"""
import hashlib
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "fresh_eyes/probes"))
AQ_BLOB = "8866af8d06d31df6f476f0499fa1628d415931f8"  # git blob of aq_links.py at 6ea3f27
_b = (ROOT / "fresh_eyes/probes/aq_links.py").read_bytes()
# Packaging fix: aq_links.py now takes ROOT from its own path. That one line is the only change since 6ea3f27;
# swap it back before hashing, so the check below still fails on any other edit to the label code.
_NEW_ROOT = b"ROOT = Path(__file__).resolve().parents[2]"
assert _b.count(_NEW_ROOT) == 1, "aq_links.py ROOT line not as expected"
_b = _b.replace(_NEW_ROOT, b'ROOT = Path.home() / "projects/analytics-cup-basketball"')
assert hashlib.sha1(b"blob %d\0" % len(_b) + _b).hexdigest() == AQ_BLOB, "aq_links.py differs from commit 6ea3f27"
import aq_links as A  # noqa: E402

OUT = ROOT / "reports/action_quality_output.txt"
FIG1 = ROOT / "figures/action_quality_forest.png"
FIG2 = ROOT / "figures/action_quality_through_distance.png"
SEED, NDRAW = 20261009, 2000
ACT = ["PNR", "OBS", "HAND", "DRV_KICK"]
OTHER = ["DRV_SELF", "ISO", "POST"]
FAMS = ["PNR", "OBS", "HAND", "DRV_KICK", "DRV_SELF", "ISO", "POST"]


class Tee:
    def __init__(self, path):
        self.f = open(path, "w")
        self.o = sys.stdout

    def write(self, s):
        self.f.write(s); self.o.write(s)

    def flush(self):
        self.f.flush(); self.o.flush()


sys.stdout = Tee(OUT)


def stop(msg):
    print("\nSTOP: " + msg)
    sys.stdout.flush()
    sys.exit(2)


# ------------------------------------------------------------------------------------------------ data
T = A.load_tables()
S0 = A.build_chain(T, max_hops=2)
E = A.build_events(T)
M = A.link_events(S0, E, hops=(0, 1, 2))
ch = T["chances"].set_index("id")
S = S0.set_index("id")
S["transition"] = S.chanceId.map(ch.transition).astype(bool)
S["startType"] = S.chanceId.map(ch.startType)
B = A.baseline_frame(S)
S = pd.concat([S, B.add_prefix("b_")], axis=1)
S["base_ok"] = S.shotQuality.notna() & S.b_dist.notna() & S.b_type.notna()
GAME_IDS = sorted(S.gid.unique())
S["gcode"] = S.gid.map({g: i for i, g in enumerate(GAME_IDS)})

_family_of_main = A.family_of


def family_of_r5(r):
    """R5 only: a drive on T0 is the shooter's own (DRV_SELF); a drive on any earlier touch (T-1, T-2) is a teammate's (DRV_KICK)."""
    if r["kind"] == "drive":
        return "DRV_KICK" if r["hop"] >= 1 else "DRV_SELF"
    return _family_of_main(r)


def labels(window_frames, hops=(0, 1), r5=False):
    A.family_of = family_of_r5 if r5 else _family_of_main
    try:
        lab, q = A.assign_labels(M, S0, window_frames=window_frames, hops=hops)
    finally:
        A.family_of = _family_of_main
    return lab, q


def final_sample(lab):
    d = S.copy()
    d["label"] = lab.reindex(d.index)
    steps = [("all shots", d)]
    d = d[d.touch0.notna()]; steps.append(("touchId present", d))
    d = d[d.base_ok]; steps.append(("shotQuality, location, shot type non-null", d))
    d = d[~d.transition]; steps.append(("half-court (chance.transition false)", d))
    d = d[~d.startType.isin(["FGORB", "FTORB"])]; steps.append(("not a second chance", d))
    return d, steps


def with_groups(d):
    d = d.copy()
    d["act"] = d.label.isin(ACT).astype(float)
    d["oth"] = d.label.isin(OTHER).astype(float)
    d["cell"] = d.b_type + "_" + d.b_three.map({1.0: "3", 0.0: "2"})
    return d


# ------------------------------------------------------------------------------------------------ models
def base_matrix(d, with_type=True):
    """BASE design (const, dist, dist2, ang, three, shot-type dummies, LAYUP reference). dist, dist2, ang standardised
    over the rows of d (constants fixed for every bootstrap draw)."""
    Bd = d[["b_dist", "b_dist2", "b_ang", "b_three", "b_type"]].rename(columns=lambda c: c[2:])
    X = A.design_matrix(Bd)
    for c in ["dist", "dist2", "ang"]:
        X[c] = (X[c] - X[c].mean()) / X[c].std(ddof=1)
    if not with_type:
        X = X[["const", "dist", "dist2", "ang", "three"]]
    return X


def ols_fit(X, y):
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    return beta


def logit_fit(X, y, tol=1e-10, maxit=100):
    nz = np.where(np.abs(X).sum(axis=0) > 0)[0]
    Xr = X[:, nz]
    b = np.zeros(Xr.shape[1])
    conv = False
    for it in range(1, maxit + 1):
        p = 1 / (1 + np.exp(-Xr @ b))
        w = p * (1 - p)
        H = Xr.T @ (Xr * w[:, None])
        g = Xr.T @ (y - p)
        delta = np.linalg.solve(H, g)
        b = b + delta
        if np.max(np.abs(delta)) < tol:
            conv = True
            break
    beta = np.zeros(X.shape[1]); beta[nz] = b
    return beta, conv, it


class Model:
    """One design matrix, an outcome, game codes, columns to check for emptiness, and a statistic of the coefficients."""

    def __init__(self, name, d, X, y, stat, names, group_cols, kind="ols"):
        self.name, self.kind, self.stat, self.names = name, kind, stat, names
        self.X = X.values.astype(float); self.cols = list(X.columns); self.y = np.asarray(y, float)
        self.g = d.gcode.values
        self.idx = {c: np.where(self.g == c)[0] for c in range(len(GAME_IDS))}
        self.group_idx = [self.cols.index(c) for c in group_cols]
        self.n = len(self.y)

    def point(self):
        if self.kind == "ols":
            beta = ols_fit(self.X, self.y); self.conv = (True, 0)
        else:
            beta, c, it = logit_fit(self.X, self.y); self.conv = (c, it)
        return np.atleast_1d(self.stat(beta, self.cols))

    def boot(self, draws):
        out = np.full((len(draws), len(self.names)), np.nan); fail = 0; nonconv = 0
        for k, dr in enumerate(draws):
            rows = np.concatenate([self.idx[c] for c in dr])
            X, y = self.X[rows], self.y[rows]
            try:
                if any(X[:, j].sum() == 0 for j in self.group_idx):
                    raise ValueError("empty group")
                # a draw fails if a group coefficient is not identified (a group column lies in the span of the
                # other columns). Collinearity among BASE columns alone (e.g. R3, where `three` is a function of the
                # shot-type dummies) does not affect the group coefficients under the minimum-norm solution.
                nzc = np.where(np.abs(X).sum(axis=0) > 0)[0]
                oth_c = [j for j in nzc if j not in self.group_idx]
                if np.linalg.matrix_rank(X[:, nzc]) - np.linalg.matrix_rank(X[:, oth_c]) < len(self.group_idx):
                    raise ValueError("group coefficient not identified")
                if self.kind == "ols":
                    beta = ols_fit(X, y)
                else:
                    beta, c, _ = logit_fit(X, y)
                    if not c:
                        nonconv += 1; raise ValueError("no convergence")
                s = np.atleast_1d(self.stat(beta, self.cols))
                if not np.all(np.isfinite(s)):
                    raise ValueError("non-finite")
                out[k] = s
            except (ValueError, np.linalg.LinAlgError):
                fail += 1
        self.failed, self.nonconv = fail, nonconv
        return out


def summarise(point, bs):
    """Per statistic: estimate, game-bootstrap SE (SD, ddof 1), percentile 95% CI, MDE = 2.8 x SE, two-sided bootstrap p."""
    rows = []
    for j in range(len(point)):
        b = bs[:, j]; b = b[np.isfinite(b)]
        se = b.std(ddof=1)
        lo, hi = np.percentile(b, [2.5, 97.5])
        p = 2 * min((b <= 0).mean(), (b >= 0).mean())
        p = min(1.0, max(p, 1 / NDRAW))
        rows.append(dict(est=point[j], se=se, lo=lo, hi=hi, mde=2.8 * se, p=p, nvalid=len(b)))
    return rows


def coef(name):
    return lambda beta, cols: beta[cols.index(name)]


def bh(pvals):
    m = len(pvals); order = np.argsort(pvals); adj = np.empty(m); prev = 1.0
    for rank, i in zip(range(m, 0, -1), order[::-1]):
        prev = min(prev, pvals[i] * m / rank); adj[i] = prev
    return adj


# ------------------------------------------------------------------------------------------------ main labels, sample, gates
print("ACTION_QUALITY run. Spec ACTION_QUALITY_SCOPE.md at db797be. aq_links.py blob", AQ_BLOB, "(6ea3f27).")
print(f"seed {SEED}, {NDRAW} game-clustered bootstrap draws, games (sorted): {GAME_IDS}")
lab, q = labels(200)
d_all, steps = final_sample(lab)
expected = [1459, 1378, 1358, 1159, 1060]
print("\n== SAMPLE CHAIN (expected from the spec in brackets; a difference of more than 2 is a STOP)")
for (nm, dd), e in zip(steps, expected):
    print(f"  {nm:45s} {len(dd):5d}   [{e}]")
    if abs(len(dd) - e) > 2:
        stop(f"sample step '{nm}' has {len(dd)} rows, spec expects {e}")
D = with_groups(d_all)
grp = D.label.value_counts()
print("  label counts in the final sample:", grp.to_dict())
expg = dict(PNR=370, OBS=86, DRV_KICK=61, HAND=50, NONE=181, DRV_SELF=201, ISO=56, POST=55)
for k, e in expg.items():
    if abs(grp.get(k, 0) - e) > 2:
        stop(f"group {k} has {grp.get(k, 0)} rows, spec expects {e}")
nA, nN, nO = int(D.act.sum()), int((D.label == "NONE").sum()), int(D.oth.sum())
print(f"  ACT {nA} (spec 567), NONE {nN} (spec 181), OTHER {nO} (spec 312)")
none_pg = D[D.label == "NONE"].groupby("gid").size().reindex(GAME_IDS).fillna(0).astype(int)
print("  NONE per game:", none_pg.to_dict())
print("  per game, all labels:\n" + pd.crosstab(D.label, D.gid).to_string())
print("  by two/three:\n" + pd.crosstab(D.label, D.b_three.map({1.0: "three", 0.0: "two"})).to_string())
print("\n== GATES")
g1 = nA >= 300 and nN >= 100 and int((none_pg >= 5).sum()) >= 8
print(f"  primary needs ACT >= 300 ({nA}), NONE >= 100 ({nN}), NONE >= 5 in at least 8 games ({int((none_pg >= 5).sum())} of 10): {'PASS' if g1 else 'FAIL'}")
if not g1:
    stop("primary size thresholds not met")
nonecell = D[D.label == "NONE"].cell.value_counts()
pos = (D[D.act == 1].cell.map(nonecell).fillna(0) >= 10).mean()
print(f"  positivity: share of ACT shots whose cell holds >= 10 NONE shots = {pos:.3f} (gate >= 0.70, spec expects 0.764): {'PASS' if pos >= 0.70 else 'FAIL'}")
if pos < 0.70:
    stop("positivity gate below 0.70")
fam_n = {f: int((D.label == f).sum()) for f in FAMS}
print("  family sizes (each needs >= 50 for its own test):", fam_n)
print("\n== DESCRIPTIVE ONLY (unadjusted; no test): n and mean shotQuality by label in the final sample")
print(D.groupby("label").shotQuality.agg(n="size", mean_shotQuality="mean").round(2).to_string())

# bootstrap draws: resample the 10 games with replacement, same draws for every model
rng = np.random.default_rng(SEED)
DRAWS = [rng.integers(0, len(GAME_IDS), len(GAME_IDS)) for _ in range(NDRAW)]

# ------------------------------------------------------------------------------------------------ models
Xb = base_matrix(D)
Xp = pd.concat([Xb, D[["act", "oth"]]], axis=1)
results = {}


def run(model, label=None):
    pt = model.point(); bs = model.boot(DRAWS)
    fr = model.failed / NDRAW
    print(f"  [{model.name}] n={model.n}, draws failed {model.failed} of {NDRAW} ({100*fr:.2f}%)" + (f", non-converged {model.nonconv}" if model.kind == "logit" else "") + (f"; full-sample logit converged={model.conv[0]} in {model.conv[1]} iterations" if model.kind == "logit" else ""))
    if fr > 0.01:
        stop(f"{model.name}: more than 1% of bootstrap draws failed")
    results[model.name] = (pt, bs, summarise(pt, bs))
    return pt, bs, results[model.name][2]


def show(rows, names, unit="points"):
    for nm, r in zip(names, rows):
        print(f"    {nm:22s} est {r['est']:+8.3f}  95% CI [{r['lo']:+8.3f}, {r['hi']:+8.3f}]  SE {r['se']:.3f}  MDE {r['mde']:.3f}  p {r['p']:.4f}")


print("\n== PRIMARY: OLS shotQuality ~ BASE + ACT + OTHER; gamma_ACT (points)")
mP = Model("P", D, Xp, D.shotQuality, coef("act"), ["gamma_ACT"], ["act", "oth"])
ptP, bsP, rP = run(mP)
show(rP, ["gamma_ACT"])
r = rP[0]
detected = (r["lo"] > 0) or (r["hi"] < 0)
print(f"    BASE coefficients (standardised numerics): " + ", ".join(f"{c} {b:+.2f}" for c, b in zip(mP.cols, ols_fit(mP.X, mP.y))))
print(f"    DETECTED (95% CI excludes 0): {detected}.  Planning MDE in the spec was 3.79 points; realised MDE {r['mde']:.2f} points.")

print("\n== S1: per family vs NONE (OLS, one dummy per family)")
Xs1 = pd.concat([Xb] + [(D.label == f).astype(float).rename(f) for f in FAMS], axis=1)
mS1 = Model("S1", D, Xs1, D.shotQuality, lambda b, c: np.array([b[c.index(f)] for f in FAMS]), FAMS, FAMS)
_, _, rS1 = run(mS1)
show(rS1, FAMS)
print("    planning MDEs in the spec: PNR 4.03, DRV_SELF 4.55, OBS 5.81, DRV_KICK 6.57, ISO 6.79, POST 6.83, HAND 7.09")

print("\n== S3: through defender distance. Add closestDefDist (ft) to BASE.")
Dc = D.copy()
Xpc = pd.concat([Xp, Dc[["closestDefDist"]].astype(float)], axis=1)
mPc = Model("P+cdd", D, Xpc, D.shotQuality, coef("act"), ["gamma_ACT_with_cdd"], ["act", "oth"])
ptPc, bsPc, rPc = run(mPc)
show(rPc, ["gamma_ACT_with_cdd"])
ptD = np.array([ptP[0] - ptPc[0]]); bsD = (bsP[:, 0] - bsPc[:, 0])[:, None]
rD = summarise(ptD, bsD)
print("  S3 estimand D = gamma_ACT(BASE) - gamma_ACT(BASE + closestDefDist), points:")
show(rD, ["D"])
if detected:
    print(f"    primary detected, so share D / gamma_ACT = {ptD[0] / ptP[0]:.3f}")
else:
    print("    primary not detected, so the share D / gamma_ACT is not reported (spec).")
Xs1c = pd.concat([Xs1, D[["closestDefDist"]].astype(float)], axis=1)
mS1c = Model("S1+cdd", D, Xs1c, D.shotQuality, lambda b, c: np.array([b[c.index(f)] for f in FAMS]), FAMS, FAMS)
_, _, rS1c = run(mS1c)
print("  per family with defender distance (for Figure 2):")
show(rS1c, FAMS)

print("\n== S4: make/miss. Logistic made ~ BASE + ACT + OTHER; log-odds for ACT")
mS4 = Model("S4", D, Xp, D.outcome.astype(float), coef("act"), ["logOR_ACT"], ["act", "oth"], kind="logit")
ptS4, bsS4, rS4 = run(mS4)
show(rS4, ["logOR_ACT"], "log-odds")
r4 = rS4[0]
print(f"    OR {np.exp(r4['est']):.3f}  95% CI [{np.exp(r4['lo']):.3f}, {np.exp(r4['hi']):.3f}]; MDE OR outside [{np.exp(-r4['mde']):.3f}, {np.exp(r4['mde']):.3f}] (planning approximation in the spec: OR 1.75)")

print("\n== S5: pick-and-roll coverage (bhrDefType of the labelled pick): over vs all others, inside the full family model")
top = q.groupby("id").head(1).set_index("id")
cov = top.bhrDefType.reindex(D.index)
isp = D.label == "PNR"
print("    labelled-pick bhrDefType among PNR-labelled shots in the sample:", cov[isp].fillna("missing").value_counts().to_dict())
over = (isp & (cov == "over")).astype(float).rename("PNR_over"); oth_p = (isp & (cov != "over")).astype(float).rename("PNR_other")
print(f"    PNR_over {int(over.sum())}, PNR_other {int(oth_p.sum())} (both sides need >= 50)")
fam5 = ["PNR_over", "PNR_other", "OBS", "HAND", "DRV_KICK", "DRV_SELF", "ISO", "POST"]
Xs5 = pd.concat([Xb, over, oth_p] + [(D.label == f).astype(float).rename(f) for f in fam5[2:]], axis=1)
run_s5 = over.sum() >= 50 and oth_p.sum() >= 50
if run_s5:
    mS5 = Model("S5", D, Xs5, D.shotQuality, lambda b, c: b[c.index("PNR_over")] - b[c.index("PNR_other")], ["over_minus_other"], fam5)
    _, _, rS5 = run(mS5)
    show(rS5, ["over - other (PNR)"])
else:
    rS5 = None
    print("    S5 not run: a side has fewer than 50 shots")

print("\n== S6: closeout overlay (closeout on the shooter's own touch T0, same chance, 0 < release - closeout start <= 200 frames)")
co = M[(M.kind == "closeout") & (M.hop == 0) & M.same_chance & (M.lag > 0) & (M.lag <= 200)]
cl = D.index.isin(co.id).astype(float)
print(f"    closeout-overlay shots in the sample: {int(cl.sum())} (spec: 332 by the p19 count); without {len(cl) - int(cl.sum())}")
Xs6 = pd.concat([Xp, pd.Series(cl, index=D.index, name="closeout")], axis=1)
if cl.sum() >= 50 and (len(cl) - cl.sum()) >= 50:
    mS6 = Model("S6", D, Xs6, D.shotQuality, coef("closeout"), ["closeout"], ["act", "oth", "closeout"])
    _, _, rS6 = run(mS6)
    show(rS6, ["closeout overlay"])
    print("    (model also contains ACT and OTHER; gamma_ACT in this model: %+.3f)" % ols_fit(mS6.X, mS6.y)[mS6.cols.index("act")])
else:
    rS6 = None; print("    S6 not run: a side has fewer than 50 shots")

print("\n== S2: transition. Transition-chance shots (any label, not second-chance) vs half-court NONE, BASE")
d2 = S.copy(); d2["label"] = lab.reindex(d2.index)
d2 = d2[d2.touch0.notna() & d2.base_ok & ~d2.startType.isin(["FGORB", "FTORB"])]
d2 = d2[d2.transition | (d2.label == "NONE")]
d2 = d2.assign(tr=d2.transition.astype(float))
n_tr = int(d2.tr.sum()); n_none2 = int((1 - d2.tr).sum())
print(f"    transition shots {n_tr} (spec: 199 before the second-chance exclusion), half-court NONE {n_none2}")
rS2 = None
if n_tr >= 50:
    X2 = pd.concat([base_matrix(d2), d2[["tr"]]], axis=1)
    mS2 = Model("S2", d2, X2, d2.shotQuality, coef("tr"), ["transition"], ["tr"])
    _, _, rS2 = run(mS2)
    show(rS2, ["transition vs NONE"])
else:
    print("    S2 not run: fewer than 50 transition shots")

# ------------------------------------------------------------------------------------------------ BH
print("\n== BENJAMINI-HOCHBERG at q = 0.05 across the secondary tests (primary excluded)")
tests = [(f"S1 {f}", rS1[i]["p"], rS1[i]["est"]) for i, f in enumerate(FAMS)]
if rS2: tests.append(("S2 transition vs NONE", rS2[0]["p"], rS2[0]["est"]))
tests.append(("S3 D (through defender distance)", rD[0]["p"], rD[0]["est"]))
tests.append(("S4 make/miss logOR ACT", rS4[0]["p"], rS4[0]["est"]))
if rS5: tests.append(("S5 PNR over vs other", rS5[0]["p"], rS5[0]["est"]))
if rS6: tests.append(("S6 closeout overlay", rS6[0]["p"], rS6[0]["est"]))
pv = np.array([t[1] for t in tests]); adj = bh(pv)
print(f"    {len(tests)} tests")
for (nm, p, e), a in zip(tests, adj):
    print(f"    {nm:36s} est {e:+8.3f}  p {p:.4f}  BH-adjusted p {a:.4f}  {'REJECT' if a <= 0.05 else 'not rejected'}")

# ------------------------------------------------------------------------------------------------ robustness
print("\n== ROBUSTNESS (reported with CI, outside the BH family). Each refits the primary model on its own sample/standardisation.")


def robust(name, d, with_type=True):
    d = with_groups(d)
    X = pd.concat([base_matrix(d, with_type), d[["act", "oth"]]], axis=1)
    m = Model(name, d, X, d.shotQuality, coef("act"), ["gamma_ACT"], ["act", "oth"])
    _, _, rr = run(m)
    print(f"    {name}: ACT {int(d.act.sum())}, NONE {int((d.label == 'NONE').sum())}, OTHER {int(d.oth.sum())}")
    show(rr, ["gamma_ACT"])
    return rr[0]


rob = {}
rob["R1"] = robust("R1 BASE without shot type", D, with_type=False)
nf = q.groupby("id").fam.nunique()
d_r2 = d_all[(d_all.label == "NONE") | (nf.reindex(d_all.index) == 1)]
rob["R2"] = robust("R2 exactly one qualifying family", d_r2)
cells_ok = [c for c in D.cell.unique() if ((D.cell == c) & (D.act == 1)).sum() >= 10 and ((D.cell == c) & (D.label == "NONE")).sum() >= 10]
print("    R3 cells with >= 10 ACT and >= 10 NONE:", sorted(cells_ok))
rob["R3"] = robust("R3 common support", D[D.cell.isin(cells_ok)].drop(columns=["act", "oth", "cell"]))
for W in (150, 250):
    l4, _ = labels(W)
    d4, st4 = final_sample(l4)
    print(f"    R4 window {W // 25} s: sample chain {[len(x) for _, x in st4]}")
    rob[f"R4_{W // 25}s"] = robust(f"R4 window {W // 25} s", d4)
l5, _ = labels(200, hops=(0, 1, 2), r5=True)
d5, st5 = final_sample(l5)
print(f"    R5 T-2 included: sample chain {[len(x) for _, x in st5]}; label counts {d5.label.value_counts().to_dict()}")
rob["R5"] = robust("R5 T-2 included", d5)

# ------------------------------------------------------------------------------------------------ figures
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BLUE, ORANGE, INK, MUTE = "#2B6CB0", "#C05621", "#1A202C", "#718096"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": MUTE, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK})
labels_y = ["Primary: ACT (PNR, OBS, HAND, DRV_KICK)"] + FAMS
ests = [rP[0]] + rS1
fig, ax = plt.subplots(figsize=(8.2, 5.0))
mde = rP[0]["mde"]
ax.axvspan(-mde, mde, color="#E2E8F0", zorder=0, label=f"Primary MDE (+/-{mde:.1f} points)")
ax.axvline(0, color=MUTE, lw=1)
for i, (nm, e) in enumerate(zip(labels_y, ests)):
    y = len(labels_y) - 1 - i
    c = INK if i == 0 else BLUE
    ax.plot([e["lo"], e["hi"]], [y, y], color=c, lw=2, solid_capstyle="round")
    ax.plot(e["est"], y, "o", color=c, ms=7, mec="white", mew=1.5)
ns = [nA] + [fam_n[f] for f in FAMS]
ax.set_yticks(range(len(labels_y))); ax.set_yticklabels([f"{n}  (n={k})" for n, k in zip(labels_y, ns)][::-1])
ax.set_xlabel("shotQuality difference vs no-action shots (points, 95% CI)")
fig.suptitle("Vendor shot quality after each marked action (location and shot type held fixed)", fontsize=10, x=0.01, ha="left")
ax.grid(axis="x", color="#E2E8F0", lw=0.8); ax.set_axisbelow(True)
for s in ["top", "right"]: ax.spines[s].set_visible(False)
ax.legend(loc="upper center", bbox_to_anchor=(0.4, -0.2), ncol=2, frameon=False, fontsize=9)
fig.tight_layout(); fig.savefig(FIG1, dpi=160); plt.close(fig)

fig, ax = plt.subplots(figsize=(8.2, 5.0))
ax.axvline(0, color=MUTE, lw=1)
for i, f in enumerate(FAMS):
    y = len(FAMS) - 1 - i
    for off, rr, col, lab_ in [(0.14, rS1[i], BLUE, "BASE (location + shot type)"), (-0.14, rS1c[i], ORANGE, "BASE + defender distance at release")]:
        ax.plot([rr["lo"], rr["hi"]], [y + off] * 2, color=col, lw=2, solid_capstyle="round")
        ax.plot(rr["est"], y + off, "o", color=col, ms=7, mec="white", mew=1.5, label=lab_ if i == 0 else None)
ax.set_yticks(range(len(FAMS))); ax.set_yticklabels(FAMS[::-1])
ax.set_xlabel("shotQuality difference vs no-action shots (points, 95% CI)")
fig.suptitle("How much of each difference runs through how open the shooter is", fontsize=10, x=0.01, ha="left")
ax.grid(axis="x", color="#E2E8F0", lw=0.8); ax.set_axisbelow(True)
for s in ["top", "right"]: ax.spines[s].set_visible(False)
ax.legend(loc="upper center", bbox_to_anchor=(0.4, -0.2), ncol=2, frameon=False, fontsize=9)
fig.tight_layout(); fig.savefig(FIG2, dpi=160); plt.close(fig)
print("\nfigures written:", FIG1.name, FIG2.name)
print("DONE")
