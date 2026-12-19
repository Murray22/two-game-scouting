"""PROBE 15 (action quality, feasibility): which event tables exist, how each joins to shots (touchId, chanceId),
join rates, cross-chance corrupt touchIds, the shot -> touch -> pass -> previous-touch chain.
DESCRIPTIVE ONLY: no shotQuality, make rate or outcome summary by any action group is computed here."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
import aq_links as A

T = A.load_tables()
S, tou = T["shots"], T["touches"]
print("event tables and row counts (10 games):")
for k in ["shots", "chances", "possessions", "touches", "passes", "dribbles", "picks", "drives", "handoffs", "off_ball_screens", "closeouts", "isolations", "posts"]:
    print(f"  {k:18s} {len(T[k]):6d}")

print("\n(1) shots: touchId and chanceId")
print("  shots", len(S), "| touchId null", int(S.touchId.isna().sum()), "| touchId found in touches", int(S.touchId.isin(tou.id).sum()),
      "| chanceId null", int(S.chanceId.isna().sum()))
n = S[S.touchId.isna()]
print("  shots with no touchId: shotType", n.shotType.value_counts().to_dict(), "| complexShotType", n.complexShotType.value_counts().to_dict())
m = S.merge(tou[["id", "playerId", "chanceId", "startFrame", "endFrame"]], left_on="touchId", right_on="id", suffixes=("", "_t"))
print("  shot touch: shooter == touch player", round((m.shooterId == m.playerId).mean(), 4), "| same chanceId", round((m.chanceId == m.chanceId_t).mean(), 4),
      "| release inside touch frames", round(((m.startFrame >= m.startFrame_t) & (m.startFrame <= m.endFrame_t)).mean(), 4),
      "| shots per touch", m.touchId.value_counts().value_counts().to_dict())

print("\n(2) each action table: touchId fill, touchId resolves to a touch, same chanceId as that touch, rows on a shooter's touch")
shot_touch = set(S.touchId.dropna())
tchance = tou.set_index("id").chanceId
for k, tcols in [("picks", ["touchId"]), ("handoffs", ["touchId"]), ("off_ball_screens", ["touchId", "scrTouchId"]), ("drives", ["touchId"]),
                 ("isolations", ["touchId"]), ("posts", ["touchId"]), ("closeouts", ["touchId"])]:
    d = T[k]
    for tc in tcols:
        nn = d[tc].notna()
        res = d.loc[nn, tc].isin(tou.id)
        agree = (d.loc[nn, tc].map(tchance) == d.loc[nn, "chanceId"])
        print(f"  {k:17s}.{tc:10s} rows {len(d):5d} | non-null {int(nn.sum()):5d} ({nn.mean():.3f}) | resolves {res.mean():.3f} | chanceId agrees with touch's chance {agree.mean():.3f} ({int((~agree).sum())} disagree) | on a shot's touch {int(d.loc[nn, tc].isin(shot_touch).sum())}")

print("\n(3) the corrupt-touchId class: action rows whose touchId resolves to a touch in a DIFFERENT chance (cross-period links)")
for k in ["picks", "handoffs", "off_ball_screens", "drives", "isolations", "posts", "closeouts"]:
    d = T[k]; ok = d.touchId.notna() & d.touchId.isin(tou.id)
    bad = d[ok & (d.touchId.map(tchance) != d.chanceId)]
    if len(bad): print(f"  {k}: {len(bad)} rows, ids {bad.id.tolist()[:6]}")
print("  Rule that follows: a link needs touchId AND chanceId to agree.")

print("\n(4) the pass chain: shot touch T0 <- completed pass to that player ending within 5 frames of T0's start <- passer's touch T-1 <- T-2")
S2 = A.build_chain(T)
for c in ["touch0", "touch1", "touch2"]:
    print(f"  {c}: non-null {int(S2[c].notna().sum())} of {len(S2)} ({S2[c].notna().mean():.3f})")
print("  shots with passerId (the column) non-null:", int(S.passerId.notna().sum()), f"({S.passerId.notna().mean():.3f}); shots with a T-1 via the pass table:", int(S2.touch1.notna().sum()))
print("  passerId non-null but no T-1:", int((S.passerId.notna() & S2.touch1.isna() & S2.touch0.notna()).sum()), "(passer is not necessarily the last pass: dribblesBefore median", S.dribblesBefore.median(), ")")
print("  touch0 present, T-1 absent, by dribblesBefore==0:", S2[S2.touch0.notna() & S2.touch1.isna()].dribblesBefore.eq(0).mean().round(3))
d1 = S2[S2.touch1.notna()]
print("  T-1 resolves to a touch:", round(d1.touch1.isin(tou.id).mean(), 4), "| T-1 player == shot.passerId:", round((d1.touch1.map(tou.set_index('id').playerId) == d1.passerId).mean(), 3))
