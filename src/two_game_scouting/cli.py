"""Blend a few tracked games with the league average, for any league.

    two-game-blend SEASON_CSV TRACKED_CSV [--min-n 20] [--nboot 2000] [--seed 20261118] [--out blend.csv]
    python -m two_game_scouting SEASON_CSV TRACKED_CSV ...

SEASON_CSV: season totals, one row per player, columns player, x, n (successes and trials, e.g. three-point attempts
and all attempts). TRACKED_CSV: the tracked games, same columns. Players in TRACKED_CSV are left out of the prior pool
(league rate and m come from everyone else), so no tracked player's own season leaks into the prior; pass
--keep-tracked-in-pool to use every season row.

Prints the league rate, m with its 95% bootstrap interval, and one line per tracked player: raw rate, own weight
n / (n + m) and the blend. Same numbers from Python: `scout(season_df, tracked_df)`.
"""
from __future__ import annotations

import argparse
import sys

import pandas as pd

from .shrinkage import (DEFAULT_MIN_N, DEFAULT_NBOOT, DEFAULT_SEED, blend, bootstrap_m, fit_prior_strength, league_rate,
                        own_weight)

COLUMNS = ["player", "x", "n"]


def _check(df: pd.DataFrame, name: str) -> pd.DataFrame:
    missing = [c for c in COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"{name}: missing columns {missing} (need {COLUMNS})")
    if df.player.duplicated().any():
        raise ValueError(f"{name}: duplicate players {sorted(df.player[df.player.duplicated()].unique())[:5]}")
    bad = (df.n < 0) | (df.x < 0) | (df.x > df.n)
    if bad.any():
        raise ValueError(f"{name}: {int(bad.sum())} rows with x < 0, n < 0 or x > n")
    return df


def scout(season: pd.DataFrame, tracked: pd.DataFrame, min_n: int = DEFAULT_MIN_N, nboot: int = DEFAULT_NBOOT,
          seed=DEFAULT_SEED, keep_tracked_in_pool: bool = False):
    """Fit the prior on `season` (minus the tracked players unless keep_tracked_in_pool) and blend every row of
    `tracked`. Both frames need columns player, x, n.

    Returns (prior, table): prior is a dict with league, m, m_lo, m_hi, pool_players, fit_players; table has one row
    per tracked player with x, n, raw, own_weight, blend (players with n = 0 get raw nan, own weight 0 and the league
    rate)."""
    season = _check(season, "season")
    tracked = _check(tracked, "tracked")
    pool = season if keep_tracked_in_pool else season[~season.player.isin(tracked.player)]
    if len(pool) < 2 or int((pool.n >= min_n).sum()) < 2:
        raise ValueError(f"prior pool too small: {len(pool)} players, {int((pool.n >= min_n).sum())} with n >= {min_n}")
    L = league_rate(pool.x, pool.n)
    m, lo, hi = bootstrap_m(pool.x, pool.n, min_n=min_n, nboot=nboot, seed=seed)
    fit = pool[pool.n >= min_n]
    _, m_raw, v_between = fit_prior_strength(fit.x, fit.n, L)
    t = tracked[COLUMNS].copy()
    x, n = t.x.astype(float), t.n.astype(float)
    t["raw"] = (x / n).where(n > 0)
    t["own_weight"] = own_weight(n, m) if m > 0 else (n > 0).astype(float)
    t["blend"] = blend(x, n, m, L) if m > 0 else t.raw.fillna(L)
    prior = {"league": L, "m": m, "m_lo": lo, "m_hi": hi, "pool_players": int(len(pool)),
             "fit_players": int(len(fit)), "m_raw": m_raw, "no_signal": v_between <= 0}
    return prior, t.reset_index(drop=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="two-game-blend", description=__doc__.split("\n\n")[0])
    ap.add_argument("season_csv", help="season totals: columns player, x, n")
    ap.add_argument("tracked_csv", help="tracked games: columns player, x, n")
    ap.add_argument("--min-n", type=int, default=DEFAULT_MIN_N, help="season trials needed to enter the m fit (20)")
    ap.add_argument("--nboot", type=int, default=DEFAULT_NBOOT, help="bootstrap draws for the m interval (2000)")
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED)
    ap.add_argument("--keep-tracked-in-pool", action="store_true",
                    help="fit the prior on every season row, tracked players included")
    ap.add_argument("--out", help="also write the per-player table to this CSV")
    a = ap.parse_args(argv)
    prior, t = scout(pd.read_csv(a.season_csv), pd.read_csv(a.tracked_csv), a.min_n, a.nboot, a.seed,
                     a.keep_tracked_in_pool)
    print(f"league rate L = {prior['league']:.4f} ({prior['pool_players']} players in the prior pool)")
    print(f"prior strength m = {prior['m']:.1f}, 95% bootstrap interval [{prior['m_lo']:.1f}, {prior['m_hi']:.1f}] "
          f"({prior['fit_players']} players with season n >= {a.min_n}, {a.nboot} draws)")
    if prior["no_signal"]:
        print("no between-player spread beyond sampling noise: m is the no-signal value, the blend is ~ the league rate")
    elif prior["m_raw"] < 0:
        print(f"raw m {prior['m_raw']:.1f} is negative, clipped to 0: the blend is the raw rate")
    print(f"a tracked player's own rate gets half the weight at n = m = {prior['m']:.1f} trials\n")
    w = max(6, int(t.player.astype(str).str.len().max()))
    print(f"{'player':<{w}}  {'x':>5}  {'n':>5}  {'raw':>6}  {'own wt':>6}  {'blend':>6}")
    for r in t.itertuples():
        raw = "   n/a" if pd.isna(r.raw) else f"{r.raw:6.3f}"
        print(f"{str(r.player):<{w}}  {r.x:>5g}  {r.n:>5g}  {raw}  {r.own_weight:6.3f}  {r.blend:6.3f}")
    if a.out:
        t.to_csv(a.out, index=False)
        print(f"\nwrote {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
