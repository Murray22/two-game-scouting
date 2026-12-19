"""PROBE 17 (action quality, feasibility): the one-label-per-shot precedence rule, how often several families qualify,
and group sizes (overall, per game, by shot type, by two/three, by pick coverage).
RULE (proposed for the scope doc): events on the shooter's touch (hop 0) and on the touch of the passer who delivered the
ball (hop 1), same chanceId, marked strictly before release and within 8 s; closeouts excluded; the label is the family of
the event with the LATEST marked frame; exact ties broken by OBS > HAND > PNR > DRV_KICK > DRV_SELF > ISO > POST.
DESCRIPTIVE ONLY: no shotQuality, make rate or outcome summary by action group."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
import aq_links as A

W = 8 * A.FPS
T = A.load_tables(); S = A.build_chain(T); E = A.build_events(T)
M = A.link_events(S, E, hops=(0, 1))
lab, q = A.assign_labels(M, S, window_frames=W, hops=(0, 1))
S = S.set_index("id"); S["label"] = lab
print("shots", len(S))
print("label counts:\n", S.label.value_counts().to_string())

print("\n(1) ambiguity: distinct families among qualifying events per shot (excluding closeouts)")
q["fam_"] = q.fam
nf = q.groupby("id").fam_.nunique()
print("  shots with >=1 qualifying event:", len(nf), "| 1 family:", int((nf == 1).sum()), "| 2:", int((nf == 2).sum()), "| 3+:", int((nf >= 3).sum()))
top_ref = q.groupby("id").ref.max()
tied = q.merge(top_ref.rename("tref"), left_on="id", right_index=True)
tied = tied[tied.ref == tied.tref].groupby("id").fam_.nunique()
print("  shots where the latest frame is shared by events of >1 family (tie-break needed):", int((tied > 1).sum()))
nev = q.groupby("id").size()
print("  qualifying events per labelled shot: ", nev.value_counts().sort_index().to_dict())
print("  label family vs the number of families that qualify (share of label with exactly one family):")
x = pd.DataFrame({"label": S.loc[nf.index, "label"], "nf": nf})
print(x.groupby("label").nf.agg(n="size", single=lambda v: round((v == 1).mean(), 3)).to_string())

print("\n(2) where the labelled event sits (hop 0 = shooter's own touch, hop 1 = the passer's touch)")
top = q.sort_values(["id", "ref"], ascending=[True, False]).groupby("id").head(1)
print(pd.crosstab(top.fam, top.hop).to_string())

print("\n(3) group sizes per game (rows = label)")
pg = pd.crosstab(S.label, S.gid)
pg["total"] = pg.sum(axis=1)
print(pg.to_string())

print("\n(4) group sizes by two/three and by shotType")
print(pd.crosstab(S.label, S.three.map({True: "three", False: "two"})).to_string())
print(pd.crosstab(S.label, S.shotType).to_string())
print("\n    by complexShotType")
print(pd.crosstab(S.label, S.complexShotType.fillna("missing")).to_string())

print("\n(5) the NONE group (touch exists, no qualifying event): chance context")
ch = T["chances"].set_index("id")
S["transition"] = S.chanceId.map(ch.transition); S["startType"] = S.chanceId.map(ch.startType)
print(pd.crosstab(S.label, S.transition.map({True: "transition", False: "half-court"})).to_string())
print(pd.crosstab(S.label, S.startType).to_string())
print("  catchAndShoot by label (a shot-type descriptor, not an outcome):")
print(pd.crosstab(S.label, S.catchAndShoot).to_string())

print("\n(6) pick-and-roll labelled shots: defensive coverage on the ball handler of the labelled pick (bhrDefType)")
tp = top[top.fam == "PNR"].merge(E[["aid", "kind", "bhrDefType", "scrDefType"]].drop_duplicates("aid"), on="aid", how="left", suffixes=("", "_e"))
print(tp.bhrDefType.fillna("missing").value_counts().to_string())
print("  ... and by screener coverage:", tp.scrDefType.fillna("missing").value_counts().to_dict())

print("\n(7) proposed primary groups (defined from the labels only)")
A_ = S.label.isin(["OBS", "DRV_KICK"]); B_ = S.label.isin(["ISO", "POST", "DRV_SELF"])
print("  group A (off-ball screen or drive-and-kick):", int(A_.sum()), "| group B (isolation, post, own drive):", int(B_.sum()), "| reference (all other):", int((~A_ & ~B_).sum()))
print("  games with A>=5 and B>=5:", int(((pd.crosstab(A_, S.gid).loc[True] >= 5) & (pd.crosstab(B_, S.gid).loc[True] >= 5)).sum()), "of 10")
print("  A per game:", pd.crosstab(A_, S.gid).loc[True].to_dict())
print("  B per game:", pd.crosstab(B_, S.gid).loc[True].to_dict())
print("  A by three:", pd.crosstab(A_, S.three).loc[True].to_dict(), "| B by three:", pd.crosstab(B_, S.three).loc[True].to_dict())
S[["gid", "label"]].to_csv(Path.home() / ".cache/basketball-action_quality/labels_probe17.csv")
