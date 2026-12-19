"""Post hoc skeptic checks on RECOVERY_OUTCOME (labelled post hoc; not in the pre-registered spec).

Run:  TMPDIR=~/.cache/basketball-recovery_outcome-blind/tmp .venv/bin/python -I verify/recovery_outcome_skeptic.py > verify/recovery_outcome_skeptic_raw.txt
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import recovery_outcome_blind as rb  # noqa: E402


def fit_boot(df, rcol, counts, games, label, restandardise=True):
    """Primary-style model with exposure column rcol; game-clustered bootstrap with shared resamples."""
    df = df[df[rcol].notna()].reset_index(drop=True)
    c = rb.get_consts(df, rcol)
    z = (df[rcol].values - c["R"][0]) / c["R"][1]
    X = np.column_stack([rb.design(df, c), z])
    y = df.made.values
    b, it, conv, failed = rb.logit_fit(X, y)
    gidx = pd.Series(range(len(games)), index=games)[df.gameId.values].values
    dr, fails, mx = rb.boot_logit(X, y, gidx, counts, [6])
    ok = dr[~np.isnan(dr[:, 0]), 0]
    lo, hi = rb.ci(ok)
    print(f"{label}: n={len(df)} made={int(y.sum())} SD({rcol})={c['R'][1]:.4f} ft beta={b[6]:.4f} OR={math.exp(b[6]):.4f} "
          f"game-CI=[{math.exp(lo):.4f}, {math.exp(hi):.4f}] p={rb.boot_p(ok):.4f} iters={it} conv={conv} failed={fails}")
    return b, ok, c, X, y, gidx


def main():
    chain, d = rb.build_all()
    # d_m04 / d_m08 are carried in the sample from build_jumper_dataset
    d["R04"] = d.d_m04 - d.d_rel
    d["R08"] = d.d_m08 - d.d_rel
    games = sorted(d.gameId.unique())
    counts = rb.resamples(games)
    print("=== POST HOC SKEPTIC CHECKS (not pre-registered)")
    print("R04 non-null:", int(d.R04.notna().sum()), "R08 non-null:", int(d.R08.notna().sum()), "of", len(d))
    print("corr(R04,R05)=%.3f corr(R08,R05)=%.3f" % (d.R04.corr(d.R05), d.R08.corr(d.R05)))

    print("\n--- 1. alternative leads (BASE + R, standardised over rows with the lead non-null)")
    fit_boot(d, "R05", counts, games, "R05 (primary rows, reference)")
    fit_boot(d, "R04", counts, games, "R04 (0.4 s)")
    fit_boot(d, "R08", counts, games, "R08 (0.8 s)")
    dd = d[d.R08.notna()]
    fit_boot(dd, "R05", counts, games, "R05 on rows with R08 non-null (same rows as R08 fit)")

    print("\n--- 2. crude association: made ~ R05_z only")
    c = rb.get_consts(d)
    z = rb.rz(d, c)
    X = np.column_stack([np.ones(len(d)), z])
    y = d.made.values
    gidx = pd.Series(range(len(games)), index=games)[d.gameId.values].values
    b, it, conv, _ = rb.logit_fit(X, y)
    dr, fails, _ = rb.boot_logit(X, y, gidx, counts, [1])
    ok = dr[~np.isnan(dr[:, 0]), 0]
    lo, hi = rb.ci(ok)
    print(f"crude: beta={b[1]:.4f} OR={math.exp(b[1]):.4f} game-CI=[{math.exp(lo):.4f}, {math.exp(hi):.4f}] p={rb.boot_p(ok):.4f} iters={it} conv={conv} failed={fails}")
    print("corr(R05, made) = %.4f ; corr(d_rel, made) = %.4f ; corr(distance, made) = %.4f" % (d.R05.corr(d.made), d.d_rel.corr(d.made), d.distance.corr(d.made)))

    print("\n--- 3. clustering: shot-level bootstrap CI for the primary OR vs game-clustered")
    cc = rb.get_consts(d)
    Xp = np.column_stack([rb.design(d, cc), rb.rz(d, cc)])
    rng = np.random.default_rng(rb.SEED)
    sb = np.full(rb.NB, np.nan)
    f = 0
    for i in range(rb.NB):
        idx = rng.integers(0, len(d), len(d))
        bb, it, conv, failed = rb.logit_fit(Xp[idx], y[idx])
        if failed or not conv:
            f += 1
            continue
        sb[i] = bb[6]
    ok = sb[~np.isnan(sb)]
    lo, hi = rb.ci(ok)
    gb, gok, *_ = fit_boot(d, "R05", counts, games, "game-clustered primary")
    glo, ghi = rb.ci(gok)
    print(f"shot-level bootstrap: OR CI=[{math.exp(lo):.4f}, {math.exp(hi):.4f}] SE={ok.std(ddof=1):.4f} failed={f}")
    print(f"game-clustered      : OR CI=[{math.exp(glo):.4f}, {math.exp(ghi):.4f}] SE={gok.std(ddof=1):.4f}")
    print("width ratio (game / shot) = %.3f" % ((ghi - glo) / (hi - lo)))

    print("\n--- 4. baseline weakness: per-fold BASE vs naive, and vendor shotQuality/100 as a probability")
    L, folds = rb.logo_losses(d)
    folds["sq"] = L.groupby("gameId").sq.mean().values
    folds["full_minus_base"] = folds.full - folds.base
    print(folds.round(5).to_string())
    print("pooled: naive=%.5f BASE=%.5f BASE+R05=%.5f shotQuality/100=%.5f" % (L.naive.mean(), L.base.mean(), L.full.mean(), L.sq.mean()))
    print("folds where BASE < naive: %d of 10 ; folds where BASE+R05 > BASE: %d of 10" % ((folds.base < folds.naive).sum(), (folds.full > folds.base).sum()))
    gi = pd.Series(range(len(games)), index=games)[L.gameId.values].values
    ns = np.bincount(gi, minlength=len(games)).astype(float)
    for a, bn in (("sq", "naive"), ("sq", "base"), ("base", "naive")):
        dif = (L[a] - L[bn]).values
        s_ = np.bincount(gi, weights=dif, minlength=len(games))
        bd = (counts @ s_) / (counts @ ns)
        print(f"  {a} minus {bn}: {dif.mean():+.5f} game-bootstrap CI [{rb.ci(bd)[0]:+.5f}, {rb.ci(bd)[1]:+.5f}]")
    from_sq = d.shotQuality.values / 100
    print("AUC-style check: corr(shotQuality, made)=%.4f ; mean(shotQuality/100)=%.4f vs make rate %.4f" % (d.shotQuality.corr(d.made), from_sq.mean(), d.made.mean()))

    print("\n--- 5. drop blocked and fouled shots; rerun primary (re-standardised over subset)")
    print("blocked:", int((d.contestLevel == "blocked").sum()), "made among blocked:", int(d.made[d.contestLevel == "blocked"].sum()),
          "| fouled:", int(d.fouled.astype(bool).sum()), "made among fouled:", int(d.made[d.fouled.astype(bool)].sum()),
          "| either:", int(((d.contestLevel == "blocked") | d.fouled.astype(bool)).sum()))
    keep = d[(d.contestLevel != "blocked") & (~d.fouled.astype(bool))]
    fit_boot(keep, "R05", counts, games, "drop blocked+fouled")
    fit_boot(d[d.contestLevel != "blocked"], "R05", counts, games, "drop blocked only")
    fit_boot(d[~d.fouled.astype(bool)], "R05", counts, games, "drop fouled only")


if __name__ == "__main__":
    main()
