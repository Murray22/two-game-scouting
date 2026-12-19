"""PROBE 05: event tables: counts per game, shots schema fill rates/ranges, id linkage."""
import json, numpy as np
from pathlib import Path
import pandas as pd
R = Path.home()/"projects/analytics-cup-basketball/data/raw/source/data/matches"
GAMES = ["114243","114234","114169","114099","114086","178442","179612","184439","188630","191313"]
counts = {}; shots = []
for g in GAMES:
    ev = json.load(open(R/g/f"{g}_dynamic_events.json"))
    counts[g] = {k: len(v) for k, v in ev.items()}
    s = pd.DataFrame(ev["shots"]); s["gid"] = g; shots.append(s)
cdf = pd.DataFrame(counts).T
print(cdf.to_string()); print("TOTAL\n", cdf.sum().to_string())
S = pd.concat(shots, ignore_index=True)
print("\nSHOTS rows", len(S), "cols", list(S.columns))
print("\nfill rate (non-null):"); print((S.notna().mean()).round(3).to_string())
for c in ["three", "outcome", "fouled", "assisted", "assistOpp", "blocked", "catchAndShoot", "createdFromPaint", "contested"]:
    print(c, S[c].value_counts(dropna=False).to_dict())
for c in ["shotType", "complexShotType", "contestLevel", "region"]:
    print(c, S[c].value_counts(dropna=False).to_dict())
print(S[["distance", "closestDefDist", "shotQuality", "releaseTime", "dribblesBefore", "shotClock"]].describe().round(2).to_string())
print("shooters:", S.shooterId.nunique(), "closest defenders:", S.closestDefId.nunique())
per = S.groupby(["gid", "shooterId"]).size()
print("shots per shooter-game: ", per.describe().round(2).to_dict())
tot = S.groupby("shooterId").size().sort_values(ascending=False)
print("shots per shooter across 10 games: ", tot.describe().round(2).to_dict()); print("n shooters >=20 shots:", int((tot >= 20).sum()), ">=30:", int((tot >= 30).sum()), ">=10", int((tot>=10).sum()))
print("FG% overall", S.outcome.mean().round(3), "3pt rate", S.three.mean().round(3), "3PT% ", S[S.three].outcome.mean().round(3), "2PT% ", S[~S.three].outcome.mean().round(3))
print("shotQuality by outcome:", S.groupby("outcome").shotQuality.mean().round(2).to_dict())
S.to_pickle(Path.home()/".cache/basketball-fresh-eyes/shots.pkl")
