"""Blind rebuild of ACTION_QUALITY_SCOPE.md (commit db797be) from the written spec only.

Uses only numpy, pandas. Reads raw dynamic-event JSON under data/raw/source. Writes stdout also to
verify/action_quality_blind_raw.txt.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "raw" / "source"
OUT_RAW = ROOT / "verify" / "action_quality_blind_raw.txt"
SEED = 20261009
NDRAW = 2000
HOOP_X = -40.75
PRIORITY = ["OBS", "HAND", "PNR", "DRV_KICK", "DRV_SELF", "ISO", "POST"]
ACT_FAMS = ["PNR", "OBS", "DRV_KICK", "HAND"]
OTHER_FAMS = ["DRV_SELF", "ISO", "POST"]
ALL_FAMS = ["PNR", "OBS", "HAND", "DRV_KICK", "DRV_SELF", "ISO", "POST"]
SHOT_TYPE_MAP = {
    "catchAndShoot": "CS", "offMove": "OFFMOVE", "dribblePullUp": "PULLUP",
    "stepback": "SIDESTEP", "shakeAndRaise": "SIDESTEP", "layup": "LAYUP", "floater": "FLOATER",
    "hook": "POSTMISC", "postFadeaway": "POSTMISC", "leaner": "POSTMISC", "heave": "POSTMISC",
    "dunk": "RIMOTHER", "lob": "RIMOTHER", "tip": "RIMOTHER",
}
DUMMIES = ["CS", "OFFMOVE", "PULLUP", "SIDESTEP", "FLOATER", "POSTMISC", "RIMOTHER"]


def log(*a):
    print(*a, flush=True)


# ---------------------------------------------------------------- data
def load_tables():
    games = sorted(int(g["id"]) for g in json.loads((SOURCE / "data" / "matches.json").read_text()))
    T = {}
    for g in games:
        b = json.loads((SOURCE / "data" / "matches" / str(g) / f"{g}_dynamic_events.json").read_text())
        for k in ["shots", "touches", "passes", "picks", "drives", "handoffs", "off_ball_screens",
                  "isolations", "posts", "closeouts", "chances"]:
            T.setdefault(k, []).append(pd.DataFrame(b[k]))
    return games, {k: pd.concat(v, ignore_index=True) for k, v in T.items()}


# ---------------------------------------------------------------- chain / events
def build_chain(tabs, hops=1):
    """Return dict shot_id -> list [T0, T-1, (T-2)] touch ids (None where absent)."""
    sh, tc, ps = tabs["shots"], tabs["touches"], tabs["passes"]
    tinfo = tc.set_index("id")[["playerId", "startFrame", "chanceId"]]
    pc = ps[ps.complete.astype(bool)].copy()
    pc["rid"] = pc.receiverId
    by_chance = {c: d for c, d in pc.groupby("chanceId")}

    def prev_touch(touch_id, chance_id):
        if touch_id is None or touch_id not in tinfo.index:
            return None
        pl, sf = tinfo.loc[touch_id, "playerId"], tinfo.loc[touch_id, "startFrame"]
        d = by_chance.get(chance_id)
        if d is None:
            return None
        d = d[(d.rid == pl) & (d.touchId != touch_id)]  # a touch cannot be its own predecessor
        if d.empty:
            return None
        gap = (d.endFrame - sf).abs()
        d = d[gap <= 5].assign(gap=gap[gap <= 5])
        if d.empty:
            return None
        d = d.sort_values(["gap", "startFrame"], ascending=[True, False])
        t = d.iloc[0].touchId
        return t if isinstance(t, str) else None

    chain = {}
    for r in sh.itertuples():
        t0 = r.touchId if isinstance(r.touchId, str) else None
        ch = [t0]
        cur = t0
        for _ in range(hops):
            cur = prev_touch(cur, r.chanceId) if cur is not None else None
            ch.append(cur)
        chain[r.id] = ch
    return chain


def build_events(tabs):
    """Long table of qualifying-event candidates: kind, touch id, chance, ref frame, extra."""
    rows = []

    def add(df, kind, ref, touchcols):
        for r in df.itertuples():
            for tc_ in touchcols:
                t = getattr(r, tc_)
                if isinstance(t, str):
                    rows.append((kind, t, r.chanceId, float(getattr(r, ref)), r.id, getattr(r, "bhrDefType", None), tc_))

    add(tabs["picks"], "PNR", "frame", ["touchId"])
    add(tabs["handoffs"], "HAND", "frame", ["touchId"])
    add(tabs["off_ball_screens"], "OBS", "frame", ["touchId", "scrTouchId"])
    add(tabs["isolations"], "ISO", "startFrame", ["touchId"])
    add(tabs["posts"], "POST", "startFrame", ["touchId"])
    add(tabs["drives"], "DRIVE", "startFrame", ["touchId"])
    return pd.DataFrame(rows, columns=["kind", "touch", "chance", "ref", "evid", "bhr", "via"])


def assign_labels(tabs, chain, events, window=200, drive_t2_kick=False, hops=1):
    """Label per shot. Returns DataFrame indexed by shot id: label (family/NONE/NO_TOUCH),
    fams (set of qualifying families), pick_bhr (bhrDefType of labelled pick)."""
    ev_by_touch = {t: d for t, d in events.groupby("touch")}
    out = {}
    for r in tabs["shots"].itertuples():
        ch = chain[r.id][: hops + 1]
        if ch[0] is None:
            out[r.id] = ("NO_TOUCH", frozenset(), None, 0)
            continue
        cands = []  # (frame, family, bhr)
        for hop, t in enumerate(ch):
            if t is None or t not in ev_by_touch:
                continue
            d = ev_by_touch[t]
            d = d[d.chance == r.chanceId]
            for e in d.itertuples():
                gap = r.startFrame - e.ref
                if not (0 < gap <= window):
                    continue
                if e.kind == "DRIVE":
                    fam = "DRV_SELF" if hop == 0 else "DRV_KICK"
                    if hop == 2 and not drive_t2_kick:
                        continue
                else:
                    fam = e.kind
                cands.append((e.ref, fam, e.bhr))
        if not cands:
            out[r.id] = ("NONE", frozenset(), None, 0)
            continue
        mx = max(c[0] for c in cands)
        top = [c for c in cands if c[0] == mx]
        fam = min((c[1] for c in top), key=PRIORITY.index)
        picks = [c for c in cands if c[1] == "PNR"]
        pb = None
        if fam == "PNR":
            pm = max(c[0] for c in picks)
            pb = [c[2] for c in picks if c[0] == pm][0]
        out[r.id] = (fam, frozenset(c[1] for c in cands), pb, 0)
    df = pd.DataFrame.from_dict(out, orient="index", columns=["label", "fams", "bhr", "_"]).drop(columns="_")
    return df


# ---------------------------------------------------------------- frame
def build_frame(tabs, chain1, hops=1):
    sh = tabs["shots"].copy()
    ch = tabs["chances"].set_index("id")[["transition", "startType"]]
    sh = sh.join(ch, on="chanceId")
    sh["T0"] = [chain1[i][0] for i in sh.id]
    sh["T1"] = [chain1[i][1] if len(chain1[i]) > 1 else None for i in sh.id]
    return sh


def design_columns(df):
    d = df.distance.astype(float).to_numpy()
    loc = np.array(df.location.tolist(), dtype=float)
    ang = np.arctan2(np.abs(loc[:, 1]), loc[:, 0] - HOOP_X)
    st = df.complexShotType.map(SHOT_TYPE_MAP)
    assert st.notna().all()
    return d, ang, st.to_numpy(), df.three.astype(float).to_numpy()


def zs(v):
    s = np.std(v)
    return (v - np.mean(v)) / s


def base_matrix(df, with_type=True, collapse_cols=None):
    """Return (X columns list names, X) for BASE with an intercept, standardised over df."""
    d, ang, st, three = design_columns(df)
    cols = {"const": np.ones(len(df)), "dist": zs(d), "dist2": zs(d ** 2), "absang": zs(ang), "three": three}
    if with_type:
        for k in DUMMIES:
            cols[k] = (st == k).astype(float)
    return cols


# ---------------------------------------------------------------- fitting
def ols_stat(X, y, idx, gcols):
    """OLS on rows idx. gcols = column positions of group columns. Return coefficient vector or None."""
    Xs, ys = X[idx], y[idx]
    for j in gcols:
        if not np.any(Xs[:, j] != 0):
            return None
    r = np.linalg.matrix_rank(Xs)
    for j in gcols:
        if np.linalg.matrix_rank(np.delete(Xs, j, axis=1)) >= r:
            return None
    b = np.linalg.lstsq(Xs, ys, rcond=None)[0]
    if not np.all(np.isfinite(b)):
        return None
    return b


def irls(X, y, maxit=100, tol=1e-10):
    b = np.zeros(X.shape[1])
    for _ in range(maxit):
        eta = X @ b
        p = 1 / (1 + np.exp(-eta))
        w = p * (1 - p)
        if np.any(w < 1e-12) and np.max(np.abs(eta)) > 30:
            return None
        H = X.T @ (X * w[:, None])
        g = X.T @ (y - p)
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            return None
        b = b + step
        if not np.all(np.isfinite(b)):
            return None
        if np.max(np.abs(step)) < tol:
            return b
    return None


def make_draws(ngames):
    rng = np.random.default_rng(SEED)
    return [rng.integers(0, ngames, ngames) for _ in range(NDRAW)]


class Model:
    """One analysis sample + design. stat(b) maps the coefficient vector to a statistic list."""

    def __init__(self, name, gameids, X, y, colnames, gcols, kind="ols"):
        self.name, self.g, self.X, self.y, self.cols, self.gcols, self.kind = name, gameids, X, y, colnames, gcols, kind

    def fit(self, idx):
        if self.kind == "ols":
            return ols_stat(self.X, self.y, idx, self.gcols)
        Xs = self.X[idx]
        for j in self.gcols:
            if not np.any(Xs[:, j] != 0):
                return None
        return irls(Xs, self.y[idx])


def boot(models_stat, model, games, draws):
    """models_stat: function(fit_fn(idx)->b or None, idx) -> np.array of statistics or None.
    Returns (full-sample stat vector, boot array (ndraw x k) with NaN for failed, nfail)."""
    n = len(model.g)
    rows = {g: np.where(model.g == g)[0] for g in games}
    full = models_stat(np.arange(n))
    k = len(full)
    arr = np.full((len(draws), k), np.nan)
    nfail = 0
    for i, dr in enumerate(draws):
        parts = [rows[games[j]] for j in dr]
        idx = np.concatenate(parts)
        try:
            s = models_stat(idx)
        except Exception:
            s = None
        if s is None or not np.all(np.isfinite(s)):
            nfail += 1
        else:
            arr[i] = s
    return full, arr, nfail


def summarise(full, arr, nfail):
    out = []
    ok = ~np.isnan(arr).any(axis=1)
    for j in range(arr.shape[1]):
        v = arr[ok, j]
        lo, hi = np.percentile(v, [2.5, 97.5])
        se = v.std(ddof=1)
        lt = np.mean(v <= 0)
        gt = np.mean(v >= 0)
        p = min(1.0, max(2 * min(lt, gt), 1 / NDRAW))
        out.append(dict(est=full[j], lo=lo, hi=hi, se=se, mde=2.8 * se, p=p))
    return out


def bh(pvals, q=0.05):
    m = len(pvals)
    order = np.argsort(pvals)
    adj = np.empty(m)
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        prev = min(prev, pvals[i] * m / rank)
        adj[i] = prev
    return adj, adj <= q


# ---------------------------------------------------------------- model builders
def build_model(df, groups, with_type=True, extra=None, kind="ols"):
    """df: analysis sample. groups: dict name -> 0/1 array (group columns, tested). extra: dict of
    additional non-standardised columns (e.g. closestDefDist raw). Returns Model."""
    cols = base_matrix(df, with_type=with_type)
    names = list(cols)
    if extra:
        for k, v in extra.items():
            cols[k] = np.asarray(v, dtype=float)
    for k, v in groups.items():
        cols[k] = np.asarray(v, dtype=float)
    names = list(cols)
    X = np.column_stack([cols[k] for k in names])
    y = (df.outcome.astype(float).to_numpy() if kind == "logit" else df.shotQuality.astype(float).to_numpy())
    gcols = [names.index(k) for k in groups]
    return Model("m", df.gameId.to_numpy(), X, y, names, gcols, kind)


def stat_fn(model, picks):
    """picks: list of (column name) or callable on coefficient dict."""
    pos = {k: i for i, k in enumerate(model.cols)}

    def f(idx):
        b = model.fit(idx)
        if b is None:
            return None
        return np.array([p(dict(zip(model.cols, b))) if callable(p) else b[pos[p]] for p in picks])

    return f


def run(model, picks, games, draws, label):
    f = stat_fn(model, picks)
    full, arr, nfail = boot(f, model, games, draws)
    res = summarise(full, arr, nfail)
    return res, nfail, arr


def group_dummies(df, lab_col="label"):
    lab = df[lab_col]
    act = lab.isin(ACT_FAMS).astype(float).to_numpy()
    oth = lab.isin(OTHER_FAMS).astype(float).to_numpy()
    return {"ACT": act, "OTHER": oth}


def fmt(r, nd=2):
    return f"{r['est']:+.{nd}f} [{r['lo']:+.{nd}f}, {r['hi']:+.{nd}f}] SE {r['se']:.{nd}f} MDE {r['mde']:.{nd}f} p {r['p']:.4f}"


def final_sample(tabs, chain, events, window=200, hops=1, drive_t2_kick=False):
    lab = assign_labels(tabs, chain, events, window=window, drive_t2_kick=drive_t2_kick, hops=hops)
    sh = build_frame(tabs, chain).set_index("id").join(lab)
    s1 = sh
    s2 = s1[s1["T0"].notna()]
    s3 = s2[s2.shotQuality.notna() & s2.location.notna() & s2.complexShotType.notna()]
    s4 = s3[~s3.transition.astype(bool)]
    s5 = s4[~s4.startType.isin(["FGORB", "FTORB"])]
    return sh, [len(s1), len(s2), len(s3), len(s4), len(s5)], s3, s5


def main():
    games, tabs = load_tables()
    chain = build_chain(tabs, hops=2)
    events = build_events(tabs)
    draws = make_draws(len(games))
    sh, counts, s3, fin = final_sample(tabs, chain, events)
    fin = fin.copy().reset_index()
    log("=== SAMPLE CHAIN (shots) ===")
    for nm, c in zip(["all shots", "touchId present", "shotQuality/location/complexShotType non-null",
                      "half-court (transition false)", "not second chance (final)"], counts):
        log(f"{nm}: {c}")
    log(f"T0 exists {sum(c[0] is not None for c in chain.values())}; T-1 exists {sum(c[1] is not None for c in chain.values())}")
    log("games:", games)
    log("=== GROUPS (final sample) ===")
    vc = fin.label.value_counts()
    for f_ in ALL_FAMS + ["NONE"]:
        log(f"{f_}: {int(vc.get(f_, 0))}")
    grp = fin.label.map(lambda l: "ACT" if l in ACT_FAMS else ("OTHER" if l in OTHER_FAMS else "NONE"))
    log("ACT", int((grp == "ACT").sum()), "NONE", int((grp == "NONE").sum()), "OTHER", int((grp == "OTHER").sum()))
    npg = fin[fin.label == "NONE"].groupby("gameId").size().reindex(games, fill_value=0)
    log("NONE per game:", npg.tolist(), "min", npg.min(), "max", npg.max(), "games with >=5:", int((npg >= 5).sum()),
        ">=10:", int((npg >= 10).sum()))
    fin["st"] = fin.complexShotType.map(SHOT_TYPE_MAP)
    fin["cell"] = fin.st + "|" + fin.three.astype(int).astype(str)
    cn = fin[grp.to_numpy() == "NONE"].groupby("cell").size()
    act_cells = fin[grp.to_numpy() == "ACT"].cell
    pos = float((act_cells.map(lambda c: cn.get(c, 0) >= 10)).mean())
    log(f"positivity share (ACT shots in cells with >=10 NONE): {pos:.4f}")
    log("thresholds: ACT>=300", int((grp == 'ACT').sum()) >= 300, "NONE>=100", int((grp == 'NONE').sum()) >= 100,
        "NONE>=5 in >=8 games", int((npg >= 5).sum()) >= 8)

    # ---- primary
    G = group_dummies(fin)
    mp = build_model(fin, G)
    res, nfail, arr_p = run(mp, ["ACT", "OTHER"], games, draws, "primary")
    log("=== PRIMARY ===")
    log("gamma_ACT:", fmt(res[0]), "failed draws", nfail)
    log("gamma_OTHER:", fmt(res[1]))
    primary_arr = arr_p[:, 0]

    pvals, names = [], []
    # ---- S1
    fam_d = {f_: (fin.label == f_).astype(float).to_numpy() for f_ in ALL_FAMS}
    m1 = build_model(fin, fam_d)
    r1, nf1, _ = run(m1, ALL_FAMS, games, draws, "S1")
    log("=== S1 per family (failed draws %d) ===" % nf1)
    for f_, r in zip(ALL_FAMS, r1):
        log(f"{f_} (n={int(fam_d[f_].sum())}): {fmt(r)}")
        pvals.append(r["p"]); names.append("S1_" + f_)
    s1res = dict(zip(ALL_FAMS, r1))

    # ---- S2 transition
    pool = s3.reset_index()
    trans = pool[pool.transition.astype(bool) & ~pool.startType.isin(["FGORB", "FTORB"])]
    none_hc = fin[fin.label == "NONE"]
    s2df = pd.concat([trans.assign(trn=1.0), none_hc.assign(trn=0.0)], ignore_index=True)
    log(f"S2: transition (non-second-chance) shots {len(trans)}, half-court NONE {len(none_hc)}, "
        f"all transition in s3 {int(pool.transition.astype(bool).sum())}")
    m2 = build_model(s2df, {"TRANS": s2df.trn.to_numpy()})
    r2, nf2, _ = run(m2, ["TRANS"], games, draws, "S2")
    log("=== S2 transition vs half-court NONE ===", fmt(r2[0]), "failed", nf2)
    pvals.append(r2[0]["p"]); names.append("S2")

    # ---- S3 through defender distance
    mb = mp
    mc = build_model(fin, G, extra={"closestDefDist": fin.closestDefDist.to_numpy()})
    fb, fc = stat_fn(mb, ["ACT"]), stat_fn(mc, ["ACT"])

    def f3(idx):
        a, b = fb(idx), fc(idx)
        if a is None or b is None:
            return None
        return np.array([a[0] - b[0], a[0], b[0]])

    class _M: pass
    mm = _M(); mm.g = mp.g
    full3, arr3, nf3 = boot(f3, mm, games, draws)
    r3 = summarise(full3, arr3, nf3)
    log("=== S3 D = gamma(BASE) - gamma(BASE+closestDefDist) ===", fmt(r3[0]), "failed", nf3)
    log("   gamma(BASE+closestDefDist):", fmt(r3[2]), "; gamma(BASE):", fmt(r3[1]))
    log("   share D/gamma:", full3[0] / full3[1])
    pvals.append(r3[0]["p"]); names.append("S3")

    # ---- S4 make/miss
    m4 = build_model(fin, G, kind="logit")
    r4, nf4, _ = run(m4, ["ACT"], games, draws, "S4")
    r = r4[0]
    log("=== S4 logistic made ~ BASE + ACT + OTHER ===", f"log-odds {fmt(r, 3)}; OR {np.exp(r['est']):.3f} "
        f"[{np.exp(r['lo']):.3f}, {np.exp(r['hi']):.3f}]; MDE log-odds {r['mde']:.3f} -> OR {np.exp(r['mde']):.3f}; failed {nf4}")
    pvals.append(r["p"]); names.append("S4")

    # ---- S5 PNR over vs other
    over = ((fin.label == "PNR") & (fin.bhr == "over")).astype(float).to_numpy()
    pother = ((fin.label == "PNR") & (fin.bhr != "over")).astype(float).to_numpy()
    d5 = {"PNR_over": over, "PNR_other": pother}
    for f_ in ALL_FAMS[1:]:
        d5[f_] = fam_d[f_]
    m5 = build_model(fin, d5)
    r5, nf5, _ = run(m5, [lambda c: c["PNR_over"] - c["PNR_other"], "PNR_over", "PNR_other"], games, draws, "S5")
    log("=== S5 PNR over vs other ===", f"n over {int(over.sum())}, other {int(pother.sum())}")
    log("  diff:", fmt(r5[0]), "failed", nf5)
    log("  coef PNR_over:", fmt(r5[1]), " coef PNR_other:", fmt(r5[2]))
    pvals.append(r5[0]["p"]); names.append("S5")

    # ---- S6 closeout overlay
    co = tabs["closeouts"]
    cos = co[["touchId", "chanceId", "startFrame"]].dropna(subset=["touchId"])
    key = {}
    for r_ in cos.itertuples():
        key.setdefault((r_.touchId, r_.chanceId), []).append(r_.startFrame)
    cl = np.array([any(0 < sf - s_ <= 200 for s_ in key.get((t0, ch), []))
                   for t0, ch, sf in zip(fin.T0, fin.chanceId, fin.startFrame)], dtype=float)
    log(f"S6 realised closeout count: {int(cl.sum())} of {len(fin)}")
    G6 = dict(G); G6["CLOSEOUT"] = cl
    m6 = build_model(fin, G6)
    r6, nf6, _ = run(m6, ["CLOSEOUT", "ACT"], games, draws, "S6")
    log("=== S6 closeout overlay ===", "coef CLOSEOUT", fmt(r6[0]), "failed", nf6, "| gamma_ACT with overlay", fmt(r6[1]))
    pvals.append(r6[0]["p"]); names.append("S6")

    adj, dec = bh(np.array(pvals))
    log("=== BH (q=0.05) over 12 tests ===")
    for n_, p_, a_, d_ in zip(names, pvals, adj, dec):
        log(f"{n_}: raw p {p_:.4f}, BH-adjusted {a_:.4f}, {'REJECT' if d_ else 'not rejected'}")

    # ---- robustness
    log("=== ROBUSTNESS (gamma_ACT) ===")
    # R1
    mr1 = build_model(fin, G, with_type=False)
    rr, nf, _ = run(mr1, ["ACT"], games, draws, "R1"); log("R1 location only:", fmt(rr[0]), "failed", nf)
    # R2
    one = fin.fams.map(len) == 1
    r2df = fin[(fin.label == "NONE") | one].reset_index(drop=True)
    g2 = group_dummies(r2df)
    log(f"R2 sample: ACT {int(g2['ACT'].sum())}, NONE {int((r2df.label=='NONE').sum())}, OTHER {int(g2['OTHER'].sum())}")
    rr, nf, _ = run(build_model(r2df, g2), ["ACT"], games, draws, "R2"); log("R2 unambiguous:", fmt(rr[0]), "failed", nf)
    # R3
    cellact = fin[grp.to_numpy() == "ACT"].groupby("cell").size()
    okcells = [c for c in set(cellact.index) | set(cn.index) if cellact.get(c, 0) >= 10 and cn.get(c, 0) >= 10]
    r3df = fin[fin.cell.isin(okcells)].reset_index(drop=True)
    g3 = group_dummies(r3df)
    log(f"R3 cells {sorted(okcells)}; sample n {len(r3df)}: ACT {int(g3['ACT'].sum())}, NONE {int((r3df.label=='NONE').sum())}, OTHER {int(g3['OTHER'].sum())}")
    rr, nf, _ = run(build_model(r3df, g3), ["ACT"], games, draws, "R3"); log("R3 common support:", fmt(rr[0]), "failed", nf)
    # R4
    for w in (150, 250):
        _, cnts, _, fw = final_sample(tabs, chain, events, window=w)
        fw = fw.reset_index()
        gw = group_dummies(fw)
        vcw = fw.label.value_counts()
        log(f"R4 window {w}: n {len(fw)} counts chain {cnts}; ACT {int(gw['ACT'].sum())}, NONE {int(vcw.get('NONE',0))}, OTHER {int(gw['OTHER'].sum())}")
        rr, nf, _ = run(build_model(fw, gw), ["ACT"], games, draws, "R4"); log(f"R4 {w} frames:", fmt(rr[0]), "failed", nf)
    # R5
    _, cnts5, _, f5 = final_sample(tabs, chain, events, hops=2, drive_t2_kick=True)
    f5 = f5.reset_index(); g5 = group_dummies(f5); vc5 = f5.label.value_counts()
    log(f"R5 T-2 included: n {len(f5)}; ACT {int(g5['ACT'].sum())}, NONE {int(vc5.get('NONE',0))}, OTHER {int(g5['OTHER'].sum())}; "
        f"{ {k:int(v) for k,v in vc5.items()} }")
    rr, nf, _ = run(build_model(f5, g5), ["ACT"], games, draws, "R5"); log("R5 hops 0,1,2:", fmt(rr[0]), "failed", nf)


if __name__ == "__main__":
    class Tee:
        def __init__(self, *s): self.s = s
        def write(self, x):
            for f in self.s: f.write(x)
        def flush(self):
            for f in self.s: f.flush()
    with open(OUT_RAW, "w") as fh:
        sys.stdout = Tee(sys.__stdout__, fh)
        main()
        sys.stdout = sys.__stdout__
