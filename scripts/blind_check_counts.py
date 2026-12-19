"""Counts behind the 2026-12-05 blind-check framing fixes (POST HOC, descriptive; nothing here changes the registered
result). Reuses the study's own loaders, pair rules, estimates and player bootstrap from scripts/two_game_recovery.py.

1. How many tracked games each rostered player appears in, and how the study's kept pairs and bootstrap players split
   by that (one game or two).
2. The pairs dropped because a tracked count exceeds the season count ("inconsistent"), registered and post hoc.
3. D on pairs with 10 or more tracked actions: as registered (all picks) and with the direct-picks handler rate.

Run from the repo root: .venv/bin/python -I scripts/blind_check_counts.py  ->  reports/blind_check_counts_output.txt
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import two_game_recovery as G  # noqa: E402

OUT = ROOT / "reports" / "blind_check_counts_output.txt"
PRIMARY = ["T1", "T2", "T3", "T4", "T5", "T6"]
DIRECT = ["T1", "T2", "T3", "T4", "T5", "T6d"]


def main() -> None:
    lines: list[str] = []
    pr = lines.append
    t, roster, games, amap = G.load_games()
    season, _ = G.load_season(amap)
    tracked = G.tracked_counts(t, amap)
    sxn = G.season_xn(season)
    roster_players = set(roster.player)

    # the direct-picks handler rate, built exactly as in the post hoc run
    pk = t["picks"].dropna(subset=["player"])
    hand_d = pk[pk.direct].groupby("player").size()
    tracked["T6d"] = pd.DataFrame({"tx": hand_d.reindex(tracked["T6"].index).fillna(0.0), "tn": tracked["T6"].tn}).astype(float)
    sxn["T6d"] = sxn["T6"]

    pr("BLIND-CHECK COUNTS (post hoc, descriptive; registered result unchanged)")
    ng = roster.drop_duplicates(["gameId", "player"]).groupby("player").gameId.nunique()
    pr(f"\n== 1. TRACKED GAMES PER ROSTERED PLAYER ==\nrostered players {len(ng)}; by games: "
       + ", ".join(f"{k} game(s) {v}" for k, v in ng.value_counts().sort_index().items()))

    league, m, _ = G.league_and_m(sxn, roster_players, DIRECT + ["T6"])
    for name, metrics in (("registered", PRIMARY), ("direct picks (post hoc)", DIRECT)):
        allp, kept = G.build_pairs(tracked, sxn, metrics, subtract=True)
        kept = kept.assign(games=kept.player.map(ng))
        assert kept.games.notna().all()
        players = kept.drop_duplicates("player")
        pr(f"\n== 1. KEPT PAIRS BY THE PLAYER'S TRACKED GAMES ({name}) ==")
        pr(f"kept pairs {len(kept)}: one game {int((kept.games == 1).sum())} ({(kept.games == 1).mean():.1%}), "
           f"two games {int((kept.games == 2).sum())}; more than two {int((kept.games > 2).sum())}")
        pr(f"players {len(players)}: one game {int((players.games == 1).sum())} ({(players.games == 1).mean():.1%}), "
           f"two games {int((players.games == 2).sum())}")
        bad = allp[allp.status == "inconsistent"]
        pr(f"== 2. PAIRS DROPPED, TRACKED COUNT ABOVE THE SEASON COUNT ({name}) ==")
        pr(f"{len(bad)} pairs: " + ", ".join(f"{k} {v}" for k, v in bad.metric.value_counts().sort_index().items()))

        scored = G.add_losses(kept, m, league)
        s10 = scored[scored.tn >= 10]
        k10 = [x for x in metrics if (s10.metric == x).any()]
        r = G.primary_summary(s10, k10)
        per = {x: int((s10.metric == x).sum()) for x in k10}
        pr(f"== 3. PAIRS WITH 10 OR MORE TRACKED ACTIONS ({name}) ==")
        pr(f"pairs {len(s10)} {per}; players {r['players']}")
        pr(f"D = {r['D']:.6f}; 95% CI [{r['lo']:.6f}, {r['hi']:.6f}] (player bootstrap, seed {G.SEED}, {G.NBOOT} resamples)")

    OUT.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
