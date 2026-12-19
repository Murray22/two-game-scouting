"""two_game_scouting: blend a player's rate from a few tracked games with the league average.

blend = (x + m * L) / (n + m): x of n tracked trials, league rate L, prior strength m fitted (beta-binomial, method of
moments) on season totals of players outside the tracked games. Pure numpy/pandas; importing reads no data.

  shrinkage  league_rate, fit_prior_strength, blend (= shrink), own_weight, bootstrap_m, bootstrap_m_draws,
             evaluate_recovery, add_losses, d_from_mse, bootstrap_mse, recovery_summary
  cli        scout(season_df, tracked_df) and the `two-game-blend` command (python -m two_game_scouting)
"""
from .cli import scout
from .shrinkage import (M_NO_SIGNAL, add_losses, blend, bootstrap_m, bootstrap_m_draws, bootstrap_mse, d_from_mse,
                        evaluate_recovery, fit_prior_strength, league_rate, own_weight, recovery_summary, shrink)

__version__ = "0.2.0"

__all__ = ["league_rate", "fit_prior_strength", "blend", "shrink", "own_weight", "bootstrap_m", "bootstrap_m_draws",
           "evaluate_recovery", "add_losses", "d_from_mse", "bootstrap_mse", "recovery_summary", "scout",
           "M_NO_SIGNAL"]
