"""Tests for src/two_game_scouting (the league-agnostic blend) and the synthetic example.

Simulated beta-binomial leagues with a known prior strength m = a + b: the fit recovers m, the bootstrap interval
contains it, and the blend beats both the raw rate and the league rate at small n. The gate tests prove the m check can
fail: an m-ignoring blend is caught by the same check the real blend passes."""
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from two_game_scouting import cli, shrinkage
from two_game_scouting.shrinkage import (M_NO_SIGNAL, blend, bootstrap_m, bootstrap_m_draws, evaluate_recovery,
                                         fit_prior_strength, league_rate, own_weight)

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


def _league(seed, a, b, players, n_lo, n_hi):
    rng = np.random.default_rng(seed)
    n = rng.integers(n_lo, n_hi, players)
    p = rng.beta(a, b, players)
    return rng.binomial(n, p).astype(float), n.astype(float), p


# --- league rate and m ---------------------------------------------------------------------------------------------
def test_league_rate_is_pooled():
    assert league_rate([1, 9], [10, 10]) == 0.5
    assert league_rate([1, 1], [2, 98]) == 0.02  # pooled, not the mean of the two rates (0.255)


@pytest.mark.parametrize("a,b", [(6, 14), (12, 28), (35, 65)])  # m = 20, 40, 100
def test_fit_recovers_known_m(a, b):
    x, n, _ = _league(11, a, b, 5000, 60, 300)
    m, m_raw, vb = fit_prior_strength(x, n, league_rate(x, n))
    assert vb > 0 and m == m_raw
    assert abs(m - (a + b)) / (a + b) < 0.15, m


def test_no_signal_and_negative_m():
    m, m_raw, vb = fit_prior_strength(np.full(10, 30), np.full(10, 60), 0.5)  # identical rates: no spread
    assert vb <= 0 and m == M_NO_SIGNAL and np.isnan(m_raw)
    m, m_raw, _ = fit_prior_strength(np.array([0, 100, 0, 100]), np.full(4, 100), 0.02)  # spread beyond L(1-L)
    assert m_raw < 0 and m == 0.0


# --- blend and own weight ------------------------------------------------------------------------------------------
def test_blend_endpoints():
    assert blend(0, 0, 25.0, 0.31) == pytest.approx(0.31)  # n = 0 -> league
    assert blend(7, 20, 0.0, 0.31) == 7 / 20  # m = 0 -> raw
    assert blend(7, 20, 1e12, 0.31) == pytest.approx(0.31)  # huge m -> league
    assert blend(3, 10, 10, 0.5) == (3 + 10 * 0.5) / 20


def test_own_weight():
    assert own_weight(10, 30) == 0.25
    assert own_weight(40, 40) == 0.5  # half weight at n = m
    assert own_weight(0, 40) == 0.0 and own_weight(25, 0) == 1.0
    n, m, x, L = np.array([1.0, 5, 20, 80]), 40.0, np.array([0.0, 2, 9, 30]), 0.35
    w = own_weight(n, m)
    assert np.allclose(blend(x, n, m, L), w * (x / n) + (1 - w) * L)  # the blend is the weighted average


def blend_respects_m(fn) -> bool:
    """The check behind the gate: with the same x, n and league rate, raising m must move the blend toward the
    league rate, m = 0 must give the raw rate, and the n = m point must be the midpoint."""
    x, n, L = 9.0, 20.0, 0.30
    raw = x / n
    vals = [fn(x, n, m, L) for m in (0.0, 5.0, 20.0, 200.0)]
    toward_league = all(abs(b - L) < abs(a - L) for a, b in zip(vals, vals[1:]))
    return bool(toward_league and abs(vals[0] - raw) < 1e-12 and abs(vals[2] - (raw + L) / 2) < 1e-12)


def test_blend_uses_m():
    assert blend_respects_m(blend)


@pytest.mark.parametrize("broken", [
    lambda x, n, m, league: x / n,  # m ignored: raw rate
    lambda x, n, m, league: (x + 10 * league) / (n + 10),  # m ignored: a fixed prior strength
    lambda x, n, m, league: (x + league) / (n + 1),  # m ignored: add-one smoothing
])
def test_gate_catches_a_blend_that_ignores_m(broken):
    assert not blend_respects_m(broken)


# --- bootstrap interval on m ---------------------------------------------------------------------------------------
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_bootstrap_m_interval_contains_truth(seed):
    x, n, _ = _league(100 + seed, 12, 28, 600, 20, 250)  # true m = 40
    m, lo, hi = bootstrap_m(x, n, min_n=20, nboot=400, seed=seed)
    assert lo < m < hi
    assert lo <= 40 <= hi, (m, lo, hi)
    assert hi - lo < 40  # an interval, not the whole line


def test_bootstrap_m_matches_its_draws_and_is_seeded():
    x, n, _ = _league(5, 12, 28, 300, 5, 200)  # some players below min_n
    m, lo, hi = bootstrap_m(x, n, min_n=20, nboot=300, seed=9)
    draws, nosig = bootstrap_m_draws(x, n, min_n=20, nboot=300, seed=9)
    assert (lo, hi) == tuple(np.percentile(draws, [2.5, 97.5])) and nosig == 0
    f = n >= 20
    assert m == fit_prior_strength(x[f], n[f], league_rate(x, n))[0]  # league rate over everyone, fit on n >= 20
    assert bootstrap_m(x, n, min_n=20, nboot=300, seed=9) == (m, lo, hi)
    # a shared generator continues its stream (the study's verify script relies on this)
    g = np.random.default_rng(9)
    d1, _ = bootstrap_m_draws(x, n, min_n=20, nboot=300, seed=g)
    d2, _ = bootstrap_m_draws(x, n, min_n=20, nboot=300, seed=g)
    assert np.array_equal(d1, draws) and not np.array_equal(d1, d2)


# --- recovery evaluation -------------------------------------------------------------------------------------------
def _recovery_pairs(seed, n_tracked=10):
    x, n, _ = _league(seed, 10, 10, 400, 200, 201)  # prior pool, m = 20
    L = league_rate(x, n)
    m, _, _ = fit_prior_strength(x, n, L)
    rng = np.random.default_rng(seed + 1)
    p = rng.beta(10, 10, 300)
    pairs = pd.DataFrame({"player": np.arange(300), "tx": rng.binomial(n_tracked, p).astype(float),
                          "tn": float(n_tracked), "tgt": rng.binomial(400, p) / 400})
    return pairs, m, L


def test_evaluate_recovery_blend_wins_at_small_n():
    pairs, m, L = _recovery_pairs(1)
    ev = evaluate_recovery(pairs, m, L, nboot=300)
    row = ev["mse"].iloc[0]
    assert row.kept == 300 and ev["players"] == 300
    assert row.S < row.R and row.S < row.L
    assert ev["D"] < 0 and ev["hi"] < 0
    assert row.R_lo <= row.R <= row.R_hi


def test_evaluate_recovery_gate_fails_when_blend_ignores_m(monkeypatch):
    pairs, m, L = _recovery_pairs(1)
    monkeypatch.setattr(shrinkage, "blend", lambda x, n, m, league: x / n)  # m ignored: S == R
    ev = evaluate_recovery(pairs, m, L, nboot=300)
    assert not (ev["D"] < 0 and ev["hi"] < 0)


def test_evaluate_recovery_dict_and_scalar_agree():
    pairs, m, L = _recovery_pairs(3)
    a = evaluate_recovery(pairs, m, L, nboot=100)
    b = evaluate_recovery(pairs.assign(metric="rate"), {"rate": m}, {"rate": L}, nboot=100)
    assert a["D"] == b["D"] and a["lo"] == b["lo"] and a["mse"].equals(b["mse"])


# --- the synthetic example and the CLI -----------------------------------------------------------------------------
def test_scout_leaves_tracked_players_out_of_the_pool():
    season = pd.DataFrame({"player": list("abcdef"), "x": [10, 20, 30, 12, 40, 5], "n": [50, 60, 70, 40, 90, 30]})
    tracked = pd.DataFrame({"player": ["a", "b"], "x": [3, 0], "n": [8, 0]})
    prior, t = cli.scout(season, tracked, nboot=50)
    assert prior["pool_players"] == 4
    assert prior["league"] == league_rate(season.x[2:], season.n[2:])
    b = t.set_index("player")
    assert b.loc["b", "blend"] == pytest.approx(prior["league"]) and b.loc["b", "own_weight"] == 0
    with pytest.raises(ValueError):
        cli.scout(season, pd.DataFrame({"player": ["a"], "x": [9], "n": [8]}))  # x > n


def test_example_csvs_are_what_the_generator_writes():
    sys.path.insert(0, str(EXAMPLES))
    try:
        import make_synthetic
    finally:
        sys.path.remove(str(EXAMPLES))
    season, tracked = make_synthetic.make()
    assert season.to_csv(index=False) == (EXAMPLES / "synthetic_season_totals.csv").read_text()
    assert tracked.to_csv(index=False) == (EXAMPLES / "synthetic_tracked.csv").read_text()
    assert season.player.str.startswith("SYNTHETIC-").all()


def test_example_runs_from_the_command_line(tmp_path):
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src") + os.pathsep + os.environ.get("PYTHONPATH", ""))
    out_csv = tmp_path / "blend.csv"
    r = subprocess.run([sys.executable, "-m", "two_game_scouting", str(EXAMPLES / "synthetic_season_totals.csv"),
                        str(EXAMPLES / "synthetic_tracked.csv"), "--out", str(out_csv)],
                       check=True, capture_output=True, text=True, cwd=tmp_path, env=env)
    assert "prior strength m = " in r.stdout and "SYNTHETIC-030" in r.stdout
    t = pd.read_csv(out_csv)
    assert len(t) == 30 and list(t.columns) == ["player", "x", "n", "raw", "own_weight", "blend"]
    prior, _ = cli.scout(pd.read_csv(EXAMPLES / "synthetic_season_totals.csv"),
                         pd.read_csv(EXAMPLES / "synthetic_tracked.csv"))
    assert prior["m_lo"] <= 40 <= prior["m_hi"]  # the generator's true m = 14 + 26
    assert np.allclose(t.blend, blend(t.x, t.n, prior["m"], prior["league"]))
    assert ((t.blend - prior["league"]).abs() <= (t.raw - prior["league"]).abs() + 1e-12).all()
