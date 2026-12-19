"""PROBE 02: structure, sampling, ranges, detection/extrapolation of the tracking data (all 10 games)."""
import numpy as np, json, sys
from pathlib import Path
NPZ = Path.home()/".cache/basketball-fresh-eyes/npz"
GAMES = ["114243","114234","114169","114099","114086","178442","179612","184439","188630","191313"]
FR_COLS = "frameIdx wallClock gameClock shotClock stopped period nHome nAway bx by bz bspeed bdet bpe".split()
PL_COLS = "frameIdx team pid x y z speed det pe jersey".split()
rows = []
for g in GAMES:
    z = np.load(NPZ/f"{g}.npz"); fr, pl = z["fr"], z["pl"]
    F = dict(zip(FR_COLS, fr.T)); P = dict(zip(PL_COLS, pl.T))
    n = len(fr)
    dwall = np.diff(F["wallClock"]); didx = np.diff(F["frameIdx"])
    active = (F["nHome"] + F["nAway"]) > 0
    full10 = (F["nHome"] == 5) & (F["nAway"] == 5)
    ball = ~np.isnan(F["bx"])
    r = dict(game=g, frames=n, minutes_video=n/25/60, frame_step_ok=bool((didx == 1).all()), wall_step_ms_median=float(np.median(dwall)),
             wall_step_ms_min=float(dwall.min()), wall_step_ms_max=float(dwall.max()),
             active_frac=float(active.mean()), full10_of_active=float(full10[active].mean()),
             nHome_vals=sorted(set(F["nHome"].astype(int))), nAway_vals=sorted(set(F["nAway"].astype(int))),
             ball_frac_of_active=float(ball[active].mean()), periods=sorted(set(F["period"].astype(int))),
             unique_players=int(len(set(P["pid"]))), unique_pid_jersey=int(len(set(zip(P["pid"], P["jersey"])))),
             player_z_nonzero=int((P["z"] != 0).sum()),
             x_min=float(P["x"].min()), x_max=float(P["x"].max()), y_min=float(P["y"].min()), y_max=float(P["y"].max()),
             pl_outside_court_frac=float(((np.abs(P["x"]) > 47) | (np.abs(P["y"]) > 25)).mean()),
             pl_outside_court_3ft_frac=float(((np.abs(P["x"]) > 50) | (np.abs(P["y"]) > 28)).mean()),
             pl_detected=float(P["det"].mean()),
             pe_mean=float(P["pe"].mean()), pe_p95=float(np.percentile(P["pe"], 95)),
             pe_det_mean=float(P["pe"][P["det"] == 1].mean()), pe_ext_mean=float(P["pe"][P["det"] == 0].mean()),
             ball_det=float(np.nanmean(F["bdet"])), ball_pe_mean=float(np.nanmean(F["bpe"])), ball_pe_p95=float(np.nanpercentile(F["bpe"], 95)),
             ball_z_min=float(np.nanmin(F["bz"])), ball_z_p50=float(np.nanmedian(F["bz"])), ball_z_p99=float(np.nanpercentile(F["bz"], 99)), ball_z_max=float(np.nanmax(F["bz"])),
             ball_x_range=[float(np.nanmin(F["bx"])), float(np.nanmax(F["bx"]))], ball_y_range=[float(np.nanmin(F["by"])), float(np.nanmax(F["by"]))],
             speed_max=float(P["speed"].max()), speed_p99=float(np.percentile(P["speed"], 99)), speed_gt_30fps=float((P["speed"] > 30).mean()),
             shotclock_null_frac_active=float(np.isnan(F["shotClock"][active]).mean()),
             clock_running_frac_active=float((F["stopped"][active] == 0).mean()),
             stopped_vals=sorted(set(F["stopped"].astype(int))))
    rows.append(r)
for r in rows:
    print(json.dumps(r, default=str))
