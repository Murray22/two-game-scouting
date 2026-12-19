"""TWO_GAME_RECOVERY: pre-registered run of TWO_GAME_RECOVERY_SCOPE.md (commit 624d54c).

Run from the repo root:  .venv/bin/python -I scripts/two_game_recovery.py
Writes all stdout to reports/two_game_recovery_output.txt, the report to reports/two_game_recovery.md (every number in
it is formatted from the same run), figures/fig_recovery.png and outputs/two_game_recovery_m.json.
Reads only data/raw/source/data (matches, game_data, aggregates, player_id_aliases.csv). No tracking, no other data.
The ACB file names and the three teams sit in one config block below (command-line overrides: --data-dir, --season-dir,
--season-file, --teams, --tie-team). The blend itself is league-agnostic and lives in src/two_game_scouting/shrinkage.py.
"""
from __future__ import annotations

import argparse
import glob
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from basketball_shot_trace.config import SOURCE_DIR  # noqa: E402
from two_game_scouting.shrinkage import (  # noqa: E402,F401  (re-exported for verify/ and scripts/ importers)
    DEFAULT_NBOOT, DEFAULT_SEED, M_NO_SIGNAL, add_losses, bootstrap_mse, d_from_mse, fit_prior_strength, league_rate,
    recovery_summary, shrink)

SEED, NBOOT = DEFAULT_SEED, DEFAULT_NBOOT  # 20261118, 2000
MIN_OTHER_N = 20  # other-games trials needed to enter the primary sample
MIN_PRIOR_N = 20  # season n needed to enter the beta-binomial fit
METRICS = ["T1", "T2", "T3", "T4", "T5", "T6"]
NAMES = {
    "T1": "Three-point share of attempts",
    "T2": "Drives to the left",
    "T3": "Drive ends in a kick-out",
    "T4": "Drive ends in a shot at the rim",
    "T5": "Drive comes off a pick",
    "T6": "Pick-and-roll handler rate (per possession)",
}

# ----------------------------------------------------------------------------------------------------------------
# study config: the ACB 2025-26 files and the three tracked teams. Everything league-specific is here; the defaults are
# the registered run. Override on the command line (--data-dir, --season-dir, --season-file, --teams, --tie-team).
# ----------------------------------------------------------------------------------------------------------------
DATA = SOURCE_DIR / "data"  # matches/<game>/*_dynamic_events.json, *_game_data.json, player_id_aliases.csv
SEASON_DIR = DATA / "aggregates"  # season totals, one CSV per table
SEASON_FILE = "acb_{name}aggregates_20252026.csv"  # {name} is shots, drives or picks
TEAMS = {"Breogan": 1322, "Zaragoza": 1331, "Dreamland": 1328}  # team choice candidates: name -> teamId
TIE_TEAM = "Dreamland"  # the registered tie-break


def configure(argv=None):
    """Parse the command line and set the config block above. Returns the parsed arguments."""
    global DATA, SEASON_DIR, SEASON_FILE, TEAMS, TIE_TEAM
    ap = argparse.ArgumentParser(description="TWO_GAME_RECOVERY (registered run; --posthoc for the post hoc T6 check)")
    ap.add_argument("--posthoc", action="store_true", help="post hoc: T6 with direct picks only")
    ap.add_argument("--data-dir", type=Path, help=f"source data folder (default {DATA})")
    ap.add_argument("--season-dir", type=Path, help="folder with the season-totals CSVs (default <data-dir>/aggregates)")
    ap.add_argument("--season-file", default=SEASON_FILE, help=f"season file name pattern (default {SEASON_FILE})")
    ap.add_argument("--teams", help="team choice candidates as NAME=TEAMID,... (default "
                    + ",".join(f"{k}={v}" for k, v in TEAMS.items()) + ")")
    ap.add_argument("--tie-team", help=f"team that wins a tie (default {TIE_TEAM}; must be one of --teams)")
    a = ap.parse_args(argv)
    if a.data_dir is not None:
        DATA = a.data_dir
        SEASON_DIR = DATA / "aggregates"
    if a.season_dir is not None:
        SEASON_DIR = a.season_dir
    SEASON_FILE = a.season_file
    if a.teams:
        TEAMS = {k.strip(): int(v) for k, v in (kv.split("=") for kv in a.teams.split(","))}
        TIE_TEAM = list(TEAMS)[-1]
    if a.tie_team:
        TIE_TEAM = a.tie_team
    if TIE_TEAM not in TEAMS:
        ap.error(f"--tie-team {TIE_TEAM} is not one of {list(TEAMS)}")
    return a


# ----------------------------------------------------------------------------------------------------------------
# estimators: league-agnostic, in src/two_game_scouting/shrinkage.py (tested in tests/test_shrinkage.py and
# tests/test_two_game_recovery.py). Imported above under the names this script and verify/ use: shrink,
# fit_prior_strength, add_losses, d_from_mse, bootstrap_mse, primary_summary (= recovery_summary).
# ----------------------------------------------------------------------------------------------------------------
primary_summary = recovery_summary


def d_point_only(scored: pd.DataFrame, metrics: list[str]):
    pt = np.array([[scored.loc[scored.metric == t, c].mean() for t in metrics] for c in ["seR", "seL", "seS"]])
    return float(d_from_mse(pt[0], pt[1], pt[2]))


# ----------------------------------------------------------------------------------------------------------------
# data
# ----------------------------------------------------------------------------------------------------------------
def load_aliases() -> dict:
    a = pd.read_csv(DATA / "player_id_aliases.csv")
    assert list(a.columns[:1]) == ["player_id"] and "canonical_player_id" in a.columns and a.player_id.is_unique
    return dict(zip(a.player_id.astype(int), a.canonical_player_id.astype(int)))


def load_games():
    """Tracked tables (canonical ids), rosters, game ids."""
    amap = load_aliases()
    can = lambda s: s.map(lambda v: amap.get(int(v), int(v)) if pd.notna(v) else np.nan)  # noqa: E731
    tabs = {k: [] for k in ["shots", "drives", "picks", "possessions"]}
    roster = []  # (game, team, canonical player)
    games = []
    for f in sorted(glob.glob(str(DATA / "matches" / "*" / "*_dynamic_events.json"))):
        gid = int(Path(f).parent.name)
        games.append(gid)
        b = json.loads(Path(f).read_text())
        for k in tabs:
            df = pd.DataFrame(b[k])
            df["gameId"] = gid
            tabs[k].append(df)
        gd = json.loads((Path(f).parent / f"{gid}_game_data.json").read_text())
        for side in ("homeTeam", "awayTeam"):
            for p in gd[side]["players"]:
                roster.append((gid, int(gd[side]["teamId"]), amap.get(int(p["playerId"]), int(p["playerId"]))))
    t = {k: pd.concat(v, ignore_index=True) for k, v in tabs.items()}
    t["shots"]["player"] = can(t["shots"].shooterId)
    t["drives"]["player"] = can(t["drives"].ballhandlerId)
    t["picks"]["player"] = can(t["picks"].ballhandlerId)
    roster = pd.DataFrame(roster, columns=["gameId", "teamId", "player"])
    return t, roster, games, amap


def load_season(amap: dict):
    """Per file: one row per canonical player. Total row if one exists, else the (alias-merged) sum of the rows."""
    spec = {
        "shots": ["attempts", "three_attempts"],
        "drives": ["total_drives", "direction_left_count", "direction_right_count", "end_type_kickout_count",
                   "end_type_shot_near_basket_count", "category_pick_count"],
        "picks": ["handler_total_picks", "possessions_played"],
    }
    out, info = {}, {}
    for name, cols in spec.items():
        d = pd.read_csv(SEASON_DIR / SEASON_FILE.format(name=name)).copy()
        missing = [c for c in cols if c not in d.columns]
        assert not missing, f"missing columns in {name}: {missing}"
        d = d.copy()
        d["player"] = d.player_id.astype(int).map(lambda v: amap.get(v, v))
        is_tot = d.team_name.eq("total")
        tot = d[is_tot].drop_duplicates("player")
        rest = d[~is_tot & ~d.player.isin(tot.player)]
        n_multi = int((rest.groupby("player").size() > 1).sum())
        merged = rest.groupby("player")[cols].sum().reset_index()
        merged_total = tot[["player"] + cols]
        out[name] = pd.concat([merged_total, merged], ignore_index=True).set_index("player")
        assert out[name].index.is_unique
        info[name] = {"rows": len(d), "players": int(out[name].shape[0]), "players_with_total_row": int(len(tot)),
                      "players_alias_merged": n_multi}
    return out, info


def tracked_counts(t, amap) -> dict:
    """Per metric: DataFrame indexed by canonical player with tx, tn (tracked over all 10 games)."""
    res = {}
    sh = t["shots"].dropna(subset=["player"])
    res["T1"] = pd.DataFrame({"tx": sh.groupby("player").three.sum(), "tn": sh.groupby("player").size()})
    dr = t["drives"].dropna(subset=["player"])
    lr = dr[dr.direction.isin(["left", "right"])]
    res["T2"] = pd.DataFrame({"tx": lr.groupby("player").direction.apply(lambda s: (s == "left").sum()),
                              "tn": lr.groupby("player").size()})
    for tid, col, val in [("T3", "endType", "kickout"), ("T4", "endType", "shotNearBasket"), ("T5", "category", "pick")]:
        res[tid] = pd.DataFrame({"tx": dr.groupby("player")[col].apply(lambda s, v=val: (s == v).sum()),
                                 "tn": dr.groupby("player").size()})
    pk = t["picks"].dropna(subset=["player"])
    ps = t["possessions"]
    rows = [(amap.get(int(p), int(p)), 1) for lst in ps.offPlayerIds for p in lst]
    poss = pd.DataFrame(rows, columns=["player", "n"]).groupby("player").n.sum()
    hand = pk.groupby("player").size()
    res["T6"] = pd.DataFrame({"tx": hand.reindex(poss.index).fillna(0), "tn": poss})
    # handlers with picks but no possession credit would be dropped by the reindex above: count them
    res["T6_handlers_without_possessions"] = int((~hand.index.isin(poss.index)).sum())
    return {k: (v.astype(float) if isinstance(v, pd.DataFrame) else v) for k, v in res.items()}


def season_xn(season: dict) -> dict:
    s, d, p = season["shots"], season["drives"], season["picks"]
    return {
        "T1": pd.DataFrame({"sx": s.three_attempts, "sn": s.attempts}),
        "T2": pd.DataFrame({"sx": d.direction_left_count, "sn": d.direction_left_count + d.direction_right_count}),
        "T3": pd.DataFrame({"sx": d.end_type_kickout_count, "sn": d.total_drives}),
        "T4": pd.DataFrame({"sx": d.end_type_shot_near_basket_count, "sn": d.total_drives}),
        "T5": pd.DataFrame({"sx": d.category_pick_count, "sn": d.total_drives}),
        "T6": pd.DataFrame({"sx": p.handler_total_picks, "sn": p.possessions_played}),
    }.copy()


# ----------------------------------------------------------------------------------------------------------------
# analysis
# ----------------------------------------------------------------------------------------------------------------
def build_pairs(tracked: dict, sxn: dict, metrics: list[str], subtract: bool):
    """One row per (player, metric) with a tracked trial. Returns (all pairs with status, kept pairs)."""
    rows = []
    for t in metrics:
        tr = tracked[t]
        tr = tr[tr.tn >= 1]
        se = sxn[t]
        for p, r in tr.iterrows():
            if p not in se.index:
                rows.append((p, t, r.tx, r.tn, np.nan, np.nan, "no_season_row"))
                continue
            sx, sn = float(se.loc[p, "sx"]), float(se.loc[p, "sn"])
            consistent = sx >= r.tx and sn >= r.tn
            rows.append((p, t, r.tx, r.tn, sx, sn, "ok" if consistent else "inconsistent"))
    allp = pd.DataFrame(rows, columns=["player", "metric", "tx", "tn", "sx", "sn", "status"])
    if subtract:
        ox, on = allp.sx - allp.tx, allp.sn - allp.tn
        allp["on"] = on
        allp["tgt"] = ox / on
        small = (allp.status == "ok") & (on < MIN_OTHER_N)
        allp.loc[small, "status"] = "other_n_lt_20"
    else:
        allp["on"] = allp.sn
        allp["tgt"] = allp.sx / allp.sn
        small = (allp.status != "no_season_row") & (allp.sn < MIN_OTHER_N)
        allp.loc[small, "status"] = "season_n_lt_20"
        allp.loc[(allp.status != "no_season_row") & ~small, "status"] = "ok"
    kept = allp[allp.status == "ok"].copy()
    return allp, kept


def league_and_m(sxn: dict, roster_players: set, metrics: list[str]):
    league, m, detail = {}, {}, {}
    for t in metrics:
        se = sxn[t]
        pool = se[~se.index.isin(roster_players)]
        L = league_rate(pool.sx, pool.sn)
        fit = pool[pool.sn >= MIN_PRIOR_N]
        m_used, m_raw, vb = fit_prior_strength(fit.sx, fit.sn, L)
        league[t], m[t] = L, m_used
        detail[t] = {"L": L, "m": m_used, "m_raw": m_raw, "v_between": vb, "pool_players": int(len(pool)),
                     "fit_players": int(len(fit)), "pool_sum_n": float(pool.sn.sum())}
    return league, m, detail


def fmt(v, d=4):
    return "nan" if v is None or (isinstance(v, float) and np.isnan(v)) else f"{v:.{d}f}"


def main(argv=None):  # noqa: C901
    if configure(argv).posthoc:
        return posthoc_main()
    out_path = ROOT / "reports" / "two_game_recovery_output.txt"
    out_path.parent.mkdir(exist_ok=True)

    class Tee:
        def __init__(self, path):
            self.f = open(path, "w")
            self.o = sys.stdout

        def write(self, s):
            self.f.write(s)
            self.o.write(s)

        def flush(self):
            self.f.flush()
            self.o.flush()

    sys.stdout = Tee(out_path)
    print("TWO_GAME_RECOVERY output (spec TWO_GAME_RECOVERY_SCOPE.md @ 624d54c)")
    print(f"seed {SEED}, bootstrap resamples {NBOOT}")

    t, roster, games, amap = load_games()
    season, sinfo = load_season(amap)
    tracked = tracked_counts(t, amap)
    sxn = season_xn(season)
    roster_players = set(roster.player)
    event_players = set()
    for k in ("shots", "drives", "picks"):
        event_players |= set(t[k].player.dropna().astype(int))
    for lst in t["possessions"].offPlayerIds:
        event_players |= {amap.get(int(p), int(p)) for p in lst}
    print(f"\n== DATA ==\ntracked games: {len(games)}  ids: {games}")
    print(f"tracked tables: shots {len(t['shots'])}, drives {len(t['drives'])}, picks {len(t['picks'])}, "
          f"possessions {len(t['possessions'])}")
    print(f"rostered canonical players in any tracked game: {len(roster_players)}; players with an event: "
          f"{len(event_players)}; event players not rostered: {len(event_players - roster_players)}")
    for k, v in sinfo.items():
        print(f"season {k}: rows {v['rows']}, canonical players {v['players']}, players with a 'total' row "
              f"{v['players_with_total_row']}, players merged from several alias rows (no total) "
              f"{v['players_alias_merged']}")
    print(f"T6: handlers with tracked picks but no possession credit: {tracked['T6_handlers_without_possessions']}")

    # --- T6 inconsistency rule (decided by this count alone) ---
    t6 = tracked["T6"]
    t6 = t6[t6.tn >= 1]
    has_row = t6.index.isin(sxn["T6"].index)
    t6r = t6[has_row].join(sxn["T6"], how="left")
    t6_bad = (t6r.sx < t6r.tx) | (t6r.sn < t6r.tn)
    n_t6_players = int(len(t6r))
    n_t6_bad = int(t6_bad.sum())
    t6_frac = n_t6_bad / n_t6_players
    t6_frac_alt = (n_t6_bad + int((~has_row).sum())) / len(t6)
    drop_t6 = t6_frac > 0.20
    print("\n== T6 INCONSISTENCY RULE ==")
    print(f"players with tracked possessions: {len(t6)}; with a picks season row: {n_t6_players}; "
          f"no picks season row: {int((~has_row).sum())}")
    print(f"inconsistent (season picks < tracked picks or season possessions_played < tracked possessions): "
          f"{n_t6_bad} of {n_t6_players} = {t6_frac:.4f}")
    print(f"(same, counting players with no season row as inconsistent: {t6_frac_alt:.4f})")
    print(f"threshold 0.20 -> T6 {'DROPPED from the primary' if drop_t6 else 'kept in the primary'}")
    print(f"  of which season picks < tracked picks: {int((t6r.sx < t6r.tx).sum())}; season possessions_played < "
          f"tracked possessions: {int((t6r.sn < t6r.tn).sum())}")

    prim_metrics = [m_ for m_ in METRICS if not (m_ == "T6" and drop_t6)]

    # --- sample chain (all six, reported) ---
    allp, kept_all = build_pairs(tracked, sxn, METRICS, subtract=True)
    print("\n== SAMPLE CHAIN (primary definition: consistent, tracked n >= 1, other-games n >= 20) ==")
    chain_rows = []
    for tid in METRICS:
        a = allp[allp.metric == tid]
        row = {"metric": tid, "any": len(a), "no_row": int((a.status == "no_season_row").sum()),
               "inconsistent": int((a.status == "inconsistent").sum()),
               "small": int((a.status == "other_n_lt_20").sum()), "kept": int((a.status == "ok").sum())}
        chain_rows.append(row)
        print(f"{tid}: pairs with a tracked trial {row['any']}; no season row {row['no_row']}; inconsistent "
              f"{row['inconsistent']}; other-games n < 20 {row['small']}; kept {row['kept']}")
    chain = pd.DataFrame(chain_rows).set_index("metric")
    prim_kept_total = int(chain.loc[prim_metrics, "kept"].sum())
    n_metrics_20 = int((chain.loc[prim_metrics, "kept"] >= 20).sum())
    print(f"primary sample (metrics {prim_metrics}): kept pairs in total {prim_kept_total}; metrics with >= 20 kept "
          f"pairs {n_metrics_20}")
    print(f"(all six metrics: kept pairs in total {int(chain.kept.sum())}; metrics with >= 20 kept "
          f"{int((chain.kept >= 20).sum())})")

    stop = prim_kept_total < 100 or n_metrics_20 < 2
    print(f"stop rule (< 100 kept in total, or < 2 metrics with 20+ kept): {'FIRED' if stop else 'not fired'}")
    if stop:
        print("STOP: report the sample chain only.")
        sys.stdout.flush()
        raise SystemExit(0)
    zero_metrics = [m_ for m_ in prim_metrics if chain.loc[m_, "kept"] == 0]
    prim_metrics = [m_ for m_ in prim_metrics if m_ not in zero_metrics]
    if zero_metrics:
        print(f"metrics with zero kept pairs, left out of D: {zero_metrics}")

    # --- league and m ---
    league, m, det = league_and_m(sxn, roster_players, METRICS)
    print("\n== LEAGUE AVERAGE L_T AND PRIOR STRENGTH m_T (players in no tracked game, season totals) ==")
    for tid in METRICS:
        d = det[tid]
        print(f"{tid}: L = {fmt(d['L'])}; players in pool {d['pool_players']}, in the m fit (season n >= 20) "
              f"{d['fit_players']}; V_between = {fmt(d['v_between'], 6)}; raw m = {fmt(d['m_raw'], 3)}; "
              f"m_T used = {fmt(d['m'], 3)}")

    kept = kept_all[kept_all.metric.isin(prim_metrics)]
    scored = add_losses(kept, m, league)

    # --- primary ---
    P = primary_summary(scored, prim_metrics)
    print("\n== PRIMARY ==")
    print(f"metrics in D: {prim_metrics} (equal weight); players in the bootstrap: {P['players']}; "
          f"resamples with an empty metric: {P['n_boot_metric_empty']}")
    for i, tid in enumerate(prim_metrics):
        diff = P["point"][2][i] - min(P["point"][0][i], P["point"][1][i])
        print(f"{tid}: kept {int(P['counts'][i])}; MSE R {fmt(P['point'][0][i], 5)}, L {fmt(P['point'][1][i], 5)}, "
              f"S {fmt(P['point'][2][i], 5)}; S - min(R, L) = {fmt(diff, 5)}")
    detected = (P["lo"] > 0) or (P["hi"] < 0)
    print(f"D = {fmt(P['D'], 6)}; 95% percentile CI [{fmt(P['lo'], 6)}, {fmt(P['hi'], 6)}]; bootstrap SE "
          f"{fmt(P['se'], 6)}; MDE (2.8 x SE) = {fmt(P['mde'], 6)}")
    print(f"verdict: {'DETECTED (CI excludes 0)' if detected else 'NOT DETECTED (CI spans 0)'}")

    # --- secondary 1 ---
    print("\n== SECONDARY 1: per-metric MSE with player-bootstrap 95% CIs, and how often S beats R and L ==")
    s1 = []
    for i, tid in enumerate(prim_metrics):
        sc = scored[scored.metric == tid]
        rec = {"metric": tid, "kept": len(sc)}
        for k, nm in enumerate("RLS"):
            lo, hi = np.nanpercentile(P["mse_boot"][:, k, i], [2.5, 97.5])
            rec[nm] = (float(P["point"][k][i]), float(lo), float(hi))
        rec["S_lt_R"] = int((sc.seS < sc.seR).sum())
        rec["S_lt_L"] = int((sc.seS < sc.seL).sum())
        rec["S_eq_R"] = int((sc.seS == sc.seR).sum())
        rec["S_eq_L"] = int((sc.seS == sc.seL).sum())
        s1.append(rec)
        print(f"{tid}: MSE R {fmt(rec['R'][0], 5)} [{fmt(rec['R'][1], 5)}, {fmt(rec['R'][2], 5)}]; "
              f"L {fmt(rec['L'][0], 5)} [{fmt(rec['L'][1], 5)}, {fmt(rec['L'][2], 5)}]; "
              f"S {fmt(rec['S'][0], 5)} [{fmt(rec['S'][1], 5)}, {fmt(rec['S'][2], 5)}]; "
              f"S beats R on {rec['S_lt_R']} of {rec['kept']} pairs (ties {rec['S_eq_R']}), "
              f"S beats L on {rec['S_lt_L']} of {rec['kept']} (ties {rec['S_eq_L']})")

    # --- secondary 2 ---
    print("\n== SECONDARY 2: crossover (tracked n at which the raw weight n / (n + m_T) passes 0.5 is n = m_T) ==")
    for tid in METRICS:
        print(f"{tid}: m_T = {fmt(m[tid], 3)} tracked actions"
              f"{' (T6 not in the primary)' if tid not in prim_metrics else ''}")

    # --- secondary 3 ---
    allp_s, kept_s = build_pairs(tracked, sxn, prim_metrics, subtract=False)
    print("\n== SECONDARY 3: sensitivity (target = full season rate; all pairs with season n >= 20, inconsistent kept) ==")
    for tid in prim_metrics:
        a = allp_s[allp_s.metric == tid]
        print(f"{tid}: pairs with a tracked trial {len(a)}; no season row {int((a.status == 'no_season_row').sum())}; "
              f"season n < 20 {int((a.status == 'season_n_lt_20').sum())}; kept {int((a.status == 'ok').sum())}")
    scored_s = add_losses(kept_s, m, league)
    Ps = primary_summary(scored_s, prim_metrics)
    print(f"D (sensitivity) = {fmt(Ps['D'], 6)}; 95% percentile CI [{fmt(Ps['lo'], 6)}, {fmt(Ps['hi'], 6)}]; "
          f"MDE {fmt(Ps['mde'], 6)}; players {Ps['players']}")
    print(f"gap D(sensitivity) - D(primary) = {fmt(Ps['D'] - P['D'], 6)}")
    for i, tid in enumerate(prim_metrics):
        print(f"  {tid}: MSE R {fmt(Ps['point'][0][i], 5)}, L {fmt(Ps['point'][1][i], 5)}, S {fmt(Ps['point'][2][i], 5)}")

    # --- secondary 4 ---
    print("\n== SECONDARY 4: leave one game out (tracked counts from the other 9 games; target = season minus those "
          "9 games' tracked counts; L and m_T held at the all-data values) ==")
    loo = []
    for g in games:
        tg = {k: (v[v.gameId != g].copy() if isinstance(v, pd.DataFrame) else v) for k, v in t.items()}
        trk = tracked_counts(tg, amap)
        _, kp = build_pairs(trk, sxn, prim_metrics, subtract=True)
        sc = add_losses(kp, m, league)
        ok = all(len(sc[sc.metric == tid]) > 0 for tid in prim_metrics)
        d = d_point_only(sc, prim_metrics) if ok else float("nan")
        loo.append((g, d, len(sc)))
        print(f"left out {g}: kept pairs {len(sc)}; D = {fmt(d, 6)}")
    ds = [d for _, d, _ in loo if not np.isnan(d)]
    print(f"leave-one-game-out D: min {fmt(min(ds), 6)}, max {fmt(max(ds), 6)} (all-data D {fmt(P['D'], 6)})")

    # --- team choice ---
    print("\n== TEAM CHOICE (cells = rostered player x primary metric with tracked n >= max(m_T, 1)) ==")
    counts = {}
    for name, tid_team in TEAMS.items():
        gs = sorted(int(g) for g in roster[roster.teamId == tid_team].gameId.unique())
        pl = sorted(set(roster[roster.teamId == tid_team].player))
        c = 0
        for tm in prim_metrics:
            tr = tracked[tm]
            for p in pl:
                if p in tr.index and tr.loc[p, "tn"] >= max(m[tm], 1.0):
                    c += 1
        counts[name] = c
        print(f"{name} ({tid_team}): tracked games {gs}; rostered players {len(pl)}; cells with tracked n >= m_T: {c}")
    top = max(counts.values())
    winners = [k for k, v in counts.items() if v == top]
    winner = winners[0] if len(winners) == 1 else TIE_TEAM
    print(f"winner: {winner}" + (f" (tie broken to {TIE_TEAM} by rule)" if len(winners) > 1 else ""))

    # --- outputs ---
    (ROOT / "outputs").mkdir(exist_ok=True)
    (ROOT / "outputs" / "two_game_recovery_m.json").write_text(json.dumps(
        {"seed": SEED, "metrics_in_primary": prim_metrics,
         "m": {k: det[k]["m"] for k in METRICS}, "L": {k: det[k]["L"] for k in METRICS},
         "m_raw": {k: (None if np.isnan(det[k]["m_raw"]) else det[k]["m_raw"]) for k in METRICS}}, indent=2) + "\n")
    make_figure(prim_metrics, s1, P)
    write_report(locals())
    print("\nwrote outputs/two_game_recovery_m.json, figures/fig_recovery.png, reports/two_game_recovery.md")
    sys.stdout.flush()


POSTHOC_MARK = "## Post hoc: T6 with direct picks"


def posthoc_main():  # noqa: C901
    """POST HOC (spec-flaw note after run 5bfb769): T6 with the tracked numerator restricted to `direct == True` picks.
    Run: .venv/bin/python -I scripts/two_game_recovery.py --posthoc. Never touches the default outputs except to append
    the post hoc section to reports/two_game_recovery.md."""
    out_path = ROOT / "reports" / "two_game_recovery_posthoc_output.txt"
    lines = []

    def pr(s=""):
        print(s)
        lines.append(s)

    t, roster, games, amap = load_games()
    season, _ = load_season(amap)
    tracked = tracked_counts(t, amap)
    sxn = season_xn(season)
    roster_players = set(roster.player)
    assert t["picks"].direct.dtype == bool
    pk = t["picks"].dropna(subset=["player"])
    pk_d = pk[pk.direct]
    t6 = tracked["T6"]
    hand_d = pk_d.groupby("player").size()
    tracked["T6d"] = pd.DataFrame({"tx": hand_d.reindex(t6.index).fillna(0.0), "tn": t6.tn}).astype(float)
    sxn["T6d"] = sxn["T6"]
    pr("POST HOC (not pre-registered): T6 with the tracked numerator restricted to picks with direct == True.")
    pr(f"seed {SEED}, bootstrap resamples {NBOOT}; denominator, season side, rules and resolutions as in the primary run")
    pr(f"tracked picks (all) {len(pk)}; direct {len(pk_d)}")
    t6d = tracked["T6d"][tracked["T6d"].tn >= 1].join(sxn["T6d"], how="left")
    bad = (t6d.sx < t6d.tx) | (t6d.sn < t6d.tn)
    pr(f"players with tracked possessions {len(t6d)}; inconsistent {int(bad.sum())} = {bad.mean():.4f} "
       f"(season picks < tracked direct picks {int((t6d.sx < t6d.tx).sum())}; season possessions < tracked "
       f"{int((t6d.sn < t6d.tn).sum())}); reported, T6-direct stays in this post hoc analysis")

    metrics_all = ["T1", "T2", "T3", "T4", "T5", "T6d"]
    allp, kept_all = build_pairs(tracked, sxn, metrics_all, subtract=True)
    pr("\n== POST HOC SAMPLE CHAIN (T6d; T1-T5 as in the primary run) ==")
    chain_rows = []
    for tid in metrics_all:
        a = allp[allp.metric == tid]
        r = {"metric": tid, "any": len(a), "no_row": int((a.status == "no_season_row").sum()),
             "inconsistent": int((a.status == "inconsistent").sum()), "small": int((a.status == "other_n_lt_20").sum()),
             "kept": int((a.status == "ok").sum())}
        chain_rows.append(r)
        pr(f"{tid}: pairs with a tracked trial {r['any']}; no season row {r['no_row']}; inconsistent "
           f"{r['inconsistent']}; other-games n < 20 {r['small']}; kept {r['kept']}")
    chain = pd.DataFrame(chain_rows).set_index("metric")

    league, m, det = league_and_m(sxn, roster_players, metrics_all)
    pr("\n== POST HOC L_T AND m_T (T6d season side is the T6 season side) ==")
    for tid in ["T6d"]:
        d = det[tid]
        pr(f"{tid}: L = {fmt(d['L'])}; players in pool {d['pool_players']}, in the m fit {d['fit_players']}; "
           f"V_between = {fmt(d['v_between'], 6)}; raw m = {fmt(d['m_raw'], 3)}; m_T used = {fmt(d['m'], 3)}")

    scored_all = add_losses(kept_all, m, league)

    def per_metric(P, metrics, sc):
        recs = []
        for i, tid in enumerate(metrics):
            s_ = sc[sc.metric == tid]
            rec = {"metric": tid, "kept": len(s_)}
            for k, nm in enumerate("RLS"):
                lo, hi = np.nanpercentile(P["mse_boot"][:, k, i], [2.5, 97.5])
                rec[nm] = (float(P["point"][k][i]), float(lo), float(hi))
            rec["S_lt_R"], rec["S_lt_L"] = int((s_.seS < s_.seR).sum()), int((s_.seS < s_.seL).sum())
            rec["S_eq_R"], rec["S_eq_L"] = int((s_.seS == s_.seR).sum()), int((s_.seS == s_.seL).sum())
            recs.append(rec)
        return recs

    res = {}
    for label, metrics in [("T1-T5 + T6-direct", metrics_all), ("T1-T5 only", metrics_all[:5])]:
        sc = scored_all[scored_all.metric.isin(metrics)]
        P = primary_summary(sc, metrics)
        res[label] = (metrics, P, per_metric(P, metrics, sc))
        pr(f"\n== POST HOC D, {label} (equal weight; players in the bootstrap {P['players']}; resamples with an "
           f"empty metric {P['n_boot_metric_empty']}) ==")
        for r in res[label][2]:
            pr(f"{r['metric']}: kept {r['kept']}; MSE R {fmt(r['R'][0], 5)} [{fmt(r['R'][1], 5)}, {fmt(r['R'][2], 5)}]; "
               f"L {fmt(r['L'][0], 5)} [{fmt(r['L'][1], 5)}, {fmt(r['L'][2], 5)}]; "
               f"S {fmt(r['S'][0], 5)} [{fmt(r['S'][1], 5)}, {fmt(r['S'][2], 5)}]; S beats R on {r['S_lt_R']} of "
               f"{r['kept']} (ties {r['S_eq_R']}), S beats L on {r['S_lt_L']} of {r['kept']} (ties {r['S_eq_L']})")
        pr(f"D = {fmt(P['D'], 6)}; 95% percentile CI [{fmt(P['lo'], 6)}, {fmt(P['hi'], 6)}]; bootstrap SE "
           f"{fmt(P['se'], 6)}; MDE {fmt(P['mde'], 6)}")
        pr(f"verdict: {'CI excludes 0' if (P['lo'] > 0 or P['hi'] < 0) else 'CI spans 0'}")

    pr("\n== POST HOC TEAM CHOICE with T6-direct in place of T6 (the registered choice stands) ==")
    counts_ph = {}
    for name, tid_team in TEAMS.items():
        pl = sorted(set(roster[roster.teamId == tid_team].player))
        c = 0
        for tm in metrics_all:
            tr = tracked[tm]
            for p in pl:
                if p in tr.index and tr.loc[p, "tn"] >= max(m[tm], 1.0):
                    c += 1
        counts_ph[name] = c
        pr(f"{name} ({tid_team}): cells with tracked n >= m_T: {c}")
    top = max(counts_ph.values())
    w_ = [k for k, v in counts_ph.items() if v == top]
    winner = w_[0] if len(w_) == 1 else TIE_TEAM
    pr(f"post hoc winner: {winner}" + (f" (tie broken to {TIE_TEAM} by rule)" if len(w_) > 1 else ""))
    pr("registered counts (primary run, T6 all picks) are in reports/two_game_recovery_output.txt")

    out_path.write_text("\n".join(lines) + "\n")

    # --- section appended to the report ---
    md = ROOT / "reports" / "two_game_recovery.md"
    base = md.read_text()
    if POSTHOC_MARK in base:
        base = base[:base.index(POSTHOC_MARK)].rstrip("\n") + "\n"
    S = [POSTHOC_MARK + " (POST HOC, not pre-registered)\n"]
    S.append("Reason: the spec-flaw note in `TWO_GAME_RECOVERY_SCOPE.md` records that the season `handler_total_picks` "
             "matches direct picks only. Here the T6 numerator counts only picks with `direct == True`; denominator, season "
             "side, sample rules, seed and resolutions are unchanged. This sits beside the registered primary above, which "
             "stands as run. Generated from `reports/two_game_recovery_posthoc_output.txt` "
             "(`scripts/two_game_recovery.py --posthoc`).\n")
    r6 = chain.loc["T6d"]
    S.append(f"T6-direct sample chain: pairs with a tracked trial {r6['any']}; no season row {r6['no_row']}; "
             f"inconsistent {r6['inconsistent']}; other-games n < 20 {r6['small']}; kept {r6['kept']}. "
             f"Players with inconsistent denominators or numerators: {int(bad.sum())} of {len(t6d)} ({bad.mean():.4f}).\n")
    d = det["T6d"]
    S.append(f"L_T = {fmt(d['L'])}; m_T = {fmt(d['m'], 3)} (raw {fmt(d['m_raw'], 3)}; V_between {fmt(d['v_between'], 6)}).\n")
    S.append("| Metric | Kept | MSE R | MSE L | MSE S | S beats R | S beats L |")
    S.append("|---|---|---|---|---|---|---|")
    c = lambda r, k: f"{fmt(r[k][0], 5)} [{fmt(r[k][1], 5)}, {fmt(r[k][2], 5)}]"  # noqa: E731
    for r in res["T1-T5 + T6-direct"][2]:
        S.append(f"| {r['metric']} | {r['kept']} | {c(r, 'R')} | {c(r, 'L')} | {c(r, 'S')} | {r['S_lt_R']} of {r['kept']} "
                 f"(ties {r['S_eq_R']}) | {r['S_lt_L']} of {r['kept']} (ties {r['S_eq_L']}) |")
    S.append("")
    S.append("| Post hoc D | D | 95% CI | MDE |")
    S.append("|---|---|---|---|")
    for label in ["T1-T5 + T6-direct", "T1-T5 only"]:
        P = res[label][1]
        S.append(f"| {label} | {fmt(P['D'], 6)} | [{fmt(P['lo'], 6)}, {fmt(P['hi'], 6)}] | {fmt(P['mde'], 6)} |")
    S.append("")
    S.append("Team-choice counts with T6-direct in place of T6 (the registered choice stands): "
             + "; ".join(f"{k} {v}" for k, v in counts_ph.items()) + f". Post hoc winner: {winner}"
             + (f" (tie, broken to {TIE_TEAM})" if len(w_) > 1 else "") + ".\n")
    md.write_text(base + "\n" + "\n".join(S) + "\n")
    print("wrote reports/two_game_recovery_posthoc_output.txt and the post hoc section of reports/two_game_recovery.md")


def make_figure(prim_metrics, s1, P):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    cols = {"R": "#d55e00", "L": "#0072b2", "S": "#009e73"}
    lab = {"R": "Raw two-game rate (R)", "L": "League average (L)", "S": "Shrunk (S)"}
    fig, axes = plt.subplots(1, len(s1), figsize=(2.6 * len(s1) + 1, 4.2), sharey=False)
    axes = np.atleast_1d(axes)
    for ax, rec in zip(axes, s1):
        for j, k in enumerate("RLS"):
            v, lo, hi = rec[k]
            ax.errorbar(j, v, yerr=[[v - lo], [hi - v]], fmt="o", color=cols[k], capsize=4, label=lab[k])
        ax.set_xticks([])
        ax.set_title(f"{rec['metric']} (n={rec['kept']})", fontsize=10)
        ax.set_ylim(bottom=0)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("Mean squared error vs other-games rate")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=3, frameon=False)
    fig.suptitle("Error of three estimates of a player's other-games rate (95% player-bootstrap CIs)", fontsize=11)
    fig.tight_layout(rect=(0, 0.08, 1, 0.94))
    (ROOT / "figures").mkdir(exist_ok=True)
    fig.savefig(ROOT / "figures" / "fig_recovery.png", dpi=150)
    plt.close(fig)


RESOLUTIONS = """\
Decided before any result was looked at; the script implements exactly these.

R1. **Season rows after alias mapping.** Both sources are mapped to canonical ids. A player with a `team_name == "total"`
row uses that row. Otherwise, if the alias file maps several season ids to one canonical id (same team, separate rows),
those rows are summed, since the spec's "single team row" does not exist for them. Counts of both cases are in the data
section below.
R2. **"Appears in a tracked game"** (the pool for L_T and m_T) = a canonical id on the roster of any of the 10 games
(`*_game_data.json`, both teams). This is the broader reading (includes rostered players with no recorded action) so no
tracked player can leak into the league average.
R3. **T6 denominator.** Possessions are every row of the `possessions` table whose `offPlayerIds` contains the player;
numerator is every row of `picks` with the player as `ballhandlerId`. The 20% rule counts players with tracked
possessions **and** a picks season row; players with no picks season row are not counted either way (the count that
treats them as inconsistent is printed beside it). A pair is inconsistent when season x < tracked x or season n < tracked n.
R4. **Variance in m_T** is the sample variance (ddof = 1) of the season rates, unweighted, over players in no tracked game
with season n >= 20; L in the m formula is the pooled L_T over all players in no tracked game. For T6 the formula is used
as written, rates above 1 included.
R5. **Dropping and stops.** The stop rule and the sample chain are evaluated on the primary sample (T6 out if the rule drops
it); the all-six counts are printed beside them. A metric with zero kept pairs is left out of D.
R6. **Negative m_T.** The spec defines no value for a negative method-of-moments result (undefined as a prior strength).
It is clipped at 0 (S = R); the unclipped value is printed.
R7. **Bootstrap.** `numpy.random.default_rng(20261118)`; players are the canonical ids with at least one kept pair in the
analysis being resampled (primary and sensitivity each use their own player set and a fresh generator with this seed).
L_T and m_T are held fixed across resamples (they come from players outside the tracked games). Bootstrap SE uses ddof = 1.
Percentile CI uses the 2.5 and 97.5 percentiles. The per-metric CIs in secondary 1 use the primary resamples.
R8. **"S beats R / L"** is a strict squared-error comparison per pair; ties are reported separately.
R9. **Leave-one-game-out.** Tracked counts are rebuilt from the other nine games; the target subtracts those nine games'
tracked counts from the season total, and the consistency and other-n >= 20 rules are re-applied. L_T and m_T are held at
the all-data values. Sensitivity (secondary 3) keeps tracked n >= 1 and requires season n >= 20.
R10. **Team choice.** Cells are (player on that team's roster in the games it played) x (metric in the primary) with
tracked n >= max(m_T, 1), tracked n counted over all 10 games; no consistency or other-n filter. Ties go to Dreamland.
R11. **Tracked trials.** T1 uses all shots with a `shooterId`; T2 drives with direction `left` or `right`; T3 to T5 all
drives with a `ballhandlerId`.
R12. **Scripted report.** The report and its figure are written by the same script run that writes the output file, so
every number in it is from that run."""


def write_report(v):
    P, Ps, det, chain, m, league = v["P"], v["Ps"], v["det"], v["chain"], v["m"], v["league"]
    prim = v["prim_metrics"]
    s1, loo, counts, winner, winners = v["s1"], v["loo"], v["counts"], v["winner"], v["winners"]
    sinfo, allp_s = v["sinfo"], v["allp_s"]
    L = []
    w = L.append
    w("# TWO_GAME_RECOVERY: result\n")
    w("Pre-registered in `TWO_GAME_RECOVERY_SCOPE.md` (commit 624d54c). Every number below is formatted from "
      "`reports/two_game_recovery_output.txt`, written by `scripts/two_game_recovery.py` run on all the data.\n")
    w("## Resolutions\n")
    w(RESOLUTIONS + "\n")
    w("## Data and sample chain\n")
    w(f"- Tracked games: {len(v['games'])}. Rostered canonical players in any of them: {len(v['roster_players'])}.")
    for k, i in sinfo.items():
        w(f"- Season {k} file: {i['rows']} rows, {i['players']} canonical players; {i['players_with_total_row']} players "
          f"use a `total` row; {i['players_alias_merged']} players are alias-merged sums.")
    w(f"- T6 rule: {v['n_t6_bad']} of {v['n_t6_players']} players with tracked possessions and a picks season row are "
      f"inconsistent ({v['t6_frac']:.4f}; {v['t6_frac_alt']:.4f} if players with no season row are counted). "
      f"Threshold 0.20: T6 {'dropped from the primary' if v['drop_t6'] else 'kept in the primary'}.\n")
    w("| Metric | Pairs with a tracked trial | No season row | Inconsistent (dropped) | Other-games n < 20 (dropped) | Kept |")
    w("|---|---|---|---|---|---|")
    for tid in METRICS:
        r = chain.loc[tid]
        w(f"| {tid} {NAMES[tid]} | {r['any']} | {r['no_row']} | {r['inconsistent']} | {r['small']} | {r['kept']} |")
    w("")
    w("## Prior strength and league average\n")
    w("| Metric | L_T | m_T used | raw m | V_between | players in pool | players in fit |")
    w("|---|---|---|---|---|---|---|")
    for tid in METRICS:
        d = det[tid]
        w(f"| {tid} | {fmt(d['L'])} | {fmt(d['m'], 3)} | {fmt(d['m_raw'], 3)} | {fmt(d['v_between'], 6)} | "
          f"{d['pool_players']} | {d['fit_players']} |")
    w("")
    w("## Primary\n")
    w(f"Metrics in D: {', '.join(prim)}, equal weight; {P['players']} players in the bootstrap "
      f"({NBOOT} resamples, seed {SEED}).\n")
    w(f"**D = {fmt(P['D'], 6)}**, 95% percentile CI [{fmt(P['lo'], 6)}, {fmt(P['hi'], 6)}], bootstrap SE "
      f"{fmt(P['se'], 6)}, **MDE = {fmt(P['mde'], 6)}** (2.8 x SE). Negative D means the shrunk estimate had lower "
      f"error than both the raw two-game rate and the league average.\n")
    detected = (P["lo"] > 0) or (P["hi"] < 0)
    w(f"Verdict: **{'DETECTED' if detected else 'NOT DETECTED'}** "
      f"({'CI excludes 0' if detected else 'CI spans 0; the smallest difference the design could detect is the MDE above'}).\n")
    w("## Secondaries\n")
    w("### 1. Per-metric error (mean squared error against the other-games rate; 95% player-bootstrap CIs)\n")
    w("| Metric | Kept | MSE R | MSE L | MSE S | S beats R | S beats L |")
    w("|---|---|---|---|---|---|---|")
    for rec in s1:
        c = lambda k: f"{fmt(rec[k][0], 5)} [{fmt(rec[k][1], 5)}, {fmt(rec[k][2], 5)}]"  # noqa: E731
        w(f"| {rec['metric']} | {rec['kept']} | {c('R')} | {c('L')} | {c('S')} | {rec['S_lt_R']} of {rec['kept']} "
          f"(ties {rec['S_eq_R']}) | {rec['S_lt_L']} of {rec['kept']} (ties {rec['S_eq_L']}) |")
    w("")
    w("### 2. Crossover (actions needed before a two-game number is worth as much as the league average)\n")
    w("| Metric | m_T (tracked actions) |")
    w("|---|---|")
    for tid in METRICS:
        w(f"| {tid} {NAMES[tid]} | {fmt(m[tid], 3)}{' (not in the primary)' if tid not in prim else ''} |")
    w("")
    w("### 3. Sensitivity (no subtraction; target is the full season rate; inconsistent pairs kept)\n")
    kept_s = {tid: int((allp_s[allp_s.metric == tid].status == "ok").sum()) for tid in prim}
    w("Kept pairs: " + ", ".join(f"{k} {n}" for k, n in kept_s.items()) + ".\n")
    w(f"D = {fmt(Ps['D'], 6)}, 95% CI [{fmt(Ps['lo'], 6)}, {fmt(Ps['hi'], 6)}], MDE {fmt(Ps['mde'], 6)}. "
      f"Gap to the primary D: {fmt(Ps['D'] - P['D'], 6)}.\n")
    ds = [d for _, d, _ in loo if not np.isnan(d)]
    w("### 4. Leave one game out\n")
    w(f"D ranges from {fmt(min(ds), 6)} to {fmt(max(ds), 6)} over the ten left-out games (all-data D "
      f"{fmt(P['D'], 6)}).\n")
    w("| Left-out game | Kept pairs | D |")
    w("|---|---|---|")
    for g, d, n in loo:
        w(f"| {g} | {n} | {fmt(d, 6)} |")
    w("")
    w("## Team choice\n")
    w("| Team | Cells with tracked n >= m_T |")
    w("|---|---|")
    for k, c in counts.items():
        w(f"| {k} ({TEAMS[k]}) | {c} |")
    w(f"\nMost cells wins: **{winner}**{f' (tie, broken to {TIE_TEAM} by the rule)' if len(winners) > 1 else ''}.\n")
    w("## Caveats\n")
    w("- Event labels (pick, drive, direction, end type) are SkillCorner model outputs; the season files are the same "
      "vendor's aggregates, so agreement between the two sources is not independent evidence about the court.")
    w("- The season files may not contain every tracked game for every player; the subtraction and the "
      "consistency filter handle this only by dropping pairs where the season count is below the tracked count.")
    w("- Players with several season rows are handled by resolution R1; the sensitivity analysis does not apply the "
      "consistency filter.")
    w("- m_T comes from players outside the tracked games, who may differ from tracked players in minutes and role; the "
      "test measures estimation error against other games, nothing else.")
    w("- T6 uses the season file's `possessions_played` as the denominator; what that column counts is not documented here.")
    w("- The bootstrap resamples players only; games are not resampled, and a game-level check is secondary 4.")
    md = ROOT / "reports" / "two_game_recovery.md"
    tail = ""
    if md.exists():  # keep a post hoc section appended by `--posthoc`; absent -> default output unchanged
        old = md.read_text()
        if POSTHOC_MARK in old:
            tail = "\n" + old[old.index(POSTHOC_MARK):]
    md.write_text("\n".join(L) + "\n" + tail)


if __name__ == "__main__":
    main()
