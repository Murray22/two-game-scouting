"""POST HOC skeptic checks on closing_placebo (not pre-registered). Needs the cache written by closing_placebo_blind.py."""
import pickle, math
from pathlib import Path
import numpy as np

CP = Path.home() / ".cache/basketball-closing_placebo-blind/shots.pkl"
rows = pickle.load(open(CP, "rb"))
FAMS = ["catch-and-shoot", "dribble-created"]
NG = 10
rng = np.random.default_rng(20261009)
BOOT = np.stack([rng.integers(0, 10, size=10) for _ in range(2000)])

def ok(r, ix): return all(r["d"][i] is not None for i in ix)

def stat(rs, val):
    s = np.zeros(NG); c = np.zeros(NG)
    for r in rs:
        s[r["gameIdx"]] += val(r); c[r["gameIdx"]] += 1
    n = c.sum()
    num = s[BOOT].sum(1); den = c[BOOT].sum(1)
    with np.errstate(invalid="ignore", divide="ignore"):
        b = num / den
    b = b[~np.isnan(b)]
    return int(n), s.sum() / n, b

def ci(b, lvl=95):
    a = (100 - lvl) / 2
    return np.percentile(b, [a, 100 - a])

def line(label, rs, val):
    n, est, b = stat(rs, val)
    c95 = ci(b); c975 = ci(b, 97.5)
    print(f"{label}: n={n} est={est:+.4f} cluster95=({c95[0]:+.4f},{c95[1]:+.4f}) cluster97.5=({c975[0]:+.4f},{c975[1]:+.4f})")
    return est, b

fam = [r for r in rows if r["family"] in FAMS]
d = lambda r, i: r["d"][i]

print("=== 1. Placebo dependence (POST HOC): mean W(0) - W(k), k = 13, 25, 38; common sample non-null at 0,12,13,25,37,38,50")
need = [0, 12, 13, 25, 37, 38, 50]
for f in FAMS:
    rs = [r for r in fam if r["family"] == f and ok(r, need)]
    print(f"-- {f}: common sample n={len(rs)}")
    line("  W(0) mean", rs, lambda r: d(r, 38) - d(r, 50))
    for k in (13, 25, 38):
        line(f"  W(0)-W({k}) [W({k})=d[{38-k}]-d[{50-k}]]", rs, lambda r, k=k: (d(r, 38) - d(r, 50)) - (d(r, 38 - k) - d(r, 50 - k)))
        line(f"    W({k}) mean", rs, lambda r, k=k: d(r, 38 - k) - d(r, 50 - k))

print("\n=== 2. Dribble subtype (POST HOC): primary D by complexShotType within dribble-created")
dr = [r for r in fam if r["family"] == "dribble-created" and ok(r, [0, 12, 38, 50])]
for t in ["dribblePullUp", "stepback", "shakeAndRaise", "offMove"]:
    rs = [r for r in dr if r["cst"] == t]
    if not rs: print(t, "n=0"); continue
    gs = len({r["gameIdx"] for r in rs})
    line(f"  {t} (games {gs})", rs, lambda r: (d(r, 38) - d(r, 50)) - (d(r, 0) - d(r, 12)))
    print(f"     mean W(0)={np.mean([d(r,38)-d(r,50) for r in rs]):+.3f} mean W(38)={np.mean([d(r,0)-d(r,12) for r in rs]):+.3f}")
print("  all dribble:", len(dr), "n by type", {t: sum(r['cst']==t for r in dr) for t in set(r['cst'] for r in dr)})

print("\n=== 3. Who moves (POST HOC): per-window defender vs shooter motion on primary sample")
def dist(a, b): return math.hypot(a[0]-b[0], a[1]-b[1])
def decomp(r, s, e):
    ps, pe = r["per"][s], r["per"][e]
    S_e, D_s, D_e = pe["shooter"], ps["nd_pos"], pe["nd_pos"]
    d_s = dist(ps["shooter"], D_s); d_e = dist(S_e, D_e)
    def_part = dist(S_e, D_s) - d_e         # defender moves D_s -> D_e, shooter held at S_e
    shoot_part = d_s - dist(S_e, D_s)       # the rest
    return d_s - d_e, def_part, shoot_part
for f in FAMS:
    rs = [r for r in fam if r["family"] == f and ok(r, [0, 12, 38, 50])]
    print(f"-- {f} n={len(rs)}")
    for name, (s, e) in {"final 38->50": (38, 50), "placebo 0->12": (0, 12)}.items():
        arr = np.array([decomp(r, s, e) for r in rs])
        print(f"  {name}: total {arr[:,0].mean():+.3f} = defender {arr[:,1].mean():+.3f} + shooter {arr[:,2].mean():+.3f}")
    a1 = np.array([decomp(r, 38, 50) for r in rs]); a0 = np.array([decomp(r, 0, 12) for r in rs])
    print(f"  D parts: defender {np.mean(a1[:,1]-a0[:,1]):+.3f}, shooter {np.mean(a1[:,2]-a0[:,2]):+.3f}")
    line("  defender part of D", rs, lambda r: decomp(r, 38, 50)[1] - decomp(r, 0, 12)[1])
    line("  shooter part of D", rs, lambda r: decomp(r, 38, 50)[2] - decomp(r, 0, 12)[2])

print("\n=== 4. 8-frame windows (POST HOC): D8 = (d[42]-d[50]) - (d[4]-d[12]); non-null at 4,12,42,50")
for f in FAMS:
    rs = [r for r in fam if r["family"] == f and ok(r, [4, 12, 42, 50])]
    line(f"  {f}", rs, lambda r: (d(r, 42) - d(r, 50)) - (d(r, 4) - d(r, 12)))
    print(f"     mean W8(0)={np.mean([d(r,42)-d(r,50) for r in rs]):+.3f} mean W8(38)={np.mean([d(r,4)-d(r,12) for r in rs]):+.3f}")

print("\n=== 5. Clustering (POST HOC): shot-level bootstrap vs game-clustered, primary D")
rng2 = np.random.default_rng(20261009)
for f in FAMS:
    rs = [r for r in fam if r["family"] == f and ok(r, [0, 12, 38, 50])]
    D = np.array([(d(r, 38) - d(r, 50)) - (d(r, 0) - d(r, 12)) for r in rs])
    n_, est, b = stat(rs, lambda r: (d(r, 38) - d(r, 50)) - (d(r, 0) - d(r, 12)))
    sb = np.array([D[rng2.integers(0, len(D), size=len(D))].mean() for _ in range(2000)])
    print(f"  {f}: n={len(D)} est={D.mean():+.4f}")
    print(f"    game-clustered 95%=({ci(b)[0]:+.4f},{ci(b)[1]:+.4f}) 97.5%=({ci(b,97.5)[0]:+.4f},{ci(b,97.5)[1]:+.4f}) SE={b.std(ddof=1):.4f}")
    print(f"    shot-level     95%=({ci(sb)[0]:+.4f},{ci(sb)[1]:+.4f}) 97.5%=({ci(sb,97.5)[0]:+.4f},{ci(sb,97.5)[1]:+.4f}) SE={sb.std(ddof=1):.4f}")
    # per-game means, to show between-game spread
    pg = {g: np.mean([x for x, r in zip(D, rs) if r['gameIdx'] == g]) for g in range(NG)}
    print("    per-game mean D:", {g: round(v, 2) for g, v in pg.items()})
