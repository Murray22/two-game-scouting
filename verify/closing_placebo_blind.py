"""Blind rebuild of CLOSING_PLACEBO_SCOPE.md numbers. Writes a cache of per-shot detail for the skeptic script."""
import sys, pickle, os
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from basketball_shot_trace.dataset import build_jumper_dataset, family_of, frames_for_game, event_bundle, list_games
from basketball_shot_trace.shot_trace import build_trace, player_positions, nearest_defender_distance, point_distance, PRE_FRAMES

SRC = ROOT / "data/raw/source"
TRK = ROOT / "data/raw/tracking"
CACHE = Path.home() / ".cache/basketball-closing_placebo-blind"
CACHE.mkdir(parents=True, exist_ok=True)
CP = CACHE / "shots.pkl"
FAMS = ["catch-and-shoot", "dribble-created"]
IDX = [0, 12, 38, 50]


def extract():
    rows = []
    for gi, gid in enumerate(list_games(SRC)):
        b = event_bundle(SRC, gid)
        shots = pd.DataFrame(b["shots"])
        jumpers = shots[shots.shotType.eq("jumper")].copy()
        chances = pd.DataFrame(b["chances"]).set_index("id")
        wanted = set()
        for s in jumpers.itertuples():
            wanted.update(range(int(s.startFrame) - PRE_FRAMES, int(s.startFrame) + 1))
        frames = frames_for_game(TRK / f"{gid}_tracking_data.jsonl.gz", wanted)
        for s in jumpers.itertuples():
            rel = int(s.startFrame)
            ch = chances.loc[s.chanceId] if s.chanceId in chances.index else None
            defs = set(ch["defPlayerIds"]) if ch is not None else set()
            tr = build_trace(s.id, s.shooterId, rel, frames, defs)
            per = []  # per frame: dict or None
            for k in range(PRE_FRAMES + 1):
                fr = frames.get(rel - PRE_FRAMES + k)
                if fr is None:
                    per.append(None); continue
                pos = player_positions(fr)
                players = (fr.get("homePlayers") or []) + (fr.get("awayPlayers") or [])
                det = {p["playerId"]: p.get("isDetected") for p in players}
                sh = pos.get(s.shooterId)
                dpos = {p: q for p, q in pos.items() if p in defs}
                nd = nearest_defender_distance(sh, dpos) if sh is not None else None
                per.append(dict(shooter=sh, shooter_det=det.get(s.shooterId), nd_id=nd[0] if nd else None,
                                nd_pos=dpos[nd[0]] if nd else None, nd_det=det.get(nd[0]) if nd else None,
                                dpos=dpos))
            rows.append(dict(gameIdx=gi, gameId=gid, shotId=s.id, shooterId=s.shooterId,
                             family=family_of(bool(s.catchAndShoot), s.complexShotType),
                             cst=s.complexShotType, d=tr.distance, per=per))
    return rows


if CP.exists():
    rows = pickle.load(open(CP, "rb"))
else:
    rows = extract()
    pickle.dump(rows, open(CP, "wb"))

# cross-check against shared dataset
ds = build_jumper_dataset(SRC, TRK)
print("jumper dataset rows", len(ds), "my rows", len(rows))
assert len(ds) == len(rows)
for i, (r, t) in enumerate(zip(rows, ds.itertuples())):
    assert r["shotId"] == t.shotId and r["family"] == t.family
    assert all((a is None and b is None) or (a is not None and b is not None and abs(a - b) < 1e-9)
               for a, b in zip(r["d"], t.distance_trace)), i
print("extraction matches build_jumper_dataset exactly (shot order, family, distance_trace)")

games = list_games(SRC)
print("games", games)
# ---------- sample chain
print("\n== SAMPLE CHAIN ==")
print("all jump shots", len(rows), "by family", pd.Series([r["family"] for r in rows]).value_counts().to_dict())
fam = [r for r in rows if r["family"] in FAMS]
print("family in {c&s, dribble}", len(fam), {f: sum(r["family"] == f for r in fam) for f in FAMS})
def nn(r, ix): return all(r["d"][i] is not None for i in ix)
S = [r for r in fam if nn(r, IDX)]
print("non-null at 0,12,38,50", len(S), {f: sum(r["family"] == f for r in S) for f in FAMS})
for r in S:
    d = r["d"]
    r["W0"] = d[38] - d[50]; r["W38"] = d[0] - d[12]; r["D"] = r["W0"] - r["W38"]
    r["W25"] = d[13] - d[25] if (d[13] is not None and d[25] is not None) else None

NG = 10
rng = np.random.default_rng(20261009)
BOOT = np.stack([rng.integers(0, 10, size=10) for _ in range(2000)])  # (2000,10)


def pooled_boot(rs, val):
    """rs: list of shot dicts, val: callable -> float. returns (point, boot array)."""
    s = np.zeros(NG); c = np.zeros(NG)
    for r in rs:
        s[r["gameIdx"]] += val(r); c[r["gameIdx"]] += 1
    return s, c

def stat(rs, val):
    s, c = pooled_boot(rs, val)
    n = c.sum(); point = s.sum() / n if n else np.nan
    num = s[BOOT].sum(1); den = c[BOOT].sum(1)
    with np.errstate(invalid="ignore", divide="ignore"):
        b = num / den
    loo = [ (s.sum() - s[g]) / (c.sum() - c[g]) for g in range(NG) if c.sum() - c[g] > 0]
    return dict(n=int(n), est=point, boot=b, loo=loo)

def summ(res):
    b = res["boot"]; b = b[~np.isnan(b)]
    se = b.std(ddof=1)
    lo975, hi975 = np.percentile(b, [1.25, 98.75]); lo95, hi95 = np.percentile(b, [2.5, 97.5])
    return dict(se=se, mde=2.8 * se, ci975=(lo975, hi975), ci95=(lo95, hi95), nb=len(b))

def pval(b):
    b = b[~np.isnan(b)]
    le = np.mean(b <= 0); ge = np.mean(b >= 0)
    return min(1.0, max(2 * min(le, ge), 1 / 2000))

def excl0(ci): return ci[0] > 0 or ci[1] < 0

def fmt(x): return f"{x:.4f}"

results = {}
print("\n== PRIMARIES ==")
for f in FAMS:
    rs = [r for r in S if r["family"] == f]
    res = stat(rs, lambda r: r["D"]); sm = summ(res)
    w0 = np.mean([r["W0"] for r in rs]); w38 = np.mean([r["W38"] for r in rs])
    det = excl0(sm["ci975"])
    print(f"{f}: n={res['n']} meanD={fmt(res['est'])} SE={fmt(sm['se'])} MDE={fmt(sm['mde'])} "
          f"CI97.5=({fmt(sm['ci975'][0])},{fmt(sm['ci975'][1])}) CI95=({fmt(sm['ci95'][0])},{fmt(sm['ci95'][1])}) "
          f"LOGO min={fmt(min(res['loo']))} max={fmt(max(res['loo']))} verdict={'DETECTED' if det else 'NOT DETECTED'}")
    print(f"   mean W(0)={fmt(w0)} mean W(38)={fmt(w38)} (diff {fmt(w0-w38)}); median W0={np.median([r['W0'] for r in rs]):.4f}; "
          f"LOGO values {[round(x,3) for x in res['loo']]}")
    results[f] = res

# secondaries
print("\n== SECONDARIES ==")
tests = []  # (label, n, est, ci975, p)
def run(label, rs, val):
    res = stat(rs, val); sm = summ(res); p = pval(res["boot"])
    print(f"{label}: n={res['n']} est={fmt(res['est'])} CI97.5=({fmt(sm['ci975'][0])},{fmt(sm['ci975'][1])}) CI95=({fmt(sm['ci95'][0])},{fmt(sm['ci95'][1])}) p={p:.4f} excl0(97.5)={excl0(sm['ci975'])}")
    tests.append((label, res["n"], res["est"], sm["ci975"], p, res["boot"]))
    return res

for f in FAMS:
    rs = [r for r in S if r["family"] == f]
    run(f"S1 share {f}", rs, lambda r: float(r["W0"] >= 2.0) - float(r["W38"] >= 2.0))
    print(f"   share W0>=2: {np.mean([r['W0']>=2.0 for r in rs]):.4f}  share W38>=2: {np.mean([r['W38']>=2.0 for r in rs]):.4f}")
for f in FAMS:
    rs = [r for r in S if r["family"] == f and r["W25"] is not None]
    print(f"   S2 {f}: n with 13 and 25 non-null = {len(rs)}")
    run(f"S2 nearer placebo {f}", rs, lambda r: r["W0"] - r["W25"])
# S3
def s3_ok(r):
    for i in IDX:
        p = r["per"][i]
        if p is None or p["shooter_det"] != 1 or p["nd_det"] != 1: return False
    return True
for f in FAMS:
    rs0 = [r for r in S if r["family"] == f]
    rs = [r for r in rs0 if s3_ok(r)]
    print(f"   S3 {f}: qualifying {len(rs)} of {len(rs0)}")
    run(f"S3 detected-only D {f}", rs, lambda r: r["D"])
# S4
def same_d(r, i):
    p = r["per"][i]; q = r["per"][50]
    if p is None or q is None or q["nd_id"] is None: return None
    sh = p["shooter"]; dd = p["dpos"].get(q["nd_id"])
    if sh is None or dd is None: return None
    return point_distance(sh, dd)
for r in S:
    ds_ = [same_d(r, i) for i in IDX]
    r["same"] = ds_
    r["Dsame"] = None if any(x is None for x in ds_) else (ds_[2] - ds_[3]) - (ds_[0] - ds_[1])
for f in FAMS:
    rs0 = [r for r in S if r["family"] == f]
    rs = [r for r in rs0 if r["Dsame"] is not None]
    print(f"   S4 {f}: non-null {len(rs)} of {len(rs0)}")
    run(f"S4 same-defender D {f}", rs, lambda r: r["Dsame"])
# S5
b0 = results[FAMS[0]]["boot"] - results[FAMS[1]]["boot"]
est5 = results[FAMS[0]]["est"] - results[FAMS[1]]["est"]
lo, hi = np.percentile(b0, [1.25, 98.75]); lo95, hi95 = np.percentile(b0, [2.5, 97.5])
p5 = pval(b0)
print(f"S5 contrast c&s - dribble: est={fmt(est5)} CI97.5=({fmt(lo)},{fmt(hi)}) CI95=({fmt(lo95)},{fmt(hi95)}) p={p5:.4f}")
tests.append(("S5 contrast", None, est5, (lo, hi), p5, b0))

# BH
ps = np.array([t[4] for t in tests]); m = len(ps)
order = np.argsort(ps); kmax = -1
for rank, ix in enumerate(order, 1):
    if ps[ix] <= 0.05 * rank / m: kmax = rank
sig = {order[i] for i in range(kmax)} if kmax > 0 else set()
print("\n== BH (q=0.05, 9 tests) ==")
for i, t in enumerate(tests):
    rank = int(np.where(order == i)[0][0]) + 1
    print(f"{t[0]}: n={t[1]} est={fmt(t[2])} CI97.5=({fmt(t[3][0])},{fmt(t[3][1])}) p={t[4]:.4f} rank={rank} thresh={0.05*rank/m:.4f} BH={'REJECT' if i in sig else 'no'}")
print("S3/S4 detection by 97.5% CI criterion:")
for t in tests:
    if t[0].startswith(("S3", "S4")): print(" ", t[0], "excludes 0:", excl0(t[3]))
