"""PROBE 19 (action quality, feasibility): (a) which columns in the event tables are result-defined or defined by what
happened after the action (so must never enter a label or covariate); (b) confirmation that the proposed label rule reads none
of them; (c) tracking coverage at release by label (counts of detected players, not outcomes); (d) closeout overlay and pick
coverage sizes in the proposed analysis sample; (e) single-family (unambiguous) sensitivity sizes.
DESCRIPTIVE ONLY: no shotQuality, make rate or outcome summary by action group. The check 'is a link more likely when the shot
was made' is NOT run, because it would be a make rate by action group."""
import re, sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
import aq_links as A

T = A.load_tables(); S = A.build_chain(T); E = A.build_events(T)
M = A.link_events(S, E, hops=(0, 1))
lab, q = A.assign_labels(M, S, window_frames=200, hops=(0, 1))
S = S.set_index("id"); S["label"] = lab
ch = T["chances"].set_index("id")
S["transition"] = S.chanceId.map(ch.transition).astype(bool); S["startType"] = S.chanceId.map(ch.startType); S["usable"] = S.chanceId.map(ch.usable)

print("(a) columns that are defined by the result or by what followed the action (documented in docs/data_dictionary)")
rows = [
    ("shots.assisted / assistOpp", "assisted is a made-shot credit (320 of 320 assisted shots were made, review 3.7)"),
    ("shots.blocked, contestLevel=='blocked', contested", "blocked implies a miss (0 of 51 made); contested includes blocked"),
    ("shots.fouled / foulId", "outcome-adjacent (and-ones)"),
    ("shots.outcome", "the result"),
    ("touches.outcomes, *.bhrOutcomes, *.scrOutcomes, off_ball_screens.outcomes", "tokens FGM/FGX/AST/FOUL/TO: results of what followed the action"),
    ("*.direct", "true if the actor shot, assisted, was fouled or turned it over after the action"),
    ("off_ball_screens.ledToTouch / ledToShot, touches.ledToShot, passes.ledToShot / assistOpp", "defined by what followed"),
    ("drives.endType, closeouts.bhrAction", "describe how the action ended (kickout, pullup, shot ...), i.e. after the label's own moment"),
    ("closeouts.endFrame / endDistance", "the closeout ends after release for 28.5 percent of closeouts on the shooter's touch (p16)"),
]
for a, b in rows: print(f"  {a:75s} {b}")
tok = re.compile(r"\b(FGM3?|FGX3?|BLK)\b")
print("  rows whose outcome list carries a shot-result token (shot taken at all, not made/missed):")
for k, c in [("picks", "bhrOutcomes"), ("handoffs", "bhrOutcomes"), ("drives", "bhrOutcomes"), ("isolations", "bhrOutcomes"), ("posts", "bhrOutcomes"), ("off_ball_screens", "outcomes"), ("closeouts", "bhrOutcomes")]:
    d = T[k]; has = d[c].map(lambda v: bool(tok.search(" ".join(v))) if isinstance(v, list) else False)
    print(f"    {k:17s}.{c:12s} {int(has.sum()):4d} of {len(d):4d} ({has.mean():.3f})  <- the outcome list conditions on a shot existing, so it is never used")

print("\n(b) what the label rule reads: event table membership, touchId, chanceId, the marked frame (frame or startFrame), the hop (shooter's touch or the passer's touch via a completed pass).")
print("    It reads NONE of: outcome, assisted, fouled, blocked, contest, direct, *Outcomes, ledTo*, endType, endFrame (except as a diagnostic), shotQuality.")
print("    Timing: every kept link has its marked frame strictly before the release frame (p16: pairs at or after release = 0).")
print("    The pass chain reads passes.receiverId, passes.endFrame, passes.complete (the pass finished before the shot), touches.startFrame, touches.playerId.")

print("\n(c) tracking coverage at release by label (p07 cache): share with shooter detected, nearest opponent detected, both")
L = pd.read_pickle(Path.home() / ".cache/basketball-fresh-eyes/shot_link.pkl").set_index("id")
S = S.join(L[["sh_det", "closest_det"]])
S["both_det"] = (S.sh_det == 1) & (S.closest_det == 1)
t = S[S.sh_det.notna()].groupby("label").agg(n=("sh_det", "size"), shooter_det=("sh_det", "mean"), defender_det=("closest_det", "mean"), both_det=("both_det", "mean")).round(3)
print(t.to_string())
print("  chance quality: share of shots in chances with usable (qualityIndex >= 3) by label")
print(S.groupby("label").usable.mean().round(3).to_string())

print("\n(d) sizes inside the proposed analysis sample (touch present, shotQuality/location/type present, half-court, not second-chance)")
B = A.baseline_frame(S)
S["b_ok"] = B.dist.notna() & B.type.notna() & S.shotQuality.notna()
samp = S[S.touch0.notna() & S.b_ok & ~S.transition & ~S.startType.isin(["FGORB", "FTORB"])]
print("  sample n", len(samp))
co = M[(M.kind == "closeout") & M.same_chance & (M.lag > 0) & (M.hop == 0)].drop_duplicates("id").set_index("id")
samp = samp.assign(closeout_overlay=samp.index.isin(co.index))
print("  shots with a closeout marked on the shooter's own touch: ", int(samp.closeout_overlay.sum()), "| by label:", samp.groupby("label").closeout_overlay.sum().to_dict())
pn = q[(q.fam == "PNR")].sort_values(["id", "ref"], ascending=[True, False]).groupby("id").head(1)
pn = pn[pn.id.isin(samp.index)]
lp = samp.label.eq("PNR"); pn = pn[pn.id.isin(samp.index[lp])]
print("  PNR-labelled shots in the sample:", int(lp.sum()), "| ball-handler coverage:", pn.bhrDefType.value_counts().to_dict(), "| screener coverage:", pn.scrDefType.value_counts().to_dict())
print("  hop of the labelled PNR event (0 = shooter used the pick himself or was the handler, 1 = passer's pick):", pn.hop.value_counts().to_dict() if "hop" in pn else "n/a")

print("\n(e) single-family (unambiguous) sensitivity sizes in the sample")
nf = q.groupby("id").fam.nunique()
samp = samp.assign(nfam=nf.reindex(samp.index))
print("  labelled shots in the sample with exactly one qualifying family:", int((samp.nfam == 1).sum()), "of", int(samp.nfam.notna().sum()), "| by label:", samp[samp.nfam == 1].label.value_counts().to_dict())
