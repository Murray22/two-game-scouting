"""SYNTHETIC example data for the two-game blend. Made-up players and numbers; nothing here is real.

Writes synthetic_season_totals.csv (330 players' season totals) and synthetic_tracked.csv (30 of them, two tracked
games each). Every player's true rate is drawn from Beta(14, 26): league rate 0.35, prior strength m = 14 + 26 = 40.
Season x of n and tracked x of n are binomial draws at that rate. The tracked players also appear in the season file,
as they would in a real league; the blend leaves them out of the prior pool.

    python examples/make_synthetic.py      # rewrites the two CSVs (seeded: same bytes every time)
    two-game-blend examples/synthetic_season_totals.csv examples/synthetic_tracked.csv
"""
from pathlib import Path

import numpy as np
import pandas as pd

TRUE_A, TRUE_B = 14, 26  # true m = 40, true league rate 0.35
HERE = Path(__file__).resolve().parent


def make(seed=7, n_season=330, n_tracked=30):
    rng = np.random.default_rng(seed)
    players = [f"SYNTHETIC-{i:03d}" for i in range(1, n_season + 1)]
    p = rng.beta(TRUE_A, TRUE_B, n_season)
    n = rng.integers(10, 400, n_season)
    season = pd.DataFrame({"player": players, "x": rng.binomial(n, p), "n": n})
    tn = rng.integers(2, 30, n_tracked)  # two games' worth of trials
    tracked = pd.DataFrame({"player": players[:n_tracked], "x": rng.binomial(tn, p[:n_tracked]), "n": tn})
    return season, tracked


if __name__ == "__main__":
    season, tracked = make()
    season.to_csv(HERE / "synthetic_season_totals.csv", index=False)
    tracked.to_csv(HERE / "synthetic_tracked.csv", index=False)
    print(f"wrote {HERE / 'synthetic_season_totals.csv'} and {HERE / 'synthetic_tracked.csv'} (SYNTHETIC data)")
