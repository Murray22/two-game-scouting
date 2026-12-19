"""PROBE 03: frame-index gaps, ball detection flag & ball-vs-player link, reported speed vs finite-difference speed, smoothing signature."""
import numpy as np, json
from pathlib import Path
NPZ = Path.home()/".cache/basketball-fresh-eyes/npz"
GAMES = ["114243","114234","114169","114099","114086","178442","179612","184439","188630","191313"]
FR = "frameIdx wallClock gameClock shotClock stopped period nHome nAway bx by bz bspeed bdet bpe".split()
PL = "frameIdx team pid x y z speed det pe jersey".split()
out=[]
for g in GAMES:
    z = np.load(NPZ/f"{g}.npz"); F = dict(zip(FR, z["fr"].T)); P = dict(zip(PL, z["pl"].T))
    idx = F["frameIdx"]; d = np.diff(idx); gi = np.where(d > 1)[0]
    act = (F["nHome"] + F["nAway"]) > 0
    # gaps adjacent to active frames on either side
    gap_active_adjacent = int(sum(act[i] and act[i+1] for i in gi))
    missing = int((d[gi]-1).sum())
    # biggest gaps that sit between two active frames
    big_active = [int(d[i]-1) for i in gi if act[i] and act[i+1]]
    r = dict(game=g, n_gaps=int(len(gi)), missing_frames=missing, missing_frac=missing/(idx[-1]-idx[0]+1),
             gaps_between_active_frames=gap_active_adjacent, missing_in_active_gaps=int(sum(big_active)),
             max_active_gap_frames=max(big_active) if big_active else 0)
    # ball flag
    r["ball_det_values"] = {str(k): int(v) for k, v in zip(*np.unique(F["bdet"][~np.isnan(F["bdet"])], return_counts=True))}
    # active-frame continuous segments (consecutive frameIdx with players)
    # ---- finite-difference speed per player on consecutive frames
    order = np.lexsort((P["frameIdx"], P["pid"]))
    pid = P["pid"][order]; fi = P["frameIdx"][order]; x = P["x"][order]; y = P["y"][order]; sp = P["speed"][order]; det = P["det"][order]
    same = (pid[1:] == pid[:-1]) & (fi[1:] - fi[:-1] == 1)
    vx = (x[1:]-x[:-1])*25; vy = (y[1:]-y[:-1])*25; fd = np.hypot(vx, vy)
    rep = sp[1:]
    m = same
    r["pairs"] = int(m.sum())
    r["corr_reported_vs_fd"] = float(np.corrcoef(fd[m], rep[m])[0,1])
    r["fd_speed_p50"] = float(np.median(fd[m])); r["fd_speed_p99"] = float(np.percentile(fd[m], 99)); r["fd_speed_max"] = float(fd[m].max())
    r["fd_gt_30"] = int((fd[m] > 30).sum()); r["rep_gt_30"] = int((rep[m] > 30).sum()); r["rep_gt_40"] = int((rep[m] > 40).sum())
    r["rep_p50"] = float(np.median(rep[m]))
    # smoothness: second difference (acceleration proxy) between consecutive triples
    s3 = same[1:] & same[:-1]
    ax = (x[2:] - 2*x[1:-1] + x[:-2]); ay = (y[2:] - 2*y[1:-1] + y[:-2])
    a = np.hypot(ax, ay)[s3]*625  # ft/s^2
    r["accel_fd_p50"] = float(np.median(a)); r["accel_fd_p99"] = float(np.percentile(a, 99)); r["accel_fd_gt_60ftps2"] = float((a > 60).mean())
    # extrapolated vs detected second-diff
    d3 = (det[2:] == 1)[s3] & (det[1:-1] == 1)[s3] & (det[:-2] == 1)[s3]
    e3 = (det[2:] == 0)[s3] & (det[1:-1] == 0)[s3] & (det[:-2] == 0)[s3]
    r["accel_p50_alldet"] = float(np.median(a[d3])); r["accel_p50_allext"] = float(np.median(a[e3]))
    r["frac_triplets_alldet"] = float(d3.mean()); r["frac_triplets_allext"] = float(e3.mean())
    # lag-1 autocorrelation of velocity increments in detected stretches (smoothed data -> near 1 for acceleration autocorr)
    ax_ = ax[s3]; 
    r["accel_x_lag1_autocorr_alldet"] = float(np.corrcoef(ax_[d3][:-1], ax_[d3][1:])[0,1])
    # duplicates: exactly repeated position in consecutive frames
    r["frac_zero_move_pairs_det"] = float(((x[1:]==x[:-1])&(y[1:]==y[:-1]))[m].mean())
    # ball: speed vs fd, relation to nearest player
    bm = ~np.isnan(F["bx"]); bidx = idx[bm]; bx = F["bx"][bm]; by = F["by"][bm]
    ok = np.diff(bidx) == 1
    bfd = np.hypot(np.diff(bx), np.diff(by))*25
    r["ball_fd_p99"] = float(np.percentile(bfd[ok], 99)); r["ball_fd_max"] = float(bfd[ok].max()); r["ball_rep_speed_p99"] = float(np.nanpercentile(F["bspeed"], 99))
    out.append(r)
for r in out: print(json.dumps(r))
