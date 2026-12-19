"""The two-game blend, league-agnostic.

A player's rate from a few tracked games is blended with the league average:

    blend = (x + m * L) / (n + m)

where x successes in n tracked trials are the player's own numbers, L is the league rate and m is the prior strength,
the number of tracked trials at which the player's own rate gets half the weight. m is fitted by method of moments
(beta-binomial) on season totals of players who are NOT in the tracked games, so no tracked player leaks into the
prior.

Everything here is pure numpy/pandas: arrays and data frames in, numbers out. Nothing reads files.

    league_rate(x, n)                         pooled rate sum(x) / sum(n)
    fit_prior_strength(x, n, league)          method-of-moments m -> (m_used, m_raw, v_between)
    blend(x, n, m, league)                    the blended rate (alias: shrink)
    own_weight(n, m)                          n / (n + m), the weight on the player's own rate
    bootstrap_m(x, n, min_n, nboot, seed)     m with a player-bootstrap 95% interval -> (m, lo, hi)
    evaluate_recovery(pairs, m, league)       raw vs league vs blend against a held-out target, player bootstrap
"""
from __future__ import annotations

import numpy as np
import pandas as pd

DEFAULT_SEED = 20261118
DEFAULT_NBOOT = 2000
DEFAULT_MIN_N = 20
M_NO_SIGNAL = 1000.0  # m used when the season rates show no between-player spread beyond sampling noise


def league_rate(x, n) -> float:
    """Pooled league rate: total successes over total trials."""
    x = np.asarray(x, float)
    n = np.asarray(n, float)
    return float(x.sum() / n.sum())


def fit_prior_strength(x, n, league, no_signal: float = M_NO_SIGNAL):
    """Method-of-moments beta-binomial prior strength m from season totals.

    Pass only players with enough season trials (the study uses n >= 20) and none of the players you want to blend.

        V_between = var(r, ddof=1) - mean(r (1 - r) / n),   r = x / n
        m = L (1 - L) / V_between - 1

    Returns (m_used, m_raw, v_between). When V_between <= 0 (no spread beyond sampling noise) m_used is `no_signal`
    and m_raw is nan. A negative raw m is clipped to 0 in m_used (the blend is then the raw rate).
    """
    x = np.asarray(x, float)
    n = np.asarray(n, float)
    r = x / n
    v_between = float(np.var(r, ddof=1) - np.mean(r * (1 - r) / n))
    if v_between <= 0:
        return no_signal, float("nan"), v_between
    m_raw = league * (1 - league) / v_between - 1.0
    return max(m_raw, 0.0), float(m_raw), v_between


def blend(x, n, m, league):
    """Blended rate (x + m * league) / (n + m). n = 0 gives the league rate; m = 0 gives the raw rate x / n.

    Works on scalars, numpy arrays and pandas Series alike."""
    return (x + m * league) / (n + m)


shrink = blend  # the name used in the study's script and report ("S", the shrunk estimate)


def own_weight(n, m):
    """Weight on the player's own rate in the blend: n / (n + m). It passes 0.5 at n = m."""
    return n / (n + m)


def bootstrap_m_draws(x, n, min_n: int = DEFAULT_MIN_N, nboot: int = DEFAULT_NBOOT, seed=DEFAULT_SEED,
                      no_signal: float = M_NO_SIGNAL):
    """Player bootstrap of m. Players are resampled with replacement; in each draw the league rate is refitted on the
    whole resample and m on the resampled players with n >= min_n.

    `seed` may be an int or a numpy Generator (passed through unchanged, so one generator can be shared across several
    calls). Returns (draws, n_no_signal): the m of every draw and how many draws had no between-player signal (m set
    to `no_signal` there)."""
    x = np.asarray(x, float)
    n = np.asarray(n, float)
    rng = np.random.default_rng(seed)
    ms, nosig = [], 0
    for _ in range(nboot):
        ix = rng.integers(0, len(x), len(x))
        bx, bn = x[ix], n[ix]
        L = bx.sum() / bn.sum()
        f = bn >= min_n
        mu, _, vb = fit_prior_strength(bx[f], bn[f], L, no_signal)
        if vb <= 0:
            nosig += 1
        ms.append(mu)
    return np.array(ms), nosig


def bootstrap_m(x, n, min_n: int = DEFAULT_MIN_N, nboot: int = DEFAULT_NBOOT, seed=DEFAULT_SEED,
                no_signal: float = M_NO_SIGNAL):
    """m with a 95% percentile interval from a player bootstrap.

    x, n: season totals of the players in the prior pool (not the players you will blend). The point m uses the
    league rate over all of them and the fit over those with n >= min_n; the interval is the 2.5 and 97.5 percentiles
    of bootstrap_m_draws. Returns (m, lo, hi)."""
    x = np.asarray(x, float)
    n = np.asarray(n, float)
    f = n >= min_n
    m, _, _ = fit_prior_strength(x[f], n[f], league_rate(x, n), no_signal)
    draws, _ = bootstrap_m_draws(x, n, min_n, nboot, seed, no_signal)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return float(m), float(lo), float(hi)


# ----------------------------------------------------------------------------------------------------------------
# recovery evaluation: does the blend predict a player's rate elsewhere better than the raw rate and the league rate?
# ----------------------------------------------------------------------------------------------------------------
def add_losses(pairs: pd.DataFrame, m: dict, league: dict) -> pd.DataFrame:
    """pairs needs columns metric, tx, tn, tgt (tracked successes, tracked trials, target rate). m and league map
    metric -> value. Adds the three estimates R (raw tx / tn), L (league), S (blend) and their squared errors."""
    out = pairs.copy()
    out["R"] = out.tx / out.tn
    out["L"] = out.metric.map(league)
    mm = out.metric.map(m)
    out["S"] = blend(out.tx, out.tn, mm, out.L)
    for k in "RLS":
        out["se" + k] = (out[k] - out.tgt) ** 2
    return out


def d_from_mse(mse_r, mse_l, mse_s):
    """D = mean over metrics of [MSE(S) - min(MSE(R), MSE(L))]; arrays over metrics (last axis). Negative D: the blend
    beats the better of the two baselines."""
    return np.nanmean(mse_s - np.minimum(mse_r, mse_l), axis=-1)


def bootstrap_mse(scored: pd.DataFrame, metrics: list[str], seed=DEFAULT_SEED, nboot=DEFAULT_NBOOT):
    """Player bootstrap. Returns (players, mse array (nboot, 3, len(metrics)) for R, L, S, point mse (3, nmetrics),
    counts per metric). Whole players are resampled; a player's pairs stay together."""
    players = np.array(sorted(scored.player.unique()))
    pidx = {p: i for i, p in enumerate(players)}
    pi = scored.player.map(pidx).to_numpy()
    mi = scored.metric.map({t: i for i, t in enumerate(metrics)}).to_numpy()
    P, M = len(players), len(metrics)
    loss = np.zeros((3, P, M))
    cnt = np.zeros((P, M))
    for k, col in enumerate(["seR", "seL", "seS"]):
        np.add.at(loss[k], (pi, mi), scored[col].to_numpy())
    np.add.at(cnt, (pi, mi), 1.0)
    point = loss.sum(1) / cnt.sum(0)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, P, size=(nboot, P))
    w = np.zeros((nboot, P))
    for b in range(nboot):
        w[b] = np.bincount(idx[b], minlength=P)
    c = w @ cnt  # (nboot, M)
    with np.errstate(invalid="ignore", divide="ignore"):
        mse = np.stack([(w @ loss[k]) / c for k in range(3)], axis=1)  # (nboot, 3, M)
    return players, mse, point, cnt.sum(0)


def recovery_summary(scored: pd.DataFrame, metrics: list[str], seed=DEFAULT_SEED, nboot=DEFAULT_NBOOT) -> dict:
    """D with its player-bootstrap percentile CI, SE and minimum detectable effect (2.8 x SE), from scored pairs
    (add_losses output). Also returns the point and bootstrap MSEs."""
    players, mse, point, cnt = bootstrap_mse(scored, metrics, seed, nboot)
    d_point = float(d_from_mse(point[0], point[1], point[2]))
    d_boot = d_from_mse(mse[:, 0], mse[:, 1], mse[:, 2])
    lo, hi = np.percentile(d_boot, [2.5, 97.5])
    se = float(np.std(d_boot, ddof=1))
    return {
        "D": d_point, "lo": float(lo), "hi": float(hi), "se": se, "mde": 2.8 * se, "players": len(players),
        "point": point, "mse_boot": mse, "counts": cnt, "d_boot": d_boot,
        "n_boot_metric_empty": int(np.isnan(mse).any(axis=(1, 2)).sum()),
    }


def evaluate_recovery(pairs: pd.DataFrame, m, league, seed=DEFAULT_SEED, nboot=DEFAULT_NBOOT) -> dict:
    """Score raw (R), league (L) and blend (S) against a held-out target rate, with a player bootstrap.

    pairs: one row per (player, metric) with columns player, tx, tn, tgt (tracked successes, tracked trials, the
    player's rate in other games); a `metric` column is optional (one metric if absent). m and league: a number (one
    metric) or a dict metric -> value. Whole players are resampled, so a player's pairs across metrics stay together.

    Returns a dict:
      mse   DataFrame, one row per metric: kept, R, L, S (point MSE) and R_lo .. S_hi (95% bootstrap CIs)
      D, lo, hi, se, mde, players   D = mean over metrics of MSE(S) - min(MSE(R), MSE(L)), its CI, SE, 2.8 x SE
      summary   the full recovery_summary dict (bootstrap arrays included)
    """
    pairs = pairs.copy()
    if "metric" not in pairs.columns:
        pairs["metric"] = "rate"
    metrics = list(dict.fromkeys(pairs.metric))
    m = m if isinstance(m, dict) else {t: m for t in metrics}
    league = league if isinstance(league, dict) else {t: league for t in metrics}
    scored = add_losses(pairs, m, league)
    S = recovery_summary(scored, metrics, seed, nboot)
    rows = []
    for i, t in enumerate(metrics):
        row = {"metric": t, "kept": int(S["counts"][i])}
        for k, nm in enumerate("RLS"):
            lo, hi = np.nanpercentile(S["mse_boot"][:, k, i], [2.5, 97.5])
            row[nm], row[nm + "_lo"], row[nm + "_hi"] = float(S["point"][k][i]), float(lo), float(hi)
        rows.append(row)
    return {"mse": pd.DataFrame(rows).set_index("metric"), "D": S["D"], "lo": S["lo"], "hi": S["hi"], "se": S["se"],
            "mde": S["mde"], "players": S["players"], "summary": S}
