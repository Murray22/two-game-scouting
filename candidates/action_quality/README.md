# Marked actions and vendor shot quality: a bounded null and one own-drive gap in ten ACB games

## Summary

Half-court shots after a marked pick-and-roll, off-ball screen, handoff or drive-and-kick are not scored detectably differently by SkillCorner's shot-quality model than shots with no marked action, at the same location and shot type. Differences outside about -4.1 to +1.7 points are excluded. One family stands out: a shooter's own drive scores about 9 points lower than no-action shots. The test was pre-registered and an independent blind rebuild reproduced its numbers.

## The question

When a team runs a pick-and-roll, screen, handoff or drive-and-kick, does the shot that follows come out better than a shot with no marked action, given where it is taken and what kind of shot it is?

The outcome is SkillCorner's own `shotQuality` (0 to 100). This measures what the vendor model rewards, not makes.

## Data and the action label

SkillCorner's Liga ACB 2025-26 dynamic events for the 10 published games. No tracking, no other data.

Each shot gets one label. A marked event on the shooter's touch or the completed pass into it counts if it is in the same chance and within 8 seconds before release. The latest wins. The label never reads outcome, assist, foul or contest fields. We drop shots with no touch or missing fields, transition shots and second-chance shots, leaving 1,060 of 1,459.

Groups: pick-and-roll (PNR, 370), off-ball screen (OBS, 86), handoff (HAND, 50), the passer's drive then a pass to the shooter (DRV_KICK, 61), the shooter's own drive (DRV_SELF, 201), isolation (ISO, 56), post (POST, 55), and NONE, no marked event (181). ACT pools the first four (567), 65% pick-and-roll.

NONE is a mixed reference group: 70 of 181 are catch-and-shoot threes.

## What was compared

Linear regression of `shotQuality` on distance, distance squared, angle, a three-point flag and shot type, plus group indicators, NONE as reference. Defender distance and contest level are left out on purpose: they are how an action makes a shot open, and the vendor model uses contest. A separate run adds defender distance back.

Intervals come from resampling the 10 games 2,000 times. "Detected" means the 95% interval excludes zero; otherwise "not detected". The primary test, ACT against NONE, was fixed in advance. Twelve secondary tests are corrected for multiple testing (Benjamini-Hochberg, q = 0.05).

## Results

**Marked actions, null.** ACT minus NONE is -1.24 points (95% CI -4.14 to +1.65). Not detected. The smallest effect this design could detect is 4.18 points. Pick-and-roll alone is -2.07 (-5.27 to +1.06). Five model variants give -2.20 to +0.03, every interval including zero.

![Difference in shotQuality against no-action shots, by family](../../figures/action_quality_forest.png)

*Figure 1. Difference in `shotQuality` (points, 95% CI) against no-action shots at the same location and shot type. The top row pools PNR, OBS, HAND and DRV_KICK. The band is the primary test's minimum detectable effect, ±4.2 points.*

**Own drive.** DRV_SELF is -9.14 points (-12.13 to -6.13), adjusted p 0.006, the only one of 12 secondary tests that survives correction. POST (-8.53 to -0.14) does not (adjusted p 0.156). Unadjusted means are 38.5 against 43.3 for NONE. The adjusted gap is larger because 1 of 201 own-drive shots is a three, while 70 of 181 NONE shots are catch-and-shoot threes.

Adding defender distance at release barely moves it (-8.83, Table 1). For the pooled marked-action contrast, the change is -0.03 points (-0.49 to +0.45).

| Own drive against NONE | Points | 95% CI |
|---|---|---|
| As run | -9.14 | -12.13 to -6.13 |
| Plus defender distance | -8.83 | -11.53 to -6.02 |
| Layups only (post hoc) | -16.51 | -22.42 to -9.15 |
| Two-pointers only (post hoc) | -11.56 | -16.68 to -5.85 |

*Table 1. Dropping any one game (post hoc) gives -10.30 to -8.03.*

**Makes.** The make/miss check cannot detect anything at this size. The odds ratio is 0.89 (0.62 to 1.28) for marked actions and 0.61 (0.31 to 1.06, post hoc) for own drives. Neither is detected.

## What it means, and what it doesn't

Against the vendor's model, a shot after a pick-and-roll, screen, handoff or kick is not rated better or worse than a no-action shot of the same type and location, within about -4.1 to +1.7 points. A shot at the end of a player's own drive is rated about 9 points lower.

This is association only. The pooled null cannot rule out opposite-signed families; single-family detectable effects run from 3.9 to 6.0 points. The own-drive result does not say drives are poor shots. The vendor score may use drive-related inputs we cannot see, may have been fit on these shots, and comes from the same tracking as the labels.

## Limits

- Ten games, ten clusters.
- Labels are a convention: 523 of 956 labelled shots (55%) qualify for two or more families.
- Label coverage differs by family, and NONE is small and heterogeneous.
- Shot type is adjusted for, which can hide part of an action's effect. With location only the primary is -2.20 (-5.39 to +0.83).
- No shooter-skill control.

## How it was checked

The spec, [ACTION_QUALITY_SCOPE.md](../../ACTION_QUALITY_SCOPE.md), was frozen before any analysis code existed, and the run was done once (a failure rule was corrected after an early stop, before the affected number existed; see `reports/action_quality.md`). A blind rebuild from the spec text matched every number within 0.01, sharing the seed and resample construction. The own-drive layup, two-pointer, leave-one-game-out and make/miss checks were post hoc.

## Reproduce

Clone to `~/projects/analytics-cup-basketball`; the script reads that path and imports the label code from `fresh_eyes/probes/aq_links.py`.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'
python scripts/acquire_data.py     # fetches the 10 games from SkillCorner's public repo
python scripts/action_quality.py   # writes reports/action_quality_output.txt and figures
```
