#!/usr/bin/env python3
"""CLOSING_PLACEBO (spec: CLOSING_PLACEBO_SCOPE.md, commit 5ff8411). Writes all stdout to
reports/closing_placebo_output.txt. Run: .venv/bin/python -I scripts/closing_placebo.py"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from basketball_shot_trace.config import SOURCE_DIR, TRACKING_DIR  # noqa: E402
from basketball_shot_trace.dataset import build_jumper_dataset, event_bundle, frames_for_game, list_games  # noqa: E402
from basketball_shot_trace.shot_trace import PRE_FRAMES, player_positions  # noqa: E402

OUT = ROOT / "reports" / "closing_placebo_output.txt"
_fh = open(OUT, "w", encoding="utf-8")


def out(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    _fh.write(s + "\n")


SEED = 20261009
DRAWS = 2000
FAMS = ["catch-and-shoot", "dribble-created"]
IDX = [0, 12, 38, 50]


def fnum(x):
    return np.nan if x is None else float(x)


def W(d, k):
    """W(k) = d[50-k-12] - d[50-k]."""
    return d[PRE_FRAMES - k - 12] - d[PRE_FRAMES - k]


# ---------------------------------------------------------------- sample
jumpers = build_jumper_dataset(SOURCE_DIR, TRACKING_DIR)
games = list_games(SOURCE_DIR)
G = len(games)
out(f"games: {G} {games}")
out("SAMPLE CHAIN")
out(f"1. jump shots from build_jumper_dataset: {len(jumpers)}  by family: {jumpers.family.value_counts().to_dict()}")
j2 = jumpers[jumpers.family.isin(FAMS)].copy()
out(f"2. family in catch-and-shoot / dribble-created: {len(j2)}  {j2.family.value_counts().to_dict()}")
D = np.array([[fnum(v) for v in tr] for tr in j2.distance_trace])
ok = ~np.isnan(D[:, IDX]).any(axis=1)
out(f"3. distance_trace non-null at indices {IDX}: {int(ok.sum())}  {j2[ok].family.value_counts().to_dict()}")
s = j2[ok].reset_index(drop=True)
D = D[ok]
s["gi"] = s.gameId.map({g: i for i, g in enumerate(games)})
s["W0"] = W(D.T, 0)
s["W38"] = W(D.T, 38)
s["D"] = s.W0 - s.W38
nn25 = ~np.isnan(D[:, [13, 25]]).any(axis=1)
s["W25"] = np.where(nn25, D[:, 13] - D[:, 25], np.nan)  # W(25) = d[13] - d[25]
s["S2"] = s.W0 - s.W25
s["S1"] = (s.W0 >= 2).astype(float) - (s.W38 >= 2).astype(float)

# ---------------------------------------------------------------- S3 / S4 from raw frames
det_ok, same_D = {}, {}
for g in games:
    sub = s[s.gameId == g]
    if sub.empty:
        continue
    bundle = event_bundle(SOURCE_DIR, g)
    shots = pd.DataFrame(bundle["shots"]).set_index("id")
    chances = pd.DataFrame(bundle["chances"]).set_index("id")
    wanted = set()
    for sid in sub.shotId:
        rel = int(shots.loc[sid, "startFrame"])
        wanted.update(rel - PRE_FRAMES + i for i in IDX)
    frames = frames_for_game(TRACKING_DIR / f"{g}_tracking_data.jsonl.gz", wanted)
    for sid in sub.shotId:
        row = shots.loc[sid]
        rel = int(row.startFrame)
        shooter = row.shooterId
        defs = set(chances.loc[row.chanceId, "defPlayerIds"])
        info = {}
        for i in IDX:
            fr = frames.get(rel - PRE_FRAMES + i)
            if fr is None:
                info[i] = None
                continue
            pos = player_positions(fr)
            if shooter not in pos:
                info[i] = None
                continue
            cand = {p: np.hypot(pos[p][0] - pos[shooter][0], pos[p][1] - pos[shooter][1]) for p in defs if p in pos}
            if not cand:
                info[i] = None
                continue
            nd = min(cand, key=cand.get)
            ents = {p["playerId"]: p for p in (fr.get("homePlayers") or []) + (fr.get("awayPlayers") or [])}
            info[i] = dict(nd=nd, pos=pos, det=(ents[shooter].get("isDetected") == 1 and ents[nd].get("isDetected") == 1))
        det_ok[sid] = all(info[i] is not None and info[i]["det"] for i in IDX)
        # S4: defender fixed as nearest at release
        if info[50] is None:
            same_D[sid] = np.nan
            continue
        fd = info[50]["nd"]
        ds = {}
        for i in IDX:
            if info[i] is None or fd not in info[i]["pos"]:
                ds[i] = np.nan
            else:
                p = info[i]["pos"]
                ds[i] = float(np.hypot(p[fd][0] - p[shooter][0], p[fd][1] - p[shooter][1]))
        same_D[sid] = (ds[38] - ds[50]) - (ds[0] - ds[12])
s["detected_all"] = s.shotId.map(det_ok)
s["S4"] = s.shotId.map(same_D)

# ---------------------------------------------------------------- bootstrap
rng = np.random.default_rng(SEED)
wts = np.zeros((DRAWS, G))
for b in range(DRAWS):
    wts[b] = np.bincount(rng.integers(0, G, size=G), minlength=G)


def per_game(vals, fam, mask=None):
    """per-game (sum, count) of vals over the family's shots (mask optional, NaN excluded)."""
    m = s.family.eq(fam).to_numpy() & ~np.isnan(vals)
    if mask is not None:
        m &= mask
    sm = np.bincount(s.gi[m], weights=vals[m], minlength=G)
    ct = np.bincount(s.gi[m], minlength=G).astype(float)
    return sm, ct


def boot(sm, ct):
    num, den = wts @ sm, wts @ ct
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(den > 0, num / den, np.nan)


def pval(b):
    b = b[~np.isnan(b)]
    lo, hi = (b <= 0).mean(), (b >= 0).mean()
    return min(1.0, max(2 * min(lo, hi), 1 / DRAWS))


def summarize(name, point, b, loo, n):
    bb = b[~np.isnan(b)]
    se = bb.std(ddof=1)
    c975 = np.percentile(bb, [1.25, 98.75])
    c95 = np.percentile(bb, [2.5, 97.5])
    det = bool(c975[0] > 0 or c975[1] < 0)
    r = dict(name=name, n=n, est=point, se=se, mde=2.8 * se, ci975=c975, ci95=c95, detected=det, p=pval(b),
             loo=(np.nanmin(loo), np.nanmax(loo)), nan_draws=int(np.isnan(b).sum()))
    out(f"{name}: n={n} est={point:+.4f} SE={se:.4f} MDE(2.8SE)={r['mde']:.4f} "
        f"97.5%CI=[{c975[0]:+.4f},{c975[1]:+.4f}] 95%CI=[{c95[0]:+.4f},{c95[1]:+.4f}] "
        f"excludes0(97.5)={det} p={r['p']:.4f} LOGO=[{r['loo'][0]:+.4f},{r['loo'][1]:+.4f}] nan_draws={r['nan_draws']}")
    return r


def stat(name, vals, fam, mask=None):
    sm, ct = per_game(vals, fam, mask)
    point = sm.sum() / ct.sum()
    loo = np.array([(sm.sum() - sm[g]) / (ct.sum() - ct[g]) if ct.sum() - ct[g] > 0 else np.nan for g in range(G)])
    return summarize(f"{name} [{fam}]", point, boot(sm, ct), loo, int(ct.sum())), sm, ct


# descriptives
out("\nDESCRIPTIVES (feet)")
for f in FAMS:
    g = s[s.family == f]
    out(f"{f}: n={len(g)} games_with_shots={g.gameId.nunique()} per-game n={g.groupby('gameId').size().to_dict()}")
    out(f"  mean W(0)={g.W0.mean():+.3f} median W(0)={g.W0.median():+.3f} | mean W(38)={g.W38.mean():+.3f} "
        f"median W(38)={g.W38.median():+.3f} | mean D={g.D.mean():+.3f} median D={g.D.median():+.3f}")
    out(f"  share W(0)>=2: {(g.W0 >= 2).mean():.3f}  share W(38)>=2: {(g.W38 >= 2).mean():.3f}")

out("\nPRIMARY (97.5% percentile CI excluding 0 = detected; Bonferroni over 2)")
res = {}
sums = {}
for f in FAMS:
    res[("P", f)], sm, ct = stat("PRIMARY mean D", s.D.to_numpy(), f)
    sums[("P", f)] = (sm, ct)

out("\nSECONDARIES")
tests = []
for f in FAMS:
    r, _, _ = stat("S1 share(W0>=2)-share(W38>=2)", s.S1.to_numpy(), f)
    tests.append(("S1 " + f, r["p"]))
for f in FAMS:
    r, _, _ = stat("S2 mean W(0)-W(25)", s.S2.to_numpy(), f)
    tests.append(("S2 " + f, r["p"]))
for f in FAMS:
    r, _, _ = stat("S3 detected-only mean D", s.D.to_numpy(), f, mask=s.detected_all.to_numpy())
    res[("S3", f)] = r
    tests.append(("S3 " + f, r["p"]))
for f in FAMS:
    r, _, _ = stat("S4 same-defender mean D_same", s.S4.to_numpy(), f)
    res[("S4", f)] = r
    tests.append(("S4 " + f, r["p"]))
# S5
(a_sm, a_ct), (b_sm, b_ct) = sums[("P", FAMS[0])], sums[("P", FAMS[1])]
bd = boot(a_sm, a_ct) - boot(b_sm, b_ct)
loo = np.array([(a_sm.sum() - a_sm[g]) / (a_ct.sum() - a_ct[g]) - (b_sm.sum() - b_sm[g]) / (b_ct.sum() - b_ct[g]) for g in range(G)])
r5 = summarize("S5 mean D (catch-and-shoot) - mean D (dribble-created)", a_sm.sum() / a_ct.sum() - b_sm.sum() / b_ct.sum(), bd, loo,
               int(a_ct.sum() + b_ct.sum()))
tests.append(("S5 contrast", r5["p"]))

# BH across the nine tests
order = sorted(range(len(tests)), key=lambda i: tests[i][1])
m = len(tests)
kmax = 0
for rank, i in enumerate(order, 1):
    if tests[i][1] <= rank * 0.05 / m:
        kmax = rank
out(f"\nBENJAMINI-HOCHBERG q=0.05 over {m} tests (S1-S5)")
for rank, i in enumerate(order, 1):
    out(f"  rank {rank}: {tests[i][0]:<28} p={tests[i][1]:.4f} threshold={rank * 0.05 / m:.4f} reject={rank <= kmax}")

out("\nCOUNTS FOR SUBSETS")
for f in FAMS:
    g = s[s.family == f]
    out(f"{f}: sample={len(g)} S2(idx13&25 non-null)={int(g.S2.notna().sum())} "
        f"S3(all four frames shooter+defender isDetected==1)={int(g.detected_all.sum())} S4(same-defender non-null)={int(g.S4.notna().sum())}")
tot = len(s)
out(f"all sample shots with all four frames detected: {int(s.detected_all.sum())}/{tot}")

out("\nREADING FLAGS (S3/S4 vs primary: sign and 97.5% detection)")
for f in FAMS:
    p = res[("P", f)]
    for k in ("S3", "S4"):
        q = res[(k, f)]
        out(f"{f} {k}: sign_match={np.sign(q['est']) == np.sign(p['est'])} detected_match={q['detected'] == p['detected']} "
            f"(primary detected={p['detected']}, {k} detected={q['detected']})")
_fh.close()
