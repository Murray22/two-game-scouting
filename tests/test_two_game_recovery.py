"""Tests for scripts/two_game_recovery.py (its estimators are imported from src/two_game_scouting/shrinkage.py): the
estimators, the bootstrap, and the two synthetic cases the spec requires (a world where shrinking must win and a world
where the raw estimate must win). The meta-tests prove the gate can fail:
with the shrink formula broken, the shrink-wins case no longer reports a win."""
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from two_game_scouting import shrinkage  # noqa: E402

_spec = importlib.util.spec_from_file_location("two_game_recovery", ROOT / "scripts" / "two_game_recovery.py")
tgr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tgr)


def _world(seed, n_pool, pool_a, pool_b, n_tr, tr_a, tr_b, n_tracked_trials, n_other=400, metric="T1"):
    """Pool players (no tracked game): season totals from Beta(pool_a, pool_b) rates, 200 trials each.
    Tracked players: true rate ~ Beta(tr_a, tr_b); tracked n trials; target = rate in n_other other trials."""
    rng = np.random.default_rng(seed)
    pool_n = np.full(n_pool, 200)
    pool_x = rng.binomial(pool_n, rng.beta(pool_a, pool_b, n_pool))
    league = pool_x.sum() / pool_n.sum()
    m_used, _, _ = tgr.fit_prior_strength(pool_x, pool_n, league)
    p = rng.beta(tr_a, tr_b, 300)
    tx = rng.binomial(n_tracked_trials, p)
    tgt = rng.binomial(n_other, p) / n_other
    pairs = pd.DataFrame({"player": np.arange(300), "metric": metric, "tx": tx.astype(float),
                          "tn": float(n_tracked_trials), "tgt": tgt})
    return tgr.add_losses(pairs, {metric: m_used}, {metric: league}), m_used, league


def _d(scored, metric="T1"):
    pt = [scored.loc[scored.metric == metric, c].mean() for c in ("seR", "seL", "seS")]
    return float(tgr.d_from_mse(np.array([pt[0]]), np.array([pt[1]]), np.array([pt[2]])))


def shrink_wins_case():
    # same population everywhere (rates ~ Beta(10, 10)), 10 tracked trials: raw is noisy, league ignores the player.
    scored, m, _ = _world(1, 400, 10, 10, 10, 10, 10, 10)
    return scored, m


def raw_wins_case():
    # pool is tight around 0.5 (large fitted m); tracked players are extreme (0.05 or 0.95) with 100 trials each.
    rng = np.random.default_rng(2)
    n_pool = 400
    pool_n = np.full(n_pool, 200)
    pool_x = rng.binomial(pool_n, rng.beta(60, 60, n_pool))
    league = pool_x.sum() / pool_n.sum()
    m_used, _, _ = tgr.fit_prior_strength(pool_x, pool_n, league)
    p = np.where(rng.random(300) < 0.5, 0.05, 0.95)
    tx = rng.binomial(100, p)
    tgt = rng.binomial(400, p) / 400
    pairs = pd.DataFrame({"player": np.arange(300), "metric": "T1", "tx": tx.astype(float), "tn": 100.0, "tgt": tgt})
    return tgr.add_losses(pairs, {"T1": m_used}, {"T1": league}), m_used


def test_shrink_formula():
    assert tgr.shrink(3, 10, 10, 0.5) == (3 + 10 * 0.5) / 20
    assert tgr.shrink(0, 5, 0, 0.7) == 0.0  # m = 0 -> raw
    assert abs(tgr.shrink(7, 10, 1e9, 0.3) - 0.3) < 1e-6  # huge m -> league


def test_fit_prior_strength_recovers_beta_binomial():
    rng = np.random.default_rng(5)
    n = np.full(4000, 60)
    x = rng.binomial(n, rng.beta(6, 14, 4000))  # alpha + beta = 20
    league = x.sum() / n.sum()
    m, m_raw, vb = tgr.fit_prior_strength(x, n, league)
    assert vb > 0 and abs(m - 20) < 2.0


def test_no_between_variance_gives_1000():
    n = np.full(500, 100)
    rng = np.random.default_rng(6)
    x = rng.binomial(n, 0.4)  # identical true rates: sampling noise only
    league = x.sum() / n.sum()
    m, _, vb = tgr.fit_prior_strength(x, n, league)
    if vb <= 0:
        assert m == tgr.M_NO_SIGNAL
    assert m >= 0
    # forced case: constant rates have zero variance
    m2, _, vb2 = tgr.fit_prior_strength(np.full(10, 30), np.full(10, 60), 0.5)
    assert vb2 <= 0 and m2 == tgr.M_NO_SIGNAL


def test_negative_m_clipped_to_zero():
    # rates spread far beyond L(1-L): raw m below zero
    m, m_raw, _ = tgr.fit_prior_strength(np.array([0, 100, 0, 100, 0, 100]), np.full(6, 100), 0.02)
    assert m_raw < 0 and m == 0.0


def test_shrinking_must_win():
    scored, m = shrink_wins_case()
    assert m > 1
    assert _d(scored) < -0.001, "S should beat both R and L here"
    P = tgr.primary_summary(scored, ["T1"], nboot=300)
    assert P["hi"] < 0, "the CI should exclude 0 on the shrink side"


def test_raw_must_win():
    scored, m = raw_wins_case()
    assert scored.seR.mean() < scored.seS.mean() and scored.seR.mean() < scored.seL.mean()
    assert _d(scored) > 0.001, "D should be positive: shrinking loses to the raw rate here"
    P = tgr.primary_summary(scored, ["T1"], nboot=300)
    assert P["lo"] > 0


def test_bootstrap_is_deterministic_and_keeps_players_together():
    scored, _ = shrink_wins_case()
    scored = pd.concat([scored.assign(metric="T1"), scored.assign(metric="T2")], ignore_index=True)
    scored["metric"] = np.where(np.arange(len(scored)) < 300, "T1", "T2")
    a = tgr.primary_summary(scored, ["T1", "T2"], nboot=200)
    b = tgr.primary_summary(scored, ["T1", "T2"], nboot=200)
    assert a["lo"] == b["lo"] and a["hi"] == b["hi"] and a["se"] == b["se"]
    assert a["players"] == scored.player.nunique()


def test_mde_is_2_8_se():
    scored, _ = shrink_wins_case()
    P = tgr.primary_summary(scored, ["T1"], nboot=200)
    assert abs(P["mde"] - 2.8 * P["se"]) < 1e-15


def test_min_inside_each_resample():
    # D uses min(R, L) per resample, not the point-estimate winner
    r, l_, s = np.array([[1.0, 5.0]]), np.array([[4.0, 2.0]]), np.array([[3.0, 3.0]])
    assert abs(tgr.d_from_mse(r, l_, s)[0] - np.mean([3 - 1, 3 - 2])) < 1e-12


def test_build_pairs_subtraction_and_consistency():
    tracked = {"T1": pd.DataFrame({"tx": [3.0, 5.0, 2.0, 4.0], "tn": [10.0, 10.0, 10.0, 10.0]}, index=[1, 2, 3, 4])}
    sxn = {"T1": pd.DataFrame({"sx": [23.0, 9.0, 12.0, 10.0], "sn": [60.0, 40.0, 25.0, 20.0]}, index=[1, 2, 3, 9])}
    allp, kept = tgr.build_pairs(tracked, sxn, ["T1"], subtract=True)
    st = dict(zip(allp.player, allp.status))
    assert st[1] == "ok" and st[2] == "ok"  # player 2: sx 9 >= 5 and sn 40 >= 10, other n = 30
    assert st[3] == "other_n_lt_20"  # other n = 15
    assert st[4] == "no_season_row"
    k1 = kept[kept.player == 1].iloc[0]
    assert abs(k1.tgt - (23 - 3) / (60 - 10)) < 1e-12


def test_inconsistent_pair_dropped():
    tracked = {"T1": pd.DataFrame({"tx": [8.0], "tn": [10.0]}, index=[1])}
    sxn = {"T1": pd.DataFrame({"sx": [5.0], "sn": [100.0]}, index=[1])}
    allp, kept = tgr.build_pairs(tracked, sxn, ["T1"], subtract=True)
    assert allp.status.iloc[0] == "inconsistent" and kept.empty


# --- the gate can fail: break the shrink formula and the shrink-wins case stops winning ---------------------------
# The formula lives in src/two_game_scouting/shrinkage.py (`blend`; the script's `shrink` is the same function), and
# add_losses there calls it, so the break is planted in that module.
def test_gate_fails_if_shrink_formula_is_broken(monkeypatch):
    monkeypatch.setattr(shrinkage, "blend", lambda x, n, m, league: (x - m * league) / (n + m))  # sign error
    scored, _ = shrink_wins_case()
    assert not (_d(scored) < -0.001)


def test_gate_fails_if_shrink_ignores_league(monkeypatch):
    monkeypatch.setattr(shrinkage, "blend", lambda x, n, m, league: x / (n + m))  # forgot the prior mean
    scored, _ = shrink_wins_case()
    assert not (_d(scored) < -0.001)


def test_raw_case_gate_fails_if_shrink_is_raw(monkeypatch):
    monkeypatch.setattr(shrinkage, "blend", lambda x, n, m, league: x / n)  # S == R
    scored, _ = raw_wins_case()
    assert not (_d(scored) > 0.001)


# --- the post hoc flag must not change the default run ------------------------------------------------------------
def test_posthoc_flag_leaves_default_output_unchanged():
    import subprocess

    import pytest

    if not tgr.DATA.exists():
        pytest.skip("source data not acquired")
    script = str(ROOT / "scripts" / "two_game_recovery.py")
    out = ROOT / "reports" / "two_game_recovery_output.txt"
    md = ROOT / "reports" / "two_game_recovery.md"

    def run(*flags):
        subprocess.run([sys.executable, "-I", script, *flags], check=True, capture_output=True, cwd=ROOT)

    run()
    base_out, base_md = out.read_bytes(), md.read_bytes()
    run("--posthoc")
    assert out.read_bytes() == base_out, "--posthoc must not touch the default output file"
    ph_md = md.read_bytes()
    assert ph_md.startswith(base_md.rstrip(b"\n")) and tgr.POSTHOC_MARK.encode() in ph_md
    run()
    assert out.read_bytes() == base_out, "default output differs after a post hoc run"
    assert md.read_bytes() == ph_md, "a default rerun must keep the appended post hoc section"
    run("--posthoc")
    assert md.read_bytes() == ph_md, "the post hoc section must regenerate identically"


# --- the config block: defaults are the registered ACB run; the command line can point it elsewhere ---------------
def test_configure_defaults_and_overrides(monkeypatch, tmp_path):
    import pytest

    for k in ("DATA", "SEASON_DIR", "SEASON_FILE", "TEAMS", "TIE_TEAM"):
        monkeypatch.setattr(tgr, k, getattr(tgr, k))  # restored after the test
    a = tgr.configure([])
    assert not a.posthoc
    assert tgr.SEASON_DIR / tgr.SEASON_FILE.format(name="shots") == (
        tgr.SOURCE_DIR / "data" / "aggregates" / "acb_shotsaggregates_20252026.csv")
    assert tgr.TEAMS == {"Breogan": 1322, "Zaragoza": 1331, "Dreamland": 1328} and tgr.TIE_TEAM == "Dreamland"
    a = tgr.configure(["--posthoc", "--data-dir", str(tmp_path), "--season-file", "x_{name}.csv", "--teams", "A=1,B=2"])
    assert a.posthoc and tgr.DATA == tmp_path and tgr.SEASON_DIR == tmp_path / "aggregates"
    assert tgr.SEASON_FILE.format(name="picks") == "x_picks.csv"
    assert tgr.TEAMS == {"A": 1, "B": 2} and tgr.TIE_TEAM == "B"
    tgr.configure(["--season-dir", str(tmp_path / "s"), "--teams", "A=1,B=2", "--tie-team", "A"])
    assert tgr.SEASON_DIR == tmp_path / "s" and tgr.TIE_TEAM == "A"
    with pytest.raises(SystemExit):
        tgr.configure(["--teams", "A=1,B=2", "--tie-team", "Dreamland"])
