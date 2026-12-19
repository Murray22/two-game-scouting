"""Read-only probe (combined README check): how often does the earlier window precede the catch?
Earlier window = frames 0..12 of the 51-frame trace, i.e. 2.00 s to 1.52 s before release. releaseTime = seconds from
touch start to release. Window ends 1.52 s before release, so it lies wholly before touch start iff releaseTime < 1.52."""
import sys
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path("src").resolve()))
from basketball_shot_trace.dataset import list_games, event_bundle, family_of
src = Path("data/raw/source")
rows = []
for g in list_games(src):
    sh = pd.DataFrame(event_bundle(src, g)["shots"])
    j = sh[sh.shotType.eq("jumper")]
    for r in j.itertuples():
        rows.append((family_of(bool(r.catchAndShoot), r.complexShotType), r.releaseTime, r.complexShotType, bool(r.catchAndShoot)))
df = pd.DataFrame(rows, columns=["family", "releaseTime", "cst", "cs_flag"])
print("jumpers", len(df), df.family.value_counts().to_dict())
for fam in ["catch-and-shoot", "dribble-created"]:
    x = df[df.family == fam].releaseTime
    print(fam, "n", len(x), "null releaseTime", int(x.isna().sum()), "median", round(x.median(), 3),
          "share <1.52 (window wholly before touch)", round((x < 1.52).mean(), 3),
          "share <2.0 (window not wholly inside touch)", round((x < 2.0).mean(), 3),
          "share >=2.0 (window wholly inside touch)", round((x >= 2.0).mean(), 3))
x = df[(df.family == "catch-and-shoot")]
print("C&S via complexShotType=='catchAndShoot' but flag false/releaseTime>1.5:", int(((x.cst == "catchAndShoot") & (x.releaseTime > 1.5)).sum()))
print("C&S releaseTime max", x.releaseTime.max())
