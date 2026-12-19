#!/usr/bin/env python3
"""Pooled handler-pick rates behind the spec-flaw note in TWO_GAME_RECOVERY_SCOPE.md (written after run 5bfb769).

The note says the tracked T6 numerator (every pick) runs near double the season file's `handler_total_picks` (direct picks
only). Its pooled rates (season 0.0971, tracked 0.1877 with all picks, 0.1017 direct, 0.0952 direct and not a handoff pick)
were computed by hand when the flaw was found; this script recomputes them so the README and the video cite a committed
output. Descriptive only, after the run; not part of the registered analysis.

Pool: players with tracked offensive possessions (any of the 10 games) and a season picks row. Tracked rate = their summed
handler picks / their summed tracked offensive possessions. Season rate = their summed season `handler_total_picks` /
summed `possessions_played`. Loaders, alias mapping and season-row rules are scripts/two_game_recovery.py's own.

Run from the repo root: .venv/bin/python -I scripts/t6_pooled_rates.py
Writes reports/t6_pooled_rates_output.txt.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import two_game_recovery as tgr  # noqa: E402

OUT = ROOT / "reports" / "t6_pooled_rates_output.txt"


def pooled(t: dict, amap: dict, season: dict) -> dict:
    tracked = tgr.tracked_counts(t, amap)
    t6 = tracked["T6"]
    sp = season["picks"]
    pool = t6.index[(t6.tn > 0) & t6.index.isin(sp.index)]
    pk = t["picks"].dropna(subset=["player"])
    poss = t6.tn.loc[pool].sum()

    def rate(df) -> float:
        return float(df.groupby("player").size().reindex(pool).fillna(0).sum() / poss)

    games = t["possessions"].gameId.nunique()
    return {
        "players": int(len(pool)),
        "tracked_possessions": int(poss),
        "season_picks": int(sp.handler_total_picks.loc[pool].sum()),
        "season_possessions": int(sp.possessions_played.loc[pool].sum()),
        "season": float(sp.handler_total_picks.loc[pool].sum() / sp.possessions_played.loc[pool].sum()),
        "tracked_all": rate(pk),
        "tracked_direct": rate(pk[pk.direct]),
        "tracked_direct_not_handoff": rate(pk[pk.direct & ~pk.handoffPick.astype(bool)]),
        "games": int(games),
    }


def main() -> int:
    t, _roster, _games, amap = tgr.load_games()
    season, _ = tgr.load_season(amap)
    r = pooled(t, amap, season)
    lines = [
        "t6_pooled_rates output (descriptive, after the run; see the spec-flaw note in TWO_GAME_RECOVERY_SCOPE.md)",
        f"pool: {r['players']} players with tracked offensive possessions and a season picks row; tracked games {r['games']}",
        f"season: {r['season_picks']} handler picks / {r['season_possessions']} possessions played = {r['season']:.4f} per possession",
        f"tracked, all picks: {r['tracked_all']:.4f} per possession ({r['tracked_possessions']} tracked possessions)",
        f"tracked, direct picks: {r['tracked_direct']:.4f} per possession",
        f"tracked, direct and not a handoff pick: {r['tracked_direct_not_handoff']:.4f} per possession",
        f"ratio tracked all / season: {r['tracked_all'] / r['season']:.2f}",
    ]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
