"""PROBE 07: link shots to tracking at release; how well tracking reproduces event fields; extrapolation at release."""
import json, numpy as np, pandas as pd
from pathlib import Path
NPZ = Path.home()/".cache/basketball-fresh-eyes/npz"; SRC = Path.home()/"projects/analytics-cup-basketball/data/raw/source/data/matches"
GAMES = ["114243","114234","114169","114099","114086","178442","179612","184439","188630","191313"]
FR = "frameIdx wallClock gameClock shotClock stopped period nHome nAway bx by bz bspeed bdet bpe".split()
PL = "frameIdx team pid x y z speed det pe jersey".split()
S = pd.read_pickle(Path.home()/".cache/basketball-fresh-eyes/shots.pkl")
rec = []
for g in GAMES:
    z = np.load(NPZ/f"{g}.npz"); F = dict(zip(FR, z["fr"].T)); P = pd.DataFrame(z["pl"], columns=PL)
    gd = json.load(open(SRC/g/f"{g}_game_data.json")); home = {p["playerId"] for p in gd["homeTeam"]["players"]}
    byframe = {k: v for k, v in P.groupby("frameIdx")}
    fidx = set(F["frameIdx"].astype(int)); fi_arr = F["frameIdx"]
    for _, s in S[S.gid == g].iterrows():
        f = int(s.startFrame); d = dict(gid=g, id=s.id, frame=f, in_tracking=f in fidx, loc_isna=s.location is None or (isinstance(s.location, float)))
        grp = byframe.get(f)
        d["players_at_frame"] = 0 if grp is None else len(grp)
        if grp is not None and len(grp) == 10 and not d["loc_isna"]:
            sh = grp[grp.pid == s.shooterId]
            if len(sh) == 1:
                sx, sy = sh.x.iloc[0], sh.y.iloc[0]; ex, ey = s.location
                d["sh_det"] = int(sh.det.iloc[0]); d["sh_pe"] = float(sh.pe.iloc[0])
                d["loc_err_same"] = float(np.hypot(sx-ex, sy-ey)); d["loc_err_flip"] = float(np.hypot(sx+ex, sy+ey))
                d["xsign_match"] = int(np.sign(sx) == np.sign(ex))
                team = sh.team.iloc[0]; opp = grp[grp.team != team]
                dd = np.hypot(opp.x - sx, opp.y - sy); j = int(np.argmin(dd.values))
                d["trk_closest_dist"] = float(dd.values[j]); d["trk_closest_id"] = int(opp.pid.iloc[j]); d["closest_det"] = int(opp.det.iloc[j]); d["closest_pe"] = float(opp.pe.iloc[j])
                d["ev_closest_dist"] = float(s.closestDefDist) if pd.notna(s.closestDefDist) else np.nan
                d["ev_closest_id"] = s.closestDefId
                # ball height at release frame +- window
                k = np.searchsorted(fi_arr, f); d["ball_z_at_release"] = float(F["bz"][k]) if k < len(fi_arr) else np.nan
        rec.append(d)
R = pd.DataFrame(rec)
print("shots", len(R), "release frame present in tracking file:", int(R.in_tracking.sum()), "with 10 players tracked at that frame:", int((R.players_at_frame == 10).sum()))
print("event location null:", int(R.loc_isna.sum()))
V = R.dropna(subset=["loc_err_same"]).copy(); print("linked rows", len(V))
print("event location vs tracking shooter position at startFrame (ft): same-orientation err p50/p90", V.loc_err_same.quantile([.5,.9]).round(2).to_dict(), "| sign of x matches tracking:", V.xsign_match.mean().round(3))
V["ev_id"] = pd.to_numeric(V.ev_closest_id, errors="coerce")
both = V.dropna(subset=["ev_closest_dist"])
print("closest-defender distance: event vs recomputed from tracking nearest opponent: corr", np.corrcoef(both.ev_closest_dist, both.trk_closest_dist)[0,1].round(3), "median abs diff", (both.ev_closest_dist-both.trk_closest_dist).abs().median().round(2), "p90 abs diff", (both.ev_closest_dist-both.trk_closest_dist).abs().quantile(.9).round(2), "mean(event - tracking)", (both.ev_closest_dist-both.trk_closest_dist).mean().round(2))
print("closest defender id agrees:", (both.ev_id == both.trk_closest_id).mean().round(3))
print("at release: shooter extrapolated (isDetected=0):", V.sh_det.eq(0).mean().round(3), "| nearest tracked defender extrapolated:", V.closest_det.eq(0).mean().round(3), "| either:", ((V.sh_det==0)|(V.closest_det==0)).mean().round(3), "| both detected:", ((V.sh_det==1)&(V.closest_det==1)).mean().round(3))
print("predError at release: shooter mean", V.sh_pe.mean().round(2), "nearest defender mean", V.closest_pe.mean().round(2), "; share of shots where nearest-defender predErr>3 ft:", (V.closest_pe>3).mean().round(3), " shooter predErr>3:", (V.sh_pe>3).mean().round(3))
ev_cd = both.ev_closest_dist; print("event closestDefDist < predError-combined? share of shots with closestDefDist <= 3 ft:", (ev_cd<=3).mean().round(3))
print("ball z at release (ft): ", V.ball_z_at_release.describe().round(2).to_dict())
R.to_pickle(Path.home()/".cache/basketball-fresh-eyes/shot_link.pkl")
# ---- supplement: orientation-resolved location error and the closestDefDist outliers
V["loc_err_min"] = V[["loc_err_same","loc_err_flip"]].min(axis=1)
print("orientation-resolved (min of same/flipped) location err p50/p90/max:", V.loc_err_min.quantile([.5,.9]).round(2).to_dict(), round(V.loc_err_min.max(),2))
d = (both.ev_closest_dist - both.trk_closest_dist).abs()
print("closestDefDist |event - tracking| > 0.01 ft:", int((d>0.01).sum()), "of", len(d), "; >1 ft:", int((d>1).sum()), "; id disagree rows:", int((both.ev_id!=both.trk_closest_id).sum()))
print("closestDefDist event p50/p90 of the 'differ' rows:", both[d>0.01][["ev_closest_dist","trk_closest_dist"]].head(8).round(2).to_dict("records"))
