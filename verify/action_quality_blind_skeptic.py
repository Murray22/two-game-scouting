"""POST HOC skeptic checks on the ACTION_QUALITY primary and DRV_SELF (run after the blind numbers were committed).
Imports the blind rebuild. stdout also saved to verify/action_quality_blind_skeptic_raw.txt."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sp = importlib.util.spec_from_file_location("aqb", HERE / "action_quality_blind.py")
m = importlib.util.module_from_spec(sp)
sys.modules["aqb"] = m
sp.loader.exec_module(m)
log = m.log


def logo(model, games, col):
    out = []
    pos = model.cols.index(col)
    for g in games:
        idx = np.where(model.g != g)[0]
        b = model.fit(idx)
        out.append(np.nan if b is None else b[pos])
    return np.array(out)


def shot_boot(model, cols, seed=m.SEED):
    rng = np.random.default_rng(seed)
    n = len(model.g)
    pos = [model.cols.index(c) for c in cols]
    arr = np.full((m.NDRAW, len(cols)), np.nan)
    nf = 0
    for i in range(m.NDRAW):
        b = model.fit(rng.integers(0, n, n))
        if b is None:
            nf += 1
        else:
            arr[i] = b[pos]
    full = model.fit(np.arange(n))[pos]
    return m.summarise(full, arr, nf), nf


def main():
    games, tabs = m.load_tables()
    chain = m.build_chain(tabs, hops=2)
    events = m.build_events(tabs)
    draws = m.make_draws(len(games))
    sh, counts, s3, fin = m.final_sample(tabs, chain, events)
    fin = fin.reset_index()
    G = m.group_dummies(fin)
    fam = {f: (fin.label == f).astype(float).to_numpy() for f in m.ALL_FAMS}
    log("POST HOC skeptic checks (after commits a36a0f2 and 9ee59a5)")

    # ---- 1 DRV_SELF
    log("=== 1. DRV_SELF robustness (S1 family model, game bootstrap, same draws) ===")
    m1 = m.build_model(fin, fam)
    r, nf, _ = m.run(m1, ["DRV_SELF"], games, draws, "")
    log("baseline S1 DRV_SELF:", m.fmt(r[0]), "failed", nf)
    mc = m.build_model(fin, fam, extra={"closestDefDist": fin.closestDefDist.to_numpy()})
    r, nf, _ = m.run(mc, ["DRV_SELF"], games, draws, "")
    log("+ closestDefDist:", m.fmt(r[0]), "failed", nf)
    for nm, mask in [("layup-only", fin.complexShotType.eq("layup")), ("two-pointers only", fin.three.eq(False) | fin.three.eq(0))]:
        sub = fin[mask.to_numpy()].reset_index(drop=True)
        vc = sub.label.value_counts()
        fams = {f: (sub.label == f).astype(float).to_numpy() for f in m.ALL_FAMS}
        log(f"{nm}: n {len(sub)}; labels { {k:int(v) for k,v in vc.items()} }")
        ms = m.build_model(sub, fams)
        r, nf, _ = m.run(ms, ["DRV_SELF"], games, draws, "")
        log(f"  {nm} DRV_SELF (7 families):", m.fmt(r[0]), "failed", nf, f"({nf/m.NDRAW:.1%})")
        # simpler: DRV_SELF + all other labelled shots as one dummy
        rest = (~sub.label.isin(["NONE", "DRV_SELF"])).astype(float).to_numpy()
        ms2 = m.build_model(sub, {"DRV_SELF": fams["DRV_SELF"], "REST": rest})
        r2, nf2, _ = m.run(ms2, ["DRV_SELF"], games, draws, "")
        log(f"  {nm} DRV_SELF (DRV_SELF + one REST dummy):", m.fmt(r2[0]), "failed", nf2)
        lg = logo(ms2, games, "DRV_SELF")
        log(f"  {nm} leave-one-game-out (REST version): min {np.nanmin(lg):+.2f} max {np.nanmax(lg):+.2f}")
    lg = logo(m1, games, "DRV_SELF")
    log("DRV_SELF leave-one-game-out by game", dict(zip(games, np.round(lg, 2))), f"range [{np.nanmin(lg):+.2f}, {np.nanmax(lg):+.2f}]")
    # unadjusted means by label, descriptive
    log("unadjusted mean shotQuality: DRV_SELF %.2f, NONE %.2f" % (fin[fin.label == 'DRV_SELF'].shotQuality.mean(), fin[fin.label == 'NONE'].shotQuality.mean()))
    log("DRV_SELF shot types:", fin[fin.label == 'DRV_SELF'].complexShotType.value_counts().to_dict(),
        "three:", int(fin[fin.label == 'DRV_SELF'].three.sum()))
    log("NONE shot types:", fin[fin.label == 'NONE'].complexShotType.value_counts().to_dict())

    # ---- 2 makes
    log("=== 2. DRV_SELF in makes: logistic made ~ BASE + 7 family dummies ===")
    ml = m.build_model(fin, fam, kind="logit")
    r, nf, _ = m.run(ml, ["DRV_SELF"], games, draws, "")
    r = r[0]
    log(f"log-odds {m.fmt(r, 3)}; OR {np.exp(r['est']):.3f} [{np.exp(r['lo']):.3f}, {np.exp(r['hi']):.3f}]; MDE log-odds {r['mde']:.3f} "
        f"-> OR {np.exp(r['mde']):.3f} (or {np.exp(-r['mde']):.3f}); failed {nf}")
    log("made rate DRV_SELF %.3f, NONE %.3f" % (fin[fin.label == 'DRV_SELF'].outcome.mean(), fin[fin.label == 'NONE'].outcome.mean()))

    # ---- 3 NONE composition
    log("=== 3. NONE composition: drop NONE shots from chances started by a live-ball turnover (chance startType TO) ===")
    allsh, _, _, _ = m.final_sample(tabs, chain, events)
    log("full 1,459: NONE", int((allsh.label == 'NONE').sum()), "of which startType TO", int(((allsh.label == 'NONE') & (allsh.startType == 'TO')).sum()),
        "(spec says 74)")
    log("startType of final-sample NONE:", fin[fin.label == 'NONE'].startType.value_counts().to_dict())
    drop = (fin.label == "NONE") & (fin.startType == "TO")
    f3 = fin[~drop].reset_index(drop=True)
    g3 = m.group_dummies(f3)
    log(f"dropped {int(drop.sum())} NONE shots; NONE left {int((f3.label=='NONE').sum())}")
    r, nf, _ = m.run(m.build_model(f3, g3), ["ACT"], games, draws, "")
    log("gamma_ACT without turnover-start NONE:", m.fmt(r[0]), "failed", nf, "(primary -1.23 [-4.14, +1.65])")
    # also: mean quality of TO NONE vs other NONE
    log("unadjusted NONE mean shotQuality: TO-start %.2f vs other %.2f" % (fin[drop].shotQuality.mean(), fin[(fin.label == 'NONE') & ~drop].shotQuality.mean()))

    # ---- 4 shot-level bootstrap
    log("=== 4. Shot-level (non-clustered) bootstrap, 2,000 draws, seed %d ===" % m.SEED)
    mp = m.build_model(fin, G)
    rs_, nf = shot_boot(mp, ["ACT"]); rs = rs_[0]
    log("primary shot-level:", m.fmt(rs), "failed", nf)
    cl, _, _ = m.run(mp, ["ACT"], games, draws, "")
    log("primary game-clustered: ", m.fmt(cl[0]), f"; width ratio shot/game {(rs['hi']-rs['lo'])/(cl[0]['hi']-cl[0]['lo']):.2f}")
    res, nf = shot_boot(m1, ["DRV_SELF"])
    log("DRV_SELF shot-level:", m.fmt(res[0]), "failed", nf)
    cl, _, _ = m.run(m1, ["DRV_SELF"], games, draws, "")
    log("DRV_SELF game-clustered:", m.fmt(cl[0]), f"; width ratio shot/game {(res[0]['hi']-res[0]['lo'])/(cl[0]['hi']-cl[0]['lo']):.2f}")

    # ---- 5 LOGO primary
    log("=== 5. Leave-one-game-out gamma_ACT ===")
    lg = logo(mp, games, "ACT")
    log("by game", dict(zip(games, np.round(lg, 2))), f"range [{lg.min():+.2f}, {lg.max():+.2f}]")


if __name__ == "__main__":
    class Tee:
        def __init__(self, *s): self.s = s
        def write(self, x):
            for f in self.s: f.write(x)
        def flush(self):
            for f in self.s: f.flush()
    with open(HERE / "action_quality_blind_skeptic_raw.txt", "w") as fh:
        sys.stdout = Tee(sys.__stdout__, fh)
        main()
        sys.stdout = sys.__stdout__
