#!/usr/bin/env python3
"""Two POST HOC checks on the two-game recovery study (2026-12-11, after the results; judge-round notes).

A. How precise is m? Bootstrap the untracked season pool (players resampled with replacement, 2,000 draws): refit the
   league average L and the prior strength m in each draw exactly as the study does (league_and_m), and report the
   95% percentile interval of m per tendency. Also counts tracked players whose two-game n reaches the interval's low
   end, which bears on "nobody gets that in two games".
B. Fouled misses. SkillCorner's KNOWN_ISSUES.md ("Shot attempts convention"): the tracked shots table includes
   attempts where the shooter was fouled and missed; season attempts follow the box score and leave them out. The
   registered T1 counts them. Here T1's tracked side drops shots with fouled == True and outcome == False, and the
   three estimates are rescored on T1 alone with the study's own m, L, sample rules and player bootstrap.

Both checks call the league-agnostic functions in src/two_game_scouting/shrinkage.py (bootstrap_m_draws, the draws behind
bootstrap_m; evaluate_recovery) with the study's loaders, rules, seed and draw count.

Run: .venv/bin/python -I verify/two_game_m_intervals_and_fouled.py  (writes reports/two_game_m_intervals_and_fouled_output.txt)
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import two_game_recovery as g  # noqa: E402
from two_game_scouting.shrinkage import bootstrap_m_draws, evaluate_recovery  # noqa: E402

lines = []


def P(s=""):
    print(s, flush=True)
    lines.append(s)


t, roster, games, amap = g.load_games()
season, _ = g.load_season(amap)
tracked = g.tracked_counts(t, amap)
sxn = g.season_xn(season)
roster_players = set(roster.player)
league, m, det = g.league_and_m(sxn, roster_players, g.METRICS)

P("POST HOC checks (not pre-registered), written 2026-12-11 after the results")
P(f"seed {g.SEED}, bootstrap draws {g.NBOOT}")

# ---------------------------------------------------------------- A. m intervals
P("\n== A. BOOTSTRAP INTERVAL ON m (untracked pool resampled by player; L and m refit per draw) ==")
rng = np.random.default_rng(g.SEED)  # one generator shared across the six tendencies, in order
for tid in g.METRICS:
    se = sxn[tid]
    pool = se[~se.index.isin(roster_players)]
    ms, nosig = bootstrap_m_draws(pool.sx, pool.sn, min_n=g.MIN_PRIOR_N, nboot=g.NBOOT, seed=rng)
    lo, hi = np.percentile(ms, [2.5, 97.5])
    tn = tracked[tid].tn
    tn = tn[tn >= 1]
    P(f"{tid} {g.NAMES[tid]}: m {m[tid]:.1f}, 95% interval [{lo:.1f}, {hi:.1f}] (draws with no between-player signal, "
      f"m set to {g.M_NO_SIGNAL:.0f}: {nosig}); fit players {det[tid]['fit_players']}; "
      f"tracked players {len(tn)}, max tracked n {int(tn.max())}, with n >= interval low end {int((tn >= lo).sum())}, "
      f"with n >= m {int((tn >= m[tid]).sum())}")

# ---------------------------------------------------------------- B. fouled misses
P("\n== B. T1 WITHOUT FOULED MISSES (tracked side only; season side, m, L and rules as registered) ==")
sh = t["shots"].dropna(subset=["player"])
fm = sh.fouled.astype(bool) & ~sh.outcome.astype(bool)
P(f"tracked shots {len(sh)}; fouled {int(sh.fouled.sum())}; fouled and missed (dropped here) {int(fm.sum())} "
  f"({int((fm & sh.three.astype(bool)).sum())} of them threes)")
keep = sh[~fm]
tr = dict(tracked)
tr["T1nf"] = pd.DataFrame({"tx": keep.groupby("player").three.sum(), "tn": keep.groupby("player").size()}).astype(float)
sx2 = dict(sxn)
sx2["T1nf"] = sxn["T1"]
m2, L2 = dict(m), dict(league)
m2["T1nf"], L2["T1nf"] = m["T1"], league["T1"]
for lab, tid in [("registered T1", "T1"), ("T1, fouled misses dropped", "T1nf")]:
    _, kept = g.build_pairs(tr, sx2, [tid], subtract=True)
    ev = evaluate_recovery(kept, m2, L2, seed=g.SEED, nboot=g.NBOOT)
    row = ev["mse"].loc[tid]
    R, Lm, Sm = row.R, row.L, row.S
    ci = {k: (row[k + "_lo"], row[k + "_hi"]) for k in "RLS"}
    best = min(R, Lm)
    P(f"{lab}: kept pairs {ev['mse'].kept.sum()}; MSE R {R:.5f} [{ci['R'][0]:.5f}, {ci['R'][1]:.5f}], L {Lm:.5f} "
      f"[{ci['L'][0]:.5f}, {ci['L'][1]:.5f}], S {Sm:.5f} [{ci['S'][0]:.5f}, {ci['S'][1]:.5f}]; S as share of the "
      f"better baseline ({'R' if R < Lm else 'L'}) {Sm / best:.3f}; D (S minus the better baseline, the study's "
      f"statistic) {ev['D']:.5f} [{ev['lo']:.5f}, {ev['hi']:.5f}]")

out = ROOT / "reports" / "two_game_m_intervals_and_fouled_output.txt"
out.write_text("\n".join(lines) + "\n")
print("wrote", out)
