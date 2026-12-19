"""Shared helper for probes p15 to p20 (action-quality feasibility). DESCRIPTIVE ONLY.

Builds, for every shot, the chain of touches that led to it and the action events attached to those touches.
Nothing here reads shot outcome (made/missed), shotQuality or any result-defined column to decide a link or a label.
Run probes with `.venv/bin/python -I fresh_eyes/probes/pNN_*.py` from the repo root.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
MATCHES = ROOT / "data/raw/source/data/matches"
GAMES = ["114243", "114234", "114169", "114099", "114086", "178442", "179612", "184439", "188630", "191313"]
FPS = 25

# Precedence for a tie on the reference frame (only used to break exact ties; see p17).
TIE_ORDER = ["OBS", "HAND", "PNR", "DRV_KICK", "DRV_SELF", "ISO", "POST"]


def load_tables():
    out = {}
    for g in GAMES:
        ev = json.load(open(MATCHES / g / f"{g}_dynamic_events.json"))
        for k, v in ev.items():
            out.setdefault(k, []).append(pd.DataFrame(v).assign(gid=g))
    return {k: pd.concat(v, ignore_index=True) for k, v in out.items()}


def _events(df, kind, ref_col, end_col, actors, touch_col="touchId", extra=()):
    d = df[df[touch_col].notna()].copy()
    o = pd.DataFrame(
        {
            "kind": kind,
            "aid": d["id"].values,
            "gid": d["gid"].values,
            "touch": d[touch_col].values,
            "chanceId": d["chanceId"].values,
            "ref": d[ref_col].astype(float).values,
            "end": d[end_col].astype(float).values,
            "actor1": d[actors[0]].values,
            "actor2": d[actors[1]].values if len(actors) > 1 else np.nan,
        }
    )
    for c in extra:
        o[c] = d[c].values
    return o


def build_events(T):
    """One row per (event, touch it is attached to). Reference frame = the moment the action is marked."""
    e = [
        _events(T["picks"], "pick", "frame", "frame", ["ballhandlerId", "screenerId"], extra=["bhrDefType", "scrDefType"]),
        _events(T["handoffs"], "handoff", "frame", "frame", ["receiverId", "setterId"]),
        _events(T["off_ball_screens"], "offball", "frame", "frame", ["cutterId", "screenerId"]),
        _events(T["off_ball_screens"], "offball_scr", "frame", "frame", ["screenerId", "cutterId"], touch_col="scrTouchId"),
        _events(T["drives"], "drive", "startFrame", "endFrame", ["ballhandlerId"], extra=["category", "endType"]),
        _events(T["isolations"], "iso", "startFrame", "endFrame", ["ballhandlerId"]),
        _events(T["posts"], "post", "startFrame", "endFrame", ["ballhandlerId"]),
        _events(T["closeouts"], "closeout", "startFrame", "endFrame", ["ballhandlerId"]),
    ]
    return pd.concat(e, ignore_index=True)


def build_chain(T, max_hops=2, max_gap=5):
    """For each shot: T0 = shot.touchId; T-1 = touch of the completed pass that delivered the ball to T0's player
    (same chance, pass end within `max_gap` frames of the touch start); T-2 likewise from T-1.
    Returns shots with columns touch0, touch1, touch2 (NaN when absent)."""
    S = T["shots"].copy()
    tou = T["touches"].set_index("id")
    P = T["passes"]
    P = P[P["complete"].astype(bool) & P["receiverId"].notna() & P["touchId"].notna()].copy()
    P["receiverId"] = P["receiverId"].astype(int)
    byc = {c: g for c, g in P.groupby("chanceId")}

    def prev_touch(tid):
        if not isinstance(tid, str) or tid not in tou.index:
            return np.nan
        t = tou.loc[tid]
        g = byc.get(t["chanceId"])
        if g is None:
            return np.nan
        g = g[(g["receiverId"] == int(t["playerId"])) & (g["touchId"] != tid)]
        if g.empty:
            return np.nan
        gap = (t["startFrame"] - g["endFrame"]).abs()
        g = g[gap <= max_gap]
        if g.empty:
            return np.nan
        gap = (t["startFrame"] - g["endFrame"]).abs()
        order = np.lexsort((-g["startFrame"].values, gap.values))
        return g["touchId"].values[order[0]]

    S["touch0"] = S["touchId"]
    S["touch1"] = S["touch0"].map(prev_touch)
    S["touch2"] = S["touch1"].map(prev_touch) if max_hops >= 2 else np.nan
    return S


def link_events(S, E, hops=(0, 1)):
    """Join shots to events through the touch chain. A link requires the same chanceId (this removes events whose
    touchId points to a touch in another period) and a reference frame strictly before the shot's release frame."""
    parts = []
    for h in hops:
        col = f"touch{h}"
        m = S[S[col].notna()][["id", "gid", "shooterId", "chanceId", "startFrame", col]].merge(
            E, left_on=[col, "gid"], right_on=["touch", "gid"], suffixes=("", "_e")
        )
        m["hop"] = h
        parts.append(m)
    M = pd.concat(parts, ignore_index=True)
    M["same_chance"] = M["chanceId"] == M["chanceId_e"]
    M["lag"] = M["startFrame"] - M["ref"]  # frames from the action mark to release
    M["end_lag"] = M["startFrame"] - M["end"]  # frames from the action end to release (negative = ends after release)
    return M


def family_of(r):
    """Family of an event for the precedence rule (closeout is excluded upstream)."""
    k = r["kind"]
    if k == "pick":
        return "PNR"
    if k in ("offball", "offball_scr"):
        return "OBS"
    if k == "handoff":
        return "HAND"
    if k == "iso":
        return "ISO"
    if k == "post":
        return "POST"
    if k == "drive":
        return "DRV_KICK" if r["hop"] == 1 else "DRV_SELF"  # hop 1 = the passer's drive; hop 0 = the shooter's own
    return None


def assign_labels(M, S, window_frames=200, hops=(0, 1)):
    """One label per shot: the non-closeout linked event with the latest reference frame inside the window
    (ties broken by TIE_ORDER). Returns a Series indexed by shot id; shots with a touch but no event get 'NONE',
    shots with no touchId get 'NO_TOUCH'."""
    q = M[M["same_chance"] & (M["lag"] > 0) & (M["lag"] <= window_frames) & (M["kind"] != "closeout") & M["hop"].isin(hops)].copy()
    q["fam"] = q.apply(family_of, axis=1)
    q["pri"] = q["fam"].map({f: i for i, f in enumerate(TIE_ORDER)})
    q = q.sort_values(["id", "ref", "pri"], ascending=[True, False, True])
    top = q.groupby("id").head(1).set_index("id")
    lab = pd.Series("NONE", index=S["id"].values)
    lab[S["touch0"].isna().values] = "NO_TOUCH"
    lab.loc[top.index] = top["fam"]
    return lab, q


# ---- baseline covariates (location and shot type only; no defender distance, no contest, no result-defined column) ----
HOOP_X = -40.75  # verified in p18: `distance` equals sqrt((x + 40.75)^2 + y^2) exactly for every shot with a location
TYPE_MAP = {
    "catchAndShoot": "CS", "offMove": "OFFMOVE", "dribblePullUp": "PULLUP", "stepback": "SIDESTEP", "shakeAndRaise": "SIDESTEP",
    "layup": "LAYUP", "floater": "FLOATER", "hook": "POSTMISC", "postFadeaway": "POSTMISC", "leaner": "POSTMISC", "heave": "POSTMISC",
    "dunk": "RIMOTHER", "lob": "RIMOTHER", "tip": "RIMOTHER",
}


def baseline_frame(S):
    """Columns: dist, dist2, ang (|angle| of the shot off the hoop's forward axis, radians), three, type (collapsed)."""
    out = pd.DataFrame(index=S.index)
    xy = S["location"].map(lambda l: l if isinstance(l, list) else [np.nan, np.nan])
    x = xy.map(lambda l: l[0]).astype(float); y = xy.map(lambda l: l[1]).astype(float)
    out["dist"] = S["distance"].astype(float)
    out["dist2"] = out["dist"] ** 2
    out["ang"] = np.arctan2(np.abs(y), x - HOOP_X)
    out["three"] = S["three"].astype(float)
    out["type"] = S["complexShotType"].map(TYPE_MAP)
    return out


def design_matrix(B, extra=None):
    X = pd.concat([B[["dist", "dist2", "ang", "three"]], pd.get_dummies(B["type"], drop_first=False).astype(float).drop(columns=["LAYUP"])], axis=1)
    X.insert(0, "const", 1.0)
    if extra is not None:
        X = pd.concat([X, extra], axis=1)
    return X
