"""PROBE 12: assigned matchup defender (matchups table, interval containing release frame) vs nearest defender at release; share of shots with an assignment."""
import json, numpy as np, pandas as pd
from pathlib import Path
SRC = Path.home()/"projects/analytics-cup-basketball/data/raw/source/data/matches"
GAMES = ["114243","114234","114169","114099","114086","178442","179612","184439","188630","191313"]
S = pd.read_pickle(Path.home()/".cache/basketball-fresh-eyes/shots.pkl")
R = pd.read_pickle(Path.home()/".cache/basketball-fresh-eyes/shot_link.pkl")[["id","trk_closest_dist"]]
res = []; qual = []
for g in GAMES:
    ev = json.load(open(SRC/g/f"{g}_dynamic_events.json")); M = pd.DataFrame(ev["matchups"]); C = pd.DataFrame(ev["chances"])
    qual.append(C[["id","qualityIndex","usable"]])
    for _, s in S[S.gid == g].iterrows():
        m = M[(M.chanceId == s.chanceId) & (M.offPlayerId == s.shooterId) & (M.startFrame <= s.startFrame) & (M.endFrame >= s.startFrame)]
        res.append(dict(id=s.id, has_assign=len(m) > 0, assigned=int(m.defPlayerId.iloc[0]) if len(m) else np.nan, closest=s.closestDefId))
D = pd.DataFrame(res).merge(R, on="id")
D["closest"] = pd.to_numeric(D.closest, errors="coerce"); ok = D[D.has_assign & D.closest.notna()]
print("shots with an assigned-matchup interval covering release:", round(D.has_assign.mean(), 3), "| among those, assigned defender == nearest defender:", round((ok.assigned == ok.closest).mean(), 3), " n=", len(ok))
Q = pd.concat(qual); print("chance qualityIndex distribution:", Q.qualityIndex.value_counts().sort_index().to_dict(), "| usable (>=3) share:", round(Q.usable.mean(), 3))
sc = S.merge(Q.rename(columns={"id": "chanceId"}), on="chanceId", how="left")
print("shots in chances with qualityIndex<3 (flagged not usable by vendor):", int((sc.qualityIndex < 3).sum()), "of", len(sc), "; their share of FG-made:", round(sc[sc.qualityIndex < 3].outcome.mean(), 3))
