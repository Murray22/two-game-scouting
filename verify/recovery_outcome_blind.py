"""Blind rebuild of RECOVERY_OUTCOME_SCOPE.md (commit 0696544) from the written spec only.

Run:  TMPDIR=~/.cache/basketball-recovery_outcome-blind/tmp \
      .venv/bin/python -I verify/recovery_outcome_blind.py > verify/recovery_outcome_blind_raw.txt
Helpers here are imported by verify/recovery_outcome_skeptic.py.
"""
from __future__ import annotations

import math
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from basketball_shot_trace.dataset import (  # noqa: E402
    build_jumper_dataset, event_bundle, frames_for_game, list_games,
)
from basketball_shot_trace.shot_trace import nearest_defender_distance, player_positions  # noqa: E402

SOURCE = ROOT / "data" / "raw" / "source"
TRACKING = ROOT / "data" / "raw" / "tracking"
CACHE = Path.home() / ".cache" / "basketball-recovery_outcome-blind"
SEED = 20261009
NB = 2000
EPS = 1e-15
FAMS = ["catch-and-shoot", "dribble-created"]


# ---------------------------------------------------------------- data
def load_shots_table() -> pd.DataFrame:
    parts = []
    for g in list_games(SOURCE):
        b = event_bundle(SOURCE, g)
        s = pd.DataFrame(b["shots"])
        ch = pd.DataFrame(b["chances"]).set_index("id")
        s["defIds"] = [list(ch.loc[c, "defPlayerIds"]) if c in ch.index else [] for c in s.chanceId]
        parts.append(s)
    return pd.concat(parts, ignore_index=True)


def detection_flags(sample: pd.DataFrame, shots: pd.DataFrame) -> pd.DataFrame:
    """S4 inputs: for each sample shot, shooter/nearest-defender isDetected at release-12 and release."""
    rec = {}
    sh = shots.set_index("id")
    for g, grp in sample.groupby("gameId"):
        wanted = set()
        for sid in grp.shotId:
            r = int(sh.loc[sid, "startFrame"])
            wanted.update([r - 12, r])
        frames = frames_for_game(TRACKING / f"{g}_tracking_data.jsonl.gz", wanted)
        for sid in grp.shotId:
            row = sh.loc[sid]
            r = int(row.startFrame)
            shooter = int(row.shooterId)
            defs = set(row.defIds)
            ok = True
            dists = {}
            for tag, fr in (("m12", r - 12), ("rel", r)):
                f = frames.get(fr)
                if f is None:
                    ok = False
                    break
                pos = player_positions(f)
                if shooter not in pos:
                    ok = False
                    break
                near = nearest_defender_distance(pos[shooter], {p: q for p, q in pos.items() if p in defs})
                if near is None:
                    ok = False
                    break
                players = (f.get("homePlayers") or []) + (f.get("awayPlayers") or [])
                det = {p["playerId"]: p.get("isDetected") for p in players}
                if det.get(shooter) != 1 or det.get(near[0]) != 1:
                    ok = False
                dists[tag] = near[1]
            rec[sid] = (ok, dists.get("rel", np.nan), dists.get("m12", np.nan))
    out = pd.DataFrame.from_dict(rec, orient="index", columns=["s4_ok", "d_rel_chk", "d_m05_chk"])
    out.index.name = "shotId"
    return out.reset_index()


def build_all():
    """Returns (chain list, sample DataFrame with S4 flags)."""
    cp = CACHE / "sample.pkl"
    if cp.exists():
        return pickle.loads(cp.read_bytes())
    CACHE.mkdir(parents=True, exist_ok=True)
    ds = build_jumper_dataset(SOURCE, TRACKING)
    shots = load_shots_table()
    chain = []

    def snap(label, df):
        chain.append((label, {f: (int((df.family == f).sum()), int(df.made.sum()) if "made" in df else None) for f in FAMS}, len(df)))

    chain.append(("1 build_jumper_dataset", {f: (int((ds.family == f).sum()), None) for f in sorted(ds.family.unique())}, len(ds)))
    d2 = ds[ds.family.isin(FAMS)].copy()
    chain.append(("2 family in {C&S, dribble}", {f: (int((d2.family == f).sum()), None) for f in FAMS}, len(d2)))
    d3 = d2[d2.d_rel.notna() & d2.d_m05.notna()].copy()
    chain.append(("3 d_rel & d_m05 non-null", {f: (int((d3.family == f).sum()), None) for f in FAMS}, len(d3)))
    cols = ["id", "outcome", "distance", "three", "shotQuality", "gameId", "fouled", "startFrame"]
    assert shots.id.is_unique
    m = d3.merge(shots[cols], left_on="shotId", right_on="id", how="left", suffixes=("", "_s"), validate="one_to_one")
    assert (m.gameId == m.gameId_s).all()
    m = m[m.outcome.notna() & m.distance.notna() & m.three.notna()].copy()
    m["made"] = m.outcome.astype(bool).astype(float)
    m["three"] = m.three.astype(float)
    m["cs"] = (m.family == "catch-and-shoot").astype(float)
    m["R05"] = m.d_m05 - m.d_rel
    m = m.drop(columns=["id", "gameId_s"]).reset_index(drop=True)
    chain.append(("4 merge shots, outcome/distance/three non-null", {f: (int((m.family == f).sum()), int(m.made[m.family == f].sum())) for f in FAMS}, len(m)))
    flags = detection_flags(m, shots)
    m = m.merge(flags, on="shotId", how="left", validate="one_to_one")
    res = (chain, m)
    cp.write_bytes(pickle.dumps(res))
    return res


# ---------------------------------------------------------------- models
def logit_fit(X, y, w=None, max_iter=100, tol=1e-10):
    """IRLS from zeros. Returns (beta, iters, converged, failed)."""
    n, k = X.shape
    w = np.ones(n) if w is None else w
    b = np.zeros(k)
    for it in range(1, max_iter + 1):
        eta = X @ b
        p = 1.0 / (1.0 + np.exp(-eta))
        W = w * p * (1 - p)
        g = X.T @ (w * (y - p))
        H = (X * W[:, None]).T @ X
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            return b, it, False, True
        if not np.all(np.isfinite(step)):
            return b, it, False, True
        b = b + step
        if np.max(np.abs(step)) < tol:
            return b, it, True, False
    return b, max_iter, False, False


def zc(x):
    return float(np.mean(x)), float(np.std(x))  # population SD (R1)


def design(df, consts, extra=None):
    """Intercept, d_rel_z, dist_z, dist2_z, three, cs, [extra cols]."""
    cols = [np.ones(len(df))]
    cols.append((df.d_rel.values - consts["d_rel"][0]) / consts["d_rel"][1])
    cols.append((df.distance.values - consts["distance"][0]) / consts["distance"][1])
    cols.append((df.distance.values ** 2 - consts["dist2"][0]) / consts["dist2"][1])
    cols.append(df.three.values)
    cols.append(df.cs.values)
    return np.column_stack(cols)


def get_consts(df, rcol="R05"):
    return {"d_rel": zc(df.d_rel.values), "distance": zc(df.distance.values),
            "dist2": zc(df.distance.values ** 2), "R": zc(df[rcol].values)}


def rz(df, consts):
    return (df.R05.values - consts["R"][0]) / consts["R"][1]


def resamples(games):
    rng = np.random.default_rng(SEED)
    idx = rng.integers(0, len(games), (NB, len(games)))
    return np.array([np.bincount(r, minlength=len(games)) for r in idx])  # counts per game per draw


def boot_p(draws):
    d = np.asarray(draws)
    return max(min(1.0, 2 * min(np.mean(d <= 0), np.mean(d >= 0))), 1 / NB)


def ci(draws):
    return np.percentile(draws, [2.5, 97.5])


def weights_for(df, games, counts_row):
    gi = pd.Series(range(len(games)), index=games)[df.gameId.values].values
    return counts_row[gi].astype(float)


def boot_logit(X, y, gidx, counts, coef_idx):
    """Weighted refit per draw. Returns draws array (NB x len(coef_idx)), fail count, max iters."""
    out = np.full((counts.shape[0], len(coef_idx)), np.nan)
    fails = 0
    mx = 0
    for i, c in enumerate(counts):
        w = c[gidx].astype(float)
        b, it, conv, failed = logit_fit(X, y, w)
        mx = max(mx, it)
        if failed or not conv:
            fails += 1
            continue
        out[i] = b[coef_idx]
    return out, fails, mx


def bce(y, p):
    p = np.clip(p, EPS, 1 - EPS)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def or_line(name, b, draws, extra=""):
    lo, hi = ci(draws[~np.isnan(draws)])
    return f"{name}: beta={b:.4f} OR={math.exp(b):.4f} CI=[{math.exp(lo):.4f}, {math.exp(hi):.4f}] (beta CI [{lo:.4f}, {hi:.4f}]) p={boot_p(draws[~np.isnan(draws)]):.4f} {extra}"


def logo_losses(df, rcol_fn=None):
    """Leave-one-game-out held-out per-shot losses for naive, BASE, BASE+R05. Returns DataFrame + fold table."""
    games = sorted(df.gameId.unique())
    parts, folds = [], []
    for g in games:
        tr, te = df[df.gameId != g], df[df.gameId == g]
        c = get_consts(tr)
        Xtr, Xte = design(tr, c), design(te, c)
        ytr, yte = tr.made.values, te.made.values
        zt, ze = (tr.R05.values - c["R"][0]) / c["R"][1], (te.R05.values - c["R"][0]) / c["R"][1]
        b0, i0, c0, f0 = logit_fit(Xtr, ytr)
        b1, i1, c1, f1 = logit_fit(np.column_stack([Xtr, zt]), ytr)
        p0 = 1 / (1 + np.exp(-(Xte @ b0)))
        p1 = 1 / (1 + np.exp(-(np.column_stack([Xte, ze]) @ b1)))
        pn = np.full(len(te), ytr.mean())
        parts.append(pd.DataFrame({"gameId": g, "naive": bce(yte, pn), "base": bce(yte, p0), "full": bce(yte, p1),
                                   "sq": bce(yte, te.shotQuality.values / 100.0) if te.shotQuality.notna().all() else np.nan}))
        folds.append(dict(game=g, n=len(te), made_rate_te=yte.mean(), naive=float(bce(yte, pn).mean()), base=float(bce(yte, p0).mean()),
                          full=float(bce(yte, p1).mean()), conv=(c0 and c1), failed=(f0 or f1)))
    return pd.concat(parts, ignore_index=True), pd.DataFrame(folds)


def bh(pvals: dict, q=0.05):
    names = sorted(pvals, key=lambda k: pvals[k])
    m = len(names)
    kmax = 0
    for k, n in enumerate(names, 1):
        if pvals[n] <= k / m * q:
            kmax = k
    res = {}
    # adjusted (monotone)
    adj = {}
    prev = 1.0
    for k in range(m, 0, -1):
        n = names[k - 1]
        prev = min(prev, pvals[n] * m / k)
        adj[n] = prev
    for k, n in enumerate(names, 1):
        res[n] = (pvals[n], adj[n], k <= kmax)
    return res


# ---------------------------------------------------------------- main
def main():
    chain, d = build_all()
    print("=== SAMPLE CHAIN (n; per family (n, made))")
    for lab, fam, n in chain:
        print(f"{lab}: total={n} {fam}")
    print(f"total made={int(d.made.sum())} of {len(d)}")
    print("games:", sorted(d.gameId.unique()), "shots per game:", d.groupby('gameId').size().to_dict())
    print("shotQuality non-null:", int(d.shotQuality.notna().sum()))
    print("S4 ok:", int(d.s4_ok.sum()), "by family:", d.groupby('family').s4_ok.sum().to_dict())
    print("check d_rel vs recomputed (rows with s4 frames present):",
          "max|diff rel|=%.3g" % np.nanmax(np.abs(d.d_rel - d.d_rel_chk)), "max|diff m05|=%.3g" % np.nanmax(np.abs(d.d_m05 - d.d_m05_chk)))
    print("R05 mean=%.4f sd(ddof0)=%.4f min=%.2f max=%.2f" % (d.R05.mean(), d.R05.std(ddof=0), d.R05.min(), d.R05.max()))

    games = sorted(d.gameId.unique())
    counts = resamples(games)
    gidx_of = lambda df: pd.Series(range(len(games)), index=games)[df.gameId.values].values

    # ---- primary
    c = get_consts(d)
    X = np.column_stack([design(d, c), rz(d, c)])
    y = d.made.values
    b, it, conv, failed = logit_fit(X, y)
    dr, fails, mx = boot_logit(X, y, gidx_of(d), counts, [6])
    dr = dr[:, 0]
    ok = dr[~np.isnan(dr)]
    se = ok.std(ddof=1)
    se0 = ok.std(ddof=0)
    lo, hi = ci(ok)
    mde = 2.8 * se
    print("\n=== PRIMARY")
    print("beta (R05_z) = %.6f ; OR/SD = %.4f ; SD of R05 (ft) = %.4f" % (b[6], math.exp(b[6]), c["R"][1]))
    print("full-sample coefs:", np.round(b, 4).tolist(), "iters=%d converged=%s" % (it, conv))
    print("bootstrap OR CI = [%.4f, %.4f] (beta [%.4f, %.4f])" % (math.exp(lo), math.exp(hi), lo, hi))
    print("SE (ddof=1) = %.4f ; SE (ddof=0) = %.4f ; MDE=2.8*SE=%.4f -> OR range [%.4f, %.4f]" % (se, se0, mde, math.exp(-mde), math.exp(mde)))
    print("p = %.4f ; failed draws = %d of %d ; max iters across draws = %d" % (boot_p(ok), fails, NB, mx))
    print("detected (CI excludes 1):", not (math.exp(lo) <= 1 <= math.exp(hi)))
    print("share draws beta<=0: %.4f, >=0: %.4f" % (np.mean(ok <= 0), np.mean(ok >= 0)))
    p_primary = boot_p(ok)

    # ---- S1
    L, folds = logo_losses(d)
    print("\n=== S1 held-out (LOGO)")
    print(folds.round(4).to_string())
    print("folds failed/non-converged:", int((~folds.conv | folds.failed).sum()))
    print("pooled mean log loss: naive=%.5f BASE=%.5f BASE+R05=%.5f ; diff (full-base)=%.5f" % (L.naive.mean(), L.base.mean(), L.full.mean(), (L.full - L.base).mean()))
    gi = pd.Series(range(len(games)), index=games)[L.gameId.values].values
    diff = (L.full - L.base).values
    sums = np.bincount(gi, weights=diff, minlength=len(games))
    ns = np.bincount(gi, minlength=len(games)).astype(float)
    bd = (counts @ sums) / (counts @ ns)
    s1lo, s1hi = ci(bd)
    p_s1 = boot_p(bd)
    print("S1 diff CI = [%.5f, %.5f]; p=%.4f ; detected(CI excludes 0)=%s ; improvement(CI wholly <0)=%s" % (s1lo, s1hi, p_s1, not (s1lo <= 0 <= s1hi), s1hi < 0))
    # extra: diffs vs naive for reference
    for nm in ("base", "full"):
        dd = (L[nm] - L.naive).values
        s_ = np.bincount(gi, weights=dd, minlength=len(games))
        b_ = (counts @ s_) / (counts @ ns)
        print("  %s minus naive: %.5f CI [%.5f, %.5f]" % (nm, dd.mean(), *ci(b_)))

    # ---- S2
    s2 = d[d.shotQuality.notna()].reset_index(drop=True)
    Xs = np.column_stack([design(s2, c), rz(s2, c)])
    ys = s2.shotQuality.values
    gs = gidx_of(s2)
    bs = np.linalg.lstsq(Xs, ys, rcond=None)[0]
    dr2 = np.full(NB, np.nan)
    f2 = 0
    for i, cn in enumerate(counts):
        w = cn[gs].astype(float)
        sw = np.sqrt(w)
        try:
            bb = np.linalg.solve((Xs * w[:, None]).T @ Xs, (Xs * w[:, None]).T @ ys)
            dr2[i] = bb[6]
        except np.linalg.LinAlgError:
            f2 += 1
    l2, h2 = ci(dr2[~np.isnan(dr2)])
    p_s2 = boot_p(dr2[~np.isnan(dr2)])
    print("\n=== S2 OLS shotQuality (n=%d)" % len(s2))
    print("coef on R05_z = %.4f pts/SD ; CI [%.4f, %.4f] ; p=%.4f ; failed=%d" % (bs[6], l2, h2, p_s2, f2))
    print("all coefs:", np.round(bs, 4).tolist())

    # ---- S3
    ds_ = (d.cs.values == 0).astype(float)
    z = rz(d, c)
    X3 = np.column_stack([design(d, c), z * d.cs.values, z * ds_])
    b3, it3, conv3, fail3 = logit_fit(X3, y)
    dr3, f3, mx3 = boot_logit(X3, y, gidx_of(d), counts, [6, 7])
    print("\n=== S3 by family (iters=%d conv=%s)" % (it3, conv3))
    pC = boot_p(dr3[~np.isnan(dr3[:, 0]), 0])
    pD = boot_p(dr3[~np.isnan(dr3[:, 1]), 1])
    print(or_line("C&S", b3[6], dr3[:, 0]))
    print(or_line("dribble", b3[7], dr3[:, 1]))
    print("failed draws=%d max iters=%d" % (f3, mx3))

    # ---- S4
    s4 = d[d.s4_ok == True].reset_index(drop=True)  # noqa: E712
    c4 = get_consts(s4)
    X4 = np.column_stack([design(s4, c4), rz(s4, c4)])
    y4 = s4.made.values
    b4, it4, conv4, fail4 = logit_fit(X4, y4)
    dr4, f4, mx4 = boot_logit(X4, y4, gidx_of(s4), counts, [6])
    p4 = boot_p(dr4[~np.isnan(dr4[:, 0]), 0])
    print("\n=== S4 detected-only (n=%d, made=%d; per family %s; per game %s)" % (len(s4), int(y4.sum()), s4.groupby('family').size().to_dict(), s4.groupby('gameId').size().to_dict()))
    print("SD of R05 in S4 = %.4f ft ; iters=%d conv=%s" % (c4["R"][1], it4, conv4))
    print(or_line("S4", b4[6], dr4[:, 0], "failed=%d" % f4))

    # ---- BH
    pv = {"S1": p_s1, "S2": p_s2, "S3-C&S": pC, "S3-dribble": pD, "S4": p4}
    print("\n=== BH q=0.05, family of 5 (p, BH-adjusted, reject)")
    for k, v in bh(pv).items():
        print(f"{k}: p={v[0]:.4f} adj={v[1]:.4f} reject={v[2]}")
    print("primary p (not in BH family) = %.4f" % p_primary)


if __name__ == "__main__":
    main()
