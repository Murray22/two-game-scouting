#!/usr/bin/env python3
"""RECOVERY_OUTCOME (spec: RECOVERY_OUTCOME_SCOPE.md, commit 0696544).

Does late defender recovery (R05 = d_m05 - d_rel) go with makes, beyond release distance?
Run from the repo root: .venv/bin/python -I scripts/recovery_outcome.py
All stdout is also written to reports/recovery_outcome_output.txt.

RESOLUTIONS (decided before any result was looked at; mirrored in reports/recovery_outcome.md):
 R1  Standardisation uses population SD (ddof=0). "distance squared" is the raw distance squared, then
     standardised like the other numeric covariates (same model space as squaring the standardised distance).
 R2  Every standardisation constant (BASE columns and R05) is computed once on the analysis sample for the
     primary, S2 and S3; bootstrap refits hold them fixed. S4 is "the primary model" on the S4 subset, so it
     re-standardises over the S4 subset (its own analysis sample) and holds those constants in its bootstrap.
 R3  The 2,000 game resamples are generated once, rng = numpy.random.default_rng(20261009),
     rng.integers(0, 10, size=(2000, 10)) over the sorted game ids, and reused by the primary, S1, S2, S3, S4
     ("same game resamples" / "same seed").
 R4  Bootstrap p = min(1, 2 * min(share of draws <= 0, share of draws >= 0)), floored at 1/2000 (null is 0 on the
     coefficient / log-odds / OLS / log-loss-difference scale; for ORs the same test on beta).
 R5  A singular Newton step, or no convergence within 100 iterations, counts as a failed draw. The STOP rule
     (>1% failed draws) is applied to the primary; for secondaries failures are reported and the draws kept
     (secondary draws that fail are dropped from that secondary's percentile/SE/p computation).
 R6  S1 "detected" = the 95% percentile CI of the pooled log-loss difference excludes 0; an improvement means
     the CI lies wholly below 0. The p-value is the R4 p-value for the difference.
 R7  S4 nearest defender is found separately at each of the two frames (release-12 and release) among the chance's
     defPlayerIds with a tracked position in that frame; the shooter and that defender must each have
     isDetected == 1 at both frames. A missing frame, untracked shooter, or no tracked defender excludes the shot.
 R8  Log loss clips probabilities to [1e-15, 1 - 1e-15]. Bootstrap CI = np.percentile(.., [2.5, 97.5]) (linear).
 R9  BH family = {S1, S2, S3-C&S, S3-dribble, S4} at q = 0.05, using the R4 p-values.
 R10 Figures (none specified) are two descriptive/diagnostic plots; they carry no inference.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from basketball_shot_trace.config import SOURCE_DIR, TRACKING_DIR  # noqa: E402
from basketball_shot_trace.dataset import (  # noqa: E402
    build_jumper_dataset,
    event_bundle,
    frames_for_game,
    list_games,
)
from basketball_shot_trace.shot_trace import player_positions, point_distance  # noqa: E402

SEED = 20261009
N_BOOT = 2000
OUT_TXT = ROOT / "reports" / "recovery_outcome_output.txt"
FIG_DIR = ROOT / "figures"


class Tee:
    def __init__(self, path):
        self.f = open(path, "w", encoding="utf-8")
        self.o = sys.stdout

    def write(self, s):
        self.f.write(s)
        self.o.write(s)

    def flush(self):
        self.f.flush()
        self.o.flush()


# ---------------------------------------------------------------- model code
def fit_logit(X, y, tol=1e-10, max_iter=100):
    """Unpenalised logistic regression by Newton-Raphson from zeros. Returns (beta, iters, converged)."""
    beta = np.zeros(X.shape[1])
    for it in range(1, max_iter + 1):
        eta = X @ beta
        p = 1.0 / (1.0 + np.exp(-eta))
        w = p * (1 - p)
        grad = X.T @ (y - p)
        hess = (X * w[:, None]).T @ X
        try:
            step = np.linalg.solve(hess, grad)
        except np.linalg.LinAlgError:
            return beta, it, False
        if not np.all(np.isfinite(step)):
            return beta, it, False
        beta = beta + step
        if np.max(np.abs(step)) < tol:
            return beta, it, True
    return beta, max_iter, False


def predict(X, beta):
    return 1.0 / (1.0 + np.exp(-(X @ beta)))


def logloss(y, p):
    p = np.clip(p, 1e-15, 1 - 1e-15)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def ols(X, y):
    return np.linalg.lstsq(X, y, rcond=None)[0]


def boot_p(draws):
    d = np.asarray(draws)
    lo = np.mean(d <= 0)
    hi = np.mean(d >= 0)
    return float(min(1.0, max(2 * min(lo, hi), 1.0 / N_BOOT)))


def ci(draws):
    return np.percentile(draws, [2.5, 97.5])


def std_cols(df_cols: dict[str, np.ndarray], consts=None):
    out = {}
    cs = {}
    for k, v in df_cols.items():
        if consts is None:
            cs[k] = (float(np.mean(v)), float(np.std(v)))
        else:
            cs[k] = consts[k]
        out[k] = (v - cs[k][0]) / cs[k][1]
    return out, cs


def design(d: pd.DataFrame, consts=None, with_r=True, by_family=False):
    raw = {
        "d_rel": d.d_rel.to_numpy(float),
        "distance": d.distance.to_numpy(float),
        "distance_sq": d.distance.to_numpy(float) ** 2,
        "R05": d.R05.to_numpy(float),
    }
    z, cs = std_cols(raw, consts)
    cas = (d.family == "catch-and-shoot").to_numpy(float)
    three = d.three.astype(float).to_numpy()
    cols = [np.ones(len(d)), z["d_rel"], z["distance"], z["distance_sq"], three, cas]
    names = ["const", "d_rel_z", "distance_z", "distance_sq_z", "three", "catch_and_shoot"]
    if by_family:
        cols += [z["R05"] * cas, z["R05"] * (1 - cas)]
        names += ["R05_z:C&S", "R05_z:dribble"]
    elif with_r:
        cols.append(z["R05"])
        names.append("R05_z")
    return np.column_stack(cols), names, cs


def boot_fit(X, y, games, game_ids, draws, kind="logit"):
    """Refit on each game resample (standardisation already fixed in X). Returns (betas [n_ok, k], n_fail)."""
    idx_by_game = {g: np.flatnonzero(games == g) for g in game_ids}
    betas, fail = [], 0
    for row in draws:
        idx = np.concatenate([idx_by_game[game_ids[j]] for j in row])
        if kind == "logit":
            b, _, ok = fit_logit(X[idx], y[idx])
            if not ok:
                fail += 1
                continue
        else:
            try:
                b = ols(X[idx], y[idx])
            except np.linalg.LinAlgError:
                fail += 1
                continue
        betas.append(b)
    return np.array(betas), fail


def report_coef(label, betas_boot, beta_hat, j, logscale=True):
    d = betas_boot[:, j]
    lo, hi = ci(d)
    se = float(np.std(d, ddof=1))
    p = boot_p(d)
    if logscale:
        print(f"  {label}: beta={beta_hat[j]:+.4f}  OR={np.exp(beta_hat[j]):.4f}  bootstrap SE={se:.4f}  "
              f"95% CI beta=[{lo:+.4f}, {hi:+.4f}]  OR CI=[{np.exp(lo):.4f}, {np.exp(hi):.4f}]  "
              f"p={p:.4f}  detected={'YES' if (lo > 0 or hi < 0) else 'no'}")
    else:
        print(f"  {label}: coef={beta_hat[j]:+.4f}  bootstrap SE={se:.4f}  95% CI=[{lo:+.4f}, {hi:+.4f}]  "
              f"p={p:.4f}  detected={'YES' if (lo > 0 or hi < 0) else 'no'}")
    return dict(est=float(beta_hat[j]), se=se, lo=float(lo), hi=float(hi), p=p, n=len(d))


# ---------------------------------------------------------------- S4 detection flags
def detected_flags(sample: pd.DataFrame) -> pd.Series:
    flags = {}
    for game_id, g in sample.groupby("gameId"):
        bundle = event_bundle(SOURCE_DIR, int(game_id))
        shots = pd.DataFrame(bundle["shots"]).set_index("id")
        chances = pd.DataFrame(bundle["chances"]).set_index("id")
        rel = {sid: int(shots.loc[sid, "startFrame"]) for sid in g.shotId}
        wanted = set()
        for r in rel.values():
            wanted.update([r - 12, r])
        frames = frames_for_game(TRACKING_DIR / f"{int(game_id)}_tracking_data.jsonl.gz", wanted)
        for row in g.itertuples():
            r = rel[row.shotId]
            chance_id = shots.loc[row.shotId, "chanceId"]
            defenders = set(chances.loc[chance_id]["defPlayerIds"]) if chance_id in chances.index else set()
            ok = True
            for fi in (r - 12, r):
                fr = frames.get(fi)
                if fr is None:
                    ok = False
                    break
                players = (fr.get("homePlayers") or []) + (fr.get("awayPlayers") or [])
                by_id = {p["playerId"]: p for p in players}
                pos = player_positions(fr)
                if row.shooterId not in pos:
                    ok = False
                    break
                dpos = {pid: pp for pid, pp in pos.items() if pid in defenders}
                if not dpos:
                    ok = False
                    break
                nid = min(dpos, key=lambda k: point_distance(pos[row.shooterId], dpos[k]))
                if by_id[row.shooterId].get("isDetected") != 1 or by_id[nid].get("isDetected") != 1:
                    ok = False
                    break
            flags[row.shotId] = ok
    return sample.shotId.map(flags)


# ---------------------------------------------------------------- main
def main():
    sys.stdout = Tee(OUT_TXT)
    print("RECOVERY_OUTCOME run; spec RECOVERY_OUTCOME_SCOPE.md @0696544")
    print(f"seed={SEED} n_boot={N_BOOT}")

    # ---- sample chain
    jd = build_jumper_dataset(SOURCE_DIR, TRACKING_DIR)
    fams = ["catch-and-shoot", "dribble-created", "other"]

    def chain_line(label, d):
        c = d.family.value_counts()
        parts = ", ".join(f"{f}={int(c.get(f, 0))}" for f in fams)
        print(f"  {label}: n={len(d)}  ({parts})")

    print("\n== SAMPLE CHAIN ==")
    chain_line("1 build_jumper_dataset", jd)
    s2 = jd[jd.family.isin(["catch-and-shoot", "dribble-created"])]
    chain_line("2 family in {C&S, dribble-created}", s2)
    s3 = s2[s2.d_rel.notna() & s2.d_m05.notna()]
    chain_line("3 d_rel and d_m05 non-null", s3)
    shots_all = []
    for g in list_games(SOURCE_DIR):
        sh = pd.DataFrame(event_bundle(SOURCE_DIR, g)["shots"])
        shots_all.append(sh[["id", "outcome", "distance", "three", "shotQuality", "gameId"]])
    shots_all = pd.concat(shots_all, ignore_index=True)
    assert shots_all.id.is_unique
    m = s3.drop(columns=["gameId"]).merge(
        shots_all.rename(columns={"id": "shotId"}), on="shotId", how="inner", validate="one_to_one"
    )
    chain_line("4a merged one-to-one on shotId=id", m)
    print(f"  (merge lost {len(s3) - len(m)} rows)")
    s4 = m[m.outcome.notna() & m.distance.notna() & m.three.notna()].copy()
    chain_line("4b outcome, distance, three non-null  = ANALYSIS SAMPLE", s4)
    s4["made"] = s4.outcome.astype(bool).astype(float)
    s4["three"] = s4.three.astype(bool)
    s4 = s4.sort_values("shotId").reset_index(drop=True)
    d = s4
    y = d.made.to_numpy()
    games = d.gameId.to_numpy()
    game_ids = sorted(set(games))
    assert len(game_ids) == 10, game_ids
    print(f"  games: {len(game_ids)}; shots per game: " + ", ".join(f"{g}:{int((games == g).sum())}" for g in game_ids))
    print(f"  make rate overall: {int(y.sum())} of {len(y)} = {y.mean():.4f}")
    for f in fams[:2]:
        sub = d[d.family == f]
        print(f"  make rate {f}: {int(sub.made.sum())} of {len(sub)} = {sub.made.mean():.4f}")
    print(f"  R05 (ft): mean={d.R05.mean():.4f} sd(ddof=0)={d.R05.std(ddof=0):.4f} min={d.R05.min():.3f} max={d.R05.max():.3f}")
    print(f"  corr(R05, d_rel)={np.corrcoef(d.R05, d.d_rel)[0, 1]:.4f}  corr(R05, d_m05)={np.corrcoef(d.R05, d.d_m05)[0, 1]:.4f}")
    print(f"  shotQuality non-null: {int(d.shotQuality.notna().sum())}")

    rng = np.random.default_rng(SEED)
    draws = rng.integers(0, len(game_ids), size=(N_BOOT, len(game_ids)))

    # ---- primary
    print("\n== PRIMARY: logit P(made) = BASE + beta * R05_z ==")
    X, names, cs = design(d)
    beta, iters, conv = fit_logit(X, y)
    score = X.T @ (y - predict(X, beta))
    print(f"  Newton-Raphson iterations={iters} converged={conv}  max|score| at solution={np.max(np.abs(score)):.2e}")
    print("  standardisation constants (mean, sd): " + "; ".join(f"{k}=({v[0]:.4f}, {v[1]:.4f})" for k, v in cs.items()))
    for n_, b_ in zip(names, beta):
        print(f"    {n_:>16s} {b_:+.4f}")
    bb, nfail = boot_fit(X, y, games, game_ids, draws)
    print(f"  bootstrap draws={N_BOOT} failed={nfail} ({100 * nfail / N_BOOT:.2f}%)")
    if nfail / N_BOOT > 0.01:
        print("STOP: more than 1% of bootstrap draws failed")
        sys.exit(2)
    j = names.index("R05_z")
    prim = report_coef("PRIMARY OR per SD of R05", bb, beta, j)
    mde = 2.8 * prim["se"]
    print(f"  MDE = 2.8 x SE = {mde:.4f} log-odds -> OR in [{np.exp(-mde):.4f}, {np.exp(mde):.4f}]")
    print(f"  SD of R05 (ft, ddof=0) = {cs['R05'][1]:.4f}")
    print(f"  DETECTED: {'YES' if (prim['lo'] > 0 or prim['hi'] < 0) else 'NO (not detected)'}")

    # ---- S1 leave-one-game-out
    print("\n== S1: leave-one-game-out held-out log loss ==")
    n = len(d)
    loss_base = np.zeros(n)
    loss_r = np.zeros(n)
    loss_naive = np.zeros(n)
    fold_fail = 0
    for g in game_ids:
        tr = games != g
        te = ~tr
        dtr, dte = d[tr], d[te]
        Xtr, _, c_tr = design(dtr, with_r=False)
        Xte, _, _ = design(dte, consts=c_tr, with_r=False)
        b0, _, ok0 = fit_logit(Xtr, y[tr])
        Xtr1, _, c_tr1 = design(dtr, with_r=True)
        Xte1, _, _ = design(dte, consts=c_tr1, with_r=True)
        b1, _, ok1 = fit_logit(Xtr1, y[tr])
        fold_fail += (not ok0) + (not ok1)
        loss_base[te] = logloss(y[te], predict(Xte, b0))
        loss_r[te] = logloss(y[te], predict(Xte1, b1))
        loss_naive[te] = logloss(y[te], np.full(te.sum(), y[tr].mean()))
    print(f"  fold fits non-converged: {fold_fail} of 20")
    print(f"  pooled mean log loss: naive={loss_naive.mean():.5f}  BASE={loss_base.mean():.5f}  BASE+R05={loss_r.mean():.5f}")
    diff = loss_r - loss_base
    print(f"  difference (BASE+R05 minus BASE) = {diff.mean():+.6f}   (BASE minus naive = {(loss_base - loss_naive).mean():+.6f})")
    gsum = np.array([diff[games == g].sum() for g in game_ids])
    gn = np.array([(games == g).sum() for g in game_ids])
    s1d = np.array([gsum[r].sum() / gn[r].sum() for r in draws])
    lo1, hi1 = ci(s1d)
    p1 = boot_p(s1d)
    print(f"  bootstrap SE={np.std(s1d, ddof=1):.6f}  95% CI=[{lo1:+.6f}, {hi1:+.6f}]  p={p1:.4f}  "
          f"improvement detected={'YES' if hi1 < 0 else 'no'}  (worsening detected={'YES' if lo1 > 0 else 'no'})")
    # per-game diffs
    print("  per-game mean diff: " + ", ".join(f"{g}:{gsum[i] / gn[i]:+.4f}" for i, g in enumerate(game_ids)))

    # ---- S2 OLS shotQuality
    print("\n== S2: OLS shotQuality (0-100) on BASE + R05_z ==")
    sq = d.shotQuality.notna().to_numpy()
    X2, names2, _ = design(d)  # constants from the full analysis sample (R2)
    X2s, y2, g2 = X2[sq], d.shotQuality.to_numpy(float)[sq], games[sq]
    b2 = ols(X2s, y2)
    bb2, f2 = boot_fit(X2s, y2, g2, game_ids, draws, kind="ols")
    print(f"  rows={int(sq.sum())}  failed draws={f2}")
    for n_, b_ in zip(names2, b2):
        print(f"    {n_:>16s} {b_:+.4f}")
    s2r = report_coef("S2 shotQuality points per SD of R05", bb2, b2, names2.index("R05_z"), logscale=False)

    # ---- S3 by family
    print("\n== S3: by family ==")
    X3, names3, _ = design(d, by_family=True)
    b3, it3, c3 = fit_logit(X3, y)
    bb3, f3 = boot_fit(X3, y, games, game_ids, draws)
    print(f"  iterations={it3} converged={c3} failed draws={f3}")
    s3c = report_coef("S3 C&S OR per SD", bb3, b3, names3.index("R05_z:C&S"))
    s3d = report_coef("S3 dribble OR per SD", bb3, b3, names3.index("R05_z:dribble"))
    for f in fams[:2]:
        print(f"  n {f} = {int((d.family == f).sum())}")

    # ---- S4 detected-only
    print("\n== S4: detected-only (shooter and nearest defender isDetected==1 at release-12 and release) ==")
    d["det"] = detected_flags(d).to_numpy()
    print(f"  shots detected at both frames: {int(d.det.sum())} of {len(d)}  "
          f"(C&S {int(d[d.family == 'catch-and-shoot'].det.sum())}, dribble {int(d[d.family == 'dribble-created'].det.sum())})")
    dd = d[d.det].reset_index(drop=True)
    yd, gd = dd.made.to_numpy(), dd.gameId.to_numpy()
    gids_d = sorted(set(gd))
    print(f"  games present: {len(gids_d)}; make rate {int(yd.sum())} of {len(yd)}")
    X4, names4, cs4 = design(dd)
    b4, it4, c4 = fit_logit(X4, yd)
    print(f"  iterations={it4} converged={c4}; R05 sd over S4 subset={cs4['R05'][1]:.4f}")
    # resamples over the 10 game slots; a game absent from S4 contributes no rows
    idx_by = {g: np.flatnonzero(gd == g) for g in game_ids}
    bb4, f4 = [], 0
    for row in draws:
        idx = np.concatenate([idx_by[game_ids[j_]] for j_ in row])
        b_, _, ok = fit_logit(X4[idx], yd[idx])
        if ok:
            bb4.append(b_)
        else:
            f4 += 1
    bb4 = np.array(bb4)
    print(f"  failed draws={f4}")
    s4r = report_coef("S4 OR per SD", bb4, b4, names4.index("R05_z"))
    print(f"  (primary for comparison: OR={np.exp(prim['est']):.4f}; sign agrees={np.sign(prim['est']) == np.sign(s4r['est'])}; "
          f"S4 detected={'YES' if (s4r['lo'] > 0 or s4r['hi'] < 0) else 'no'})")

    # ---- BH
    print("\n== BENJAMINI-HOCHBERG, q=0.05, family of 5 ==")
    pv = {"S1": p1, "S2": s2r["p"], "S3_C&S": s3c["p"], "S3_dribble": s3d["p"], "S4": s4r["p"]}
    names_sorted = sorted(pv, key=lambda k: pv[k])
    m_ = len(pv)
    kmax = 0
    for i, k in enumerate(names_sorted, 1):
        if pv[k] <= i / m_ * 0.05:
            kmax = i
    run = 1.0
    adj = {}
    for i in range(m_, 0, -1):
        k = names_sorted[i - 1]
        run = min(run, pv[k] * m_ / i)
        adj[k] = run
    for i, k in enumerate(names_sorted, 1):
        print(f"  {k:>11s}  p={pv[k]:.4f}  BH-adjusted={adj[k]:.4f}  rejected={'YES' if i <= kmax else 'no'}")

    # ---- figures
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    FIG_DIR.mkdir(exist_ok=True)
    fig, ax = plt.subplots(figsize=(6, 3.6))
    ax.hist(np.exp(bb[:, j]), bins=50, color="#4c78a8")
    ax.axvline(1, color="k", lw=1)
    ax.axvline(np.exp(prim["est"]), color="#e45756", lw=2, label=f"estimate OR={np.exp(prim['est']):.3f}")
    ax.axvline(np.exp(prim["lo"]), color="#e45756", ls="--")
    ax.axvline(np.exp(prim["hi"]), color="#e45756", ls="--", label="95% CI")
    ax.set_xlabel("odds ratio per SD of recovery (R05)")
    ax.set_ylabel("bootstrap draws")
    ax.set_title("Game-clustered bootstrap, 2,000 draws")
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIG_DIR / "recovery_outcome_bootstrap.png", dpi=130)
    plt.close(fig)

    bins = pd.qcut(d.R05, 5, labels=False)
    fig, ax = plt.subplots(figsize=(6, 3.6))
    xs, ys, ns, errs = [], [], [], []
    for b_ in range(5):
        sub = d[bins == b_]
        k, n_ = sub.made.sum(), len(sub)
        p_ = k / n_
        xs.append(sub.R05.mean())
        ys.append(p_)
        ns.append(n_)
        errs.append(1.96 * np.sqrt(p_ * (1 - p_) / n_))
    ax.errorbar(xs, ys, yerr=errs, fmt="o-", color="#4c78a8", capsize=3)
    ax.axhline(y.mean(), color="k", lw=1, ls=":")
    for x_, y_, n_ in zip(xs, ys, ns):
        ax.annotate(f"n={n_}", (x_, y_), textcoords="offset points", xytext=(0, 8), ha="center", fontsize=8)
    ax.set_xlabel("mean recovery R05 in quintile (ft)")
    ax.set_ylabel("make rate")
    ax.set_title("Raw make rate by recovery quintile (descriptive, not adjusted)")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "recovery_outcome_quintiles.png", dpi=130)
    plt.close(fig)
    print("\nquintile make rates (raw): " + ", ".join(f"{a:.2f}ft:{b_:.3f} (n={c_})" for a, b_, c_ in zip(xs, ys, ns)))
    print("\nfigures written: figures/recovery_outcome_bootstrap.png, figures/recovery_outcome_quintiles.png")
    sys.stdout.flush()


if __name__ == "__main__":
    main()
