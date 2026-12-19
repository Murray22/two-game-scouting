"""Blind re-derivation of TWO_GAME_RECOVERY_SCOPE.md (resolutions R1-R11 from the verifier brief)."""
import json
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/raw/source/data"
SEED = 20261118
NBOOT = 2000
METRICS = ["T1", "T2", "T3", "T4", "T5", "T6"]

alias = pd.read_csv(DATA / "player_id_aliases.csv")
AMAP = dict(zip(alias.player_id.astype(int), alias.canonical_player_id.astype(int)))
canon = lambda p: AMAP.get(int(p), int(p))

# ---------------- season ----------------
def season_table(fname, xcol, ncols, label):
    d = pd.read_csv(DATA / "aggregates" / fname)
    d["cid"] = d.player_id.astype(int).map(canon)
    d["X"] = d[xcol] if isinstance(xcol, str) else d[xcol].sum(axis=1)
    d["N"] = d[ncols].sum(axis=1) if isinstance(ncols, list) else d[ncols]
    out, affected_multi, used_total = {}, 0, 0
    for cid, g in d.groupby("cid"):
        if len(g) > 1:
            affected_multi += 1
        tot = g[g.team_name == "total"]
        if len(tot):
            used_total += 1
            r = tot
        else:
            r = g
        out[cid] = (float(r.X.sum()), float(r.N.sum()))
    print(f"season {label}: rows={len(d)} canonical={len(out)} multi-row players={affected_multi} using total row={used_total}")
    return pd.DataFrame(out, index=["X", "N"]).T

SEAS = {
    "T1": season_table("acb_shotsaggregates_20252026.csv", "three_attempts", "attempts", "T1"),
    "T2": season_table("acb_drivesaggregates_20252026.csv", "direction_left_count", ["direction_left_count", "direction_right_count"], "T2"),
    "T3": season_table("acb_drivesaggregates_20252026.csv", "end_type_kickout_count", "total_drives", "T3"),
    "T4": season_table("acb_drivesaggregates_20252026.csv", "end_type_shot_near_basket_count", "total_drives", "T4"),
    "T5": season_table("acb_drivesaggregates_20252026.csv", "category_pick_count", "total_drives", "T5"),
    "T6": season_table("acb_picksaggregates_20252026.csv", "handler_total_picks", "possessions_played", "T6"),
}

# ---------------- tracked ----------------
games = sorted(p.name for p in (DATA / "matches").iterdir())
assert len(games) == 10
rosters = {}  # game -> {teamId: set(canon)}
trk = {}      # game -> {metric: {cid: [x, n]}}
def bump(dct, cid, x, n):
    v = dct.setdefault(cid, [0, 0]); v[0] += x; v[1] += n
for g in games:
    gd = json.load(open(DATA / "matches" / g / f"{g}_game_data.json"))
    rosters[g] = {gd[s]["teamId"]: {canon(p["playerId"]) for p in gd[s]["players"]} for s in ("homeTeam", "awayTeam")}
    ev = json.load(open(DATA / "matches" / g / f"{g}_dynamic_events.json"))
    m = {k: {} for k in METRICS}
    for s in ev["shots"]:
        if s.get("shooterId") is None: continue
        bump(m["T1"], canon(s["shooterId"]), int(bool(s["three"])), 1)
    for d in ev["drives"]:
        if d.get("ballhandlerId") is None: continue
        c = canon(d["ballhandlerId"])
        if d["direction"] in ("left", "right"):
            bump(m["T2"], c, int(d["direction"] == "left"), 1)
        bump(m["T3"], c, int(d["endType"] == "kickout"), 1)
        bump(m["T4"], c, int(d["endType"] == "shotNearBasket"), 1)
        bump(m["T5"], c, int(d["category"] == "pick"), 1)
    for p in ev["possessions"]:
        for c in {canon(q) for q in p["offPlayerIds"]}:
            bump(m["T6"], c, 0, 1)
    for k in ev["picks"]:
        if k.get("ballhandlerId") is None: continue
        bump(m["T6"], canon(k["ballhandlerId"]), 1, 0)
    trk[g] = m

def tracked_sum(gs):
    out = {k: {} for k in METRICS}
    for g in gs:
        for k in METRICS:
            for c, (x, n) in trk[g][k].items():
                bump(out[k], c, x, n)
    return out
TR = tracked_sum(games)
POOL = set().union(*[s for g in games for s in rosters[g].values()])
print("tracked pool (roster of any of 10 games):", len(POOL))
for k in METRICS:
    print(f"tracked {k}: players with n>=1: {sum(1 for v in TR[k].values() if v[1]>=1)}  total x={sum(v[0] for v in TR[k].values())} n={sum(v[1] for v in TR[k].values())}")

# ---------------- L_T, m_T ----------------
def fit_Lm(k, pool_excl=True):
    s = SEAS[k]
    sel = s[~s.index.isin(POOL)] if pool_excl else s
    L = sel.X.sum() / sel.N.sum()
    s20 = sel[sel.N >= 20]
    r = (s20.X / s20.N).values
    n = s20.N.values
    V = np.var(r, ddof=1) - np.mean(r * (1 - r) / n)
    if V <= 0:
        m = 1000.0
    else:
        m = L * (1 - L) / V - 1
    m = max(m, 0.0)
    return L, m, len(sel), len(s20), V
LM = {}
for k in METRICS:
    L, m, nsel, n20, V = fit_Lm(k)
    LM[k] = (L, m)
    print(f"{k}: L_T={L:.6f} m_T={m:.6f} Vbetween={V:.6g} players_not_tracked={nsel} with n>=20={n20}")

# ---------------- T6 rule ----------------
t6 = [(c, v) for c, v in TR["T6"].items() if v[1] >= 1 and c in SEAS["T6"].index]
inc6 = sum(1 for c, v in t6 if SEAS["T6"].loc[c, "X"] < v[0] or SEAS["T6"].loc[c, "N"] < v[1])
n_poss6 = sum(1 for c, v in TR["T6"].items() if v[1] >= 1)
print(f"T6 rule: players with tracked possessions={n_poss6}, with picks season row={len(t6)}, inconsistent={inc6}, frac={inc6/len(t6):.4f}")
T6_DROP = inc6 / len(t6) > 0.20
print("T6 dropped from primary:", T6_DROP)

# ---------------- pairs ----------------
def build_pairs(tr, lm, season=SEAS, chain=True, other_season=None, tag=""):
    rows, ch = [], {}
    for k in METRICS:
        s = season[k]
        c = dict(any=0, noseason=0, inconsistent=0, othern=0, kept=0)
        for cid, (x, n) in tr[k].items():
            if n < 1: continue
            c["any"] += 1
            if cid not in s.index: c["noseason"] += 1; continue
            X, N = s.loc[cid]
            if X < x or N < n: c["inconsistent"] += 1; continue
            if N - n < 20: c["othern"] += 1; continue
            c["kept"] += 1
            rows.append((k, cid, x, n, X, N))
        ch[k] = c
    df = pd.DataFrame(rows, columns=["k", "cid", "x", "n", "X", "N"])
    return df, ch

def add_est(df, LMd, sens=False):
    df = df.copy()
    L = df.k.map(lambda k: LMd[k][0]); m = df.k.map(lambda k: LMd[k][1])
    df["R"] = df.x / df.n
    df["L"] = L
    df["S"] = (df.x + m * L) / (df.n + m)
    df["T"] = df.X / df.N if sens else (df.X - df.x) / (df.N - df.n)
    for e in "RLS":
        df["e" + e] = (df[e] - df["T"]) ** 2
    return df

def sens_pairs(tr):
    rows = []
    for k in METRICS:
        s = SEAS[k]
        for cid, (x, n) in tr[k].items():
            if n < 1 or cid not in s.index: continue
            X, N = s.loc[cid]
            if N < 20: continue
            rows.append((k, cid, x, n, X, N))
    return pd.DataFrame(rows, columns=["k", "cid", "x", "n", "X", "N"])

def metric_mse(df, ks):
    out = {}
    for k in ks:
        g = df[df.k == k]
        if len(g): out[k] = tuple(g["e" + e].mean() for e in "RLS")
    return out

def D_of(df, ks):
    mm = metric_mse(df, ks)
    return float(np.mean([v[2] - min(v[0], v[1]) for v in mm.values()])) if mm else float("nan")

def boot(df, ks, seed=SEED, nb=NBOOT):
    players = np.array(sorted(df.cid.unique()))
    P = len(players)
    idx_of = {c: i for i, c in enumerate(players)}
    # per player per metric sums
    sums = {}
    for k in ks:
        g = df[df.k == k]
        a = np.zeros((P, 4))
        for r in g.itertuples():
            i = idx_of[r.cid]
            a[i] += (r.eR, r.eL, r.eS, 1)
        sums[k] = a
    rng = np.random.default_rng(seed)
    Ds = np.empty(nb)
    per = {k: np.full((nb, 3), np.nan) for k in ks}
    for b in range(nb):
        idx = rng.integers(0, P, size=P)
        vals = []
        for k in ks:
            t = sums[k][idx].sum(axis=0)
            if t[3] > 0:
                mse = t[:3] / t[3]
                per[k][b] = mse
                vals.append(mse[2] - min(mse[0], mse[1]))
        Ds[b] = np.mean(vals) if vals else np.nan
    se = np.nanstd(Ds, ddof=1)
    return Ds, se, np.nanpercentile(Ds, [2.5, 97.5]), per

KS = [k for k in METRICS if not (k == "T6" and T6_DROP)]
pairs, chain = build_pairs(TR, LM)
print("\nSAMPLE CHAIN (any tracked trial / no season row / inconsistent / other n<20 / kept)")
for k in METRICS:
    c = chain[k]; print(f"{k}: {c['any']} / {c['noseason']} / {c['inconsistent']} / {c['othern']} / {c['kept']}")
prim = pairs[pairs.k.isin(KS)]
tot_kept = len(prim)
n20 = sum(1 for k in KS if (prim.k == k).sum() >= 20)
print(f"total kept pairs in primary: {tot_kept}; metrics with 20+: {n20}; stop rule fires: {tot_kept<100 or n20<2}")
KS = [k for k in KS if (prim.k == k).sum() > 0]
print("metrics in D:", KS)

P = add_est(prim, LM)
mm = metric_mse(P, KS)
print("\nPER-METRIC MSE (R, L, S) and S beats R / beats L / ties(R) / ties(L)")
for k in KS:
    g = P[P.k == k]
    print(f"{k}: n={len(g)} R={mm[k][0]:.6f} L={mm[k][1]:.6f} S={mm[k][2]:.6f}  S<R {(g.eS<g.eR).sum()}  S<L {(g.eS<g.eL).sum()}  tieR {(g.eS==g.eR).sum()} tieL {(g.eS==g.eL).sum()}")
Dp = D_of(P, KS)
Ds, se, ci, per = boot(P, KS)
print(f"\nPRIMARY D = {Dp:.6f}  boot SE={se:.6f}  95% CI [{ci[0]:.6f}, {ci[1]:.6f}]  MDE=2.8*SE={2.8*se:.6f}  players={P.cid.nunique()}")
print("per-metric bootstrap CIs (MSE R / L / S):")
for k in KS:
    q = np.nanpercentile(per[k], [2.5, 97.5], axis=0)
    print(f"  {k}: R [{q[0,0]:.5f},{q[1,0]:.5f}] L [{q[0,1]:.5f},{q[1,1]:.5f}] S [{q[0,2]:.5f},{q[1,2]:.5f}]")
print("crossover (m_T):", {k: round(LM[k][1], 4) for k in METRICS})

# sensitivity
sp = sens_pairs(TR); sp = sp[sp.k.isin(KS)]
SP = add_est(sp, LM, sens=True)
Dsn = D_of(SP, KS)
Dss, sse, sci, _ = boot(SP, KS)
print(f"\nSENSITIVITY pairs per metric: { {k: int((SP.k==k).sum()) for k in KS} } players={SP.cid.nunique()}")
for k, v in metric_mse(SP, KS).items(): print(f"  {k}: R={v[0]:.6f} L={v[1]:.6f} S={v[2]:.6f}")
print(f"SENSITIVITY D = {Dsn:.6f}  SE={sse:.6f}  CI [{sci[0]:.6f}, {sci[1]:.6f}]  MDE={2.8*sse:.6f}")

# leave one game out
logo = []
print("\nLEAVE-ONE-GAME-OUT")
for g in games:
    tr9 = tracked_sum([x for x in games if x != g])
    pr, _ = build_pairs(tr9, LM)
    pr = pr[pr.k.isin(KS)]
    d = D_of(add_est(pr, LM), [k for k in KS if (pr.k == k).any()])
    logo.append(d); print(f"  drop {g}: pairs={len(pr)} D={d:.6f}")
print(f"LOGO min={min(logo):.6f} max={max(logo):.6f}")

# team choice
print("\nTEAM CHOICE (cells with tracked n >= max(m_T,1), all 10 games)")
counts = {}
for team in (1322, 1331, 1328):
    pl = set()
    for g in games:
        if team in rosters[g]: pl |= rosters[g][team]
    n_games = sum(1 for g in games if team in rosters[g])
    cnt = 0
    for k in KS:
        thr = max(LM[k][1], 1)
        for c in pl:
            v = TR[k].get(c)
            if v and v[1] >= thr: cnt += 1
    counts[team] = cnt
    print(f"  team {team}: games={n_games} roster players={len(pl)} cells={cnt}")
best = max(counts.values())
winners = [t for t, c in counts.items() if c == best]
print("winner:", 1328 if len(winners) > 1 and 1328 in winners else winners[0], "(tie among %s)" % winners if len(winners) > 1 else "")

# ---------------- skeptic checks (post hoc) ----------------
print("\n=== SKEPTIC CHECKS (post hoc) ===")
print("1. relative size MSE(S) / min(MSE R, MSE L) %")
for k in KS:
    v = mm[k]; print(f"  {k}: {100*v[2]/min(v[0],v[1]):.2f}%  (best naive = {'R' if v[0]<v[1] else 'L'})")
print("2. placebo: shuffle tracked (x,n) across kept pairs within metric, seed 1")
rng = np.random.default_rng(1)
Pl = P.copy()
for k in KS:
    ix = np.where(Pl.k.values == k)[0]
    perm = rng.permutation(len(ix))
    Pl.loc[Pl.index[ix], ["x", "n"]] = Pl.iloc[ix[perm]][["x", "n"]].values
Pl = Pl.reset_index(drop=True)
Pl["x"] = Pl.x.astype(float); Pl["n"] = Pl.n.astype(float)
Pl["S"] = (Pl.x + Pl.k.map(lambda k: LM[k][1]) * Pl.L) / (Pl.n + Pl.k.map(lambda k: LM[k][1]))
Pl["R"] = Pl.x / Pl.n
for e in "RS": Pl["e" + e] = (Pl[e] - Pl["T"]) ** 2
mp = metric_mse(Pl, KS)
for k in KS:
    print(f"  {k}: MSE(S_shuf)={mp[k][2]:.6f} MSE(L)={mp[k][1]:.6f} ratio={mp[k][2]/mp[k][1]:.4f}  (real S {mm[k][2]:.6f})")
print(f"  D with shuffled S = {D_of(Pl, KS):.6f}")
# 200-shuffle average for context
r2 = np.random.default_rng(1); dsh = []
base = P.reset_index(drop=True)
for _ in range(200):
    Q = base.copy()
    for k in KS:
        ix = np.where(Q.k.values == k)[0]
        pm = r2.permutation(len(ix))
        Q.loc[ix, ["x", "n"]] = base.loc[ix[pm], ["x", "n"]].values
    Q["x"] = Q.x.astype(float); Q["n"] = Q.n.astype(float)
    mk = Q.k.map(lambda k: LM[k][1])
    Q["S"] = (Q.x + mk * Q.L) / (Q.n + mk)
    Q["eS"] = (Q.S - Q["T"]) ** 2
    dsh.append(np.mean([Q.eS[Q.k == k].mean() - min(mm[k][0], mm[k][1]) for k in KS]))
print(f"  context: D with shuffled S over 200 shuffles (R,L unchanged): mean={np.mean(dsh):.6f} min={np.min(dsh):.6f} max={np.max(dsh):.6f}  (real D {Dp:.6f})")
print("3a. T6 out (T1-T5 only)")
ks5 = [k for k in KS if k != "T6"]
d5 = D_of(P, ks5); _, s5, c5, _ = boot(P[P.k.isin(ks5)], ks5)
print(f"  D={d5:.6f} CI [{c5[0]:.6f},{c5[1]:.6f}] SE={s5:.6f}")
print("3b. tracked n >= 10 only")
P10 = P[P.n >= 10]
k10 = [k for k in KS if (P10.k == k).any()]
d10 = D_of(P10, k10); _, s10, c10, _ = boot(P10, k10)
print(f"  pairs per metric { {k: int((P10.k==k).sum()) for k in k10} }  D={d10:.6f} CI [{c10[0]:.6f},{c10[1]:.6f}]")
for k, v in metric_mse(P10, k10).items(): print(f"    {k}: R={v[0]:.6f} L={v[1]:.6f} S={v[2]:.6f}")
print("4. L_T, m_T fitted on ALL season players")
LMa = {}
for k in METRICS:
    L, m, *_ = fit_Lm(k, pool_excl=False); LMa[k] = (L, m)
    print(f"  {k}: L={L:.6f} m={m:.4f}  (pool-excl L={LM[k][0]:.6f} m={LM[k][1]:.4f})")
Pa = add_est(prim, LMa)
da = D_of(Pa, KS); _, sa, ca, _ = boot(Pa, KS)
print(f"  D={da:.6f} CI [{ca[0]:.6f},{ca[1]:.6f}] SE={sa:.6f}")
for k, v in metric_mse(Pa, KS).items(): print(f"    {k}: R={v[0]:.6f} L={v[1]:.6f} S={v[2]:.6f}")
