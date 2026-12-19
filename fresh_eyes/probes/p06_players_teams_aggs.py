"""PROBE 06: player/team overlap across the 10 games; season aggregate coverage and sample sizes."""
import json, numpy as np, pandas as pd
from pathlib import Path
from collections import Counter, defaultdict
SRC = Path.home()/"projects/analytics-cup-basketball/data/raw/source"
GAMES = ["114243","114234","114169","114099","114086","178442","179612","184439","188630","191313"]
team_games = defaultdict(list); player_games = defaultdict(set); roster = {}
for g in GAMES:
    gd = json.load(open(SRC/f"data/matches/{g}/{g}_game_data.json"))
    for side in ("homeTeam", "awayTeam"):
        t = gd[side]; team_games[t["teamName"]].append(g)
        for p in t["players"]: player_games[p["playerId"]].add(g); roster[p["playerId"]] = (p["firstName"] + " " + p["lastName"], t["teamName"])
print("teams", len(team_games), "games per team:", dict(Counter(len(v) for v in team_games.values())), {k: len(v) for k, v in team_games.items() if len(v) > 1})
print("rostered players", len(player_games), "appearing in 1 game:", sum(len(v) == 1 for v in player_games.values()), "in 2:", sum(len(v) == 2 for v in player_games.values()))
print("roster size per team-game:", Counter(len(json.load(open(SRC/f"data/matches/{g}/{g}_game_data.json"))["homeTeam"]["players"]) for g in GAMES))
# tracked minutes per player (chance_players: on-court chance participation) and chances/possessions per player
mins = defaultdict(float); n_chance = Counter()
for g in GAMES:
    ev = json.load(open(SRC/f"data/matches/{g}/{g}_dynamic_events.json"))
    ch = {c["id"]: c for c in ev["chances"]}
    for cp in ev["chance_players"]:
        c = ch.get(cp["chanceId"]); 
        if c is None: continue
        dur = max(0.0, (c["endWallClock"] - c["startWallClock"]) / 1000.0)
        mins[(g, cp["playerId"])] += dur / 60.0; n_chance[(g, cp["playerId"])] += 1
m = pd.Series(mins)
print("on-court minutes (sum of chance durations, wall-clock) per player-game: n", len(m), m.describe().round(1).to_dict())
pm = m.groupby(level=1).sum(); print("per player across games: n", len(pm), "min>=20:", int((pm >= 20).sum()), "min>=30:", int((pm >= 30).sum()))
# aggregates
A = Path(SRC)/"data/aggregates"
sh = pd.read_csv(A/"acb_shotsaggregates_20252026.csv"); dr = pd.read_csv(A/"acb_drivesaggregates_20252026.csv"); pk = pd.read_csv(A/"acb_picksaggregates_20252026.csv")
for nm, d in (("shots", sh), ("drives", dr), ("picks", pk)):
    print(nm, d.shape, "distinct players", d.player_id.nunique(), "teams", d[d.team_name != "total"].team_id.nunique(), "total rows", int((d.team_name == "total").sum()))
pt = sh[sh.team_name != "total"]
print("games_played: max", pt.games_played.max(), "median", pt.games_played.median(), " teams' max games_played:", pt.groupby("team_name").games_played.max().describe().round(1).to_dict())
print("shots aggregate attempts per player-row: ", pt.attempts.describe().round(1).to_dict())
print("rows with attempts>=100:", int((pt.attempts >= 100).sum()), ">=300:", int((pt.attempts >= 300).sum()), ">=500:", int((pt.attempts >= 500).sum()), " sum attempts", int(pt.attempts.sum()))
print("shots agg columns:", len(sh.columns)); print([c for c in sh.columns if 'quality' in c.lower() or 'xp' in c.lower() or 'expected' in c.lower()])
print("distinct sets in aggregates cols w/ 'def' :", [c for c in sh.columns if 'def' in c.lower()][:10])
# sample games' shots vs aggregate: a check of the "strict subset" claim for 1 player
S = pd.read_pickle(Path.home()/".cache/basketball-fresh-eyes/shots.pkl")
x = S.groupby("shooterId").size().rename("ev").to_frame().join(pt.groupby("player_id").attempts.sum().rename("agg"), how="left")
print("players in events with no aggregates row:", int(x["agg"].isna().sum()), "; events>agg count (should be rare, fouled shots excluded in agg):", int((x["ev"] > x["agg"]).sum()), "of", len(x))
print("share of a player's season attempts that the 10 games cover: mean", (x["ev"] / x["agg"]).mean().round(3), "median", (x["ev"]/x["agg"]).median().round(3))
print("implied games in aggregates: sum over teams of max games_played / 2 =", pt.groupby("team_name").games_played.max().sum()/2)
