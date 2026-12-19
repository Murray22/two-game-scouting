"""PROBE 16 (action quality, feasibility): timing of each linked action relative to the shot's release frame
(startFrame), the closeout problem, and how the choice of look-back window changes coverage and label stability.
DESCRIPTIVE ONLY: no shotQuality, make rate or outcome summary by action group."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
import aq_links as A

T = A.load_tables(); S = A.build_chain(T, max_hops=2); E = A.build_events(T)
M = A.link_events(S, E, hops=(0, 1, 2))
print("candidate (shot, event) pairs through touchId, hops 0/1/2:", len(M), "| same chanceId:", int(M.same_chance.sum()))
Mc = M[M.same_chance].copy()
print("pairs with reference frame AT or AFTER release (lag <= 0):", int((Mc.lag <= 0).sum()), "by kind:", Mc[Mc.lag <= 0].kind.value_counts().to_dict())
print("  frames of those (min, max):", Mc[Mc.lag <= 0].lag.min() if (Mc.lag <= 0).any() else None, Mc[Mc.lag <= 0].lag.max() if (Mc.lag <= 0).any() else None)
Mc = Mc[Mc.lag > 0]

print("\n(1) lag in seconds from the action's marked frame to release, by hop and kind (hop0 = shooter's touch, hop1 = passer's touch, hop2 = the touch before)")
Mc["lag_s"] = Mc.lag / A.FPS
print(Mc.groupby(["hop", "kind"]).lag_s.describe(percentiles=[.5, .9, .99]).round(2).to_string())

print("\n(2) does the action END after release? (end_lag < 0) share by kind, hop 0 and 1")
x = Mc[Mc.hop.isin([0, 1])]
print(x.groupby(["hop", "kind"]).agg(n=("aid", "size"), ends_after_release=("end_lag", lambda v: int((v < 0).sum())), share=("end_lag", lambda v: round((v < 0).mean(), 3))).to_string())
print("  closeouts: 'endDistance' is measured at the end frame; where the end is after release it is a post-release geometry. a closeout also repeats the defender-distance mechanism, so it is kept out of the exclusive labels (overlay only).")

print("\n(3) window sensitivity (events other than closeouts, hops 0 and 1): shots with >=1 event and share whose label equals the unlimited-window label")
labs = {}
for W in [4, 6, 8, 10, 12, 20, 1000]:
    lab, q = A.assign_labels(M, S, window_frames=int(W * A.FPS), hops=(0, 1))
    labs[W] = lab
ref = labs[1000]
for W in [4, 6, 8, 10, 12, 20, 1000]:
    l = labs[W]; has = ~l.isin(["NONE", "NO_TOUCH"])
    print(f"  W={W:>4}s | shots labelled {int(has.sum()):4d} | NONE {int((l=='NONE').sum()):4d} | same label as W=unlimited {round((l==ref).mean(),4)}")

print("\n(4) hop depth: shots labelled NONE at hops (0,1) that would get an event if the T-2 touch were included (W=8 s)")
l01 = labs[8]
l012, _ = A.assign_labels(M, S, window_frames=8 * A.FPS, hops=(0, 1, 2))
none01 = l01 == "NONE"
print("  NONE at hops 0-1:", int(none01.sum()), "| of them labelled at hops 0-2:", int((none01 & ~l012.isin(['NONE', 'NO_TOUCH'])).sum()))
print("  labels at hop-2 for those:", l012[none01 & ~l012.isin(['NONE', 'NO_TOUCH'])].value_counts().to_dict())
