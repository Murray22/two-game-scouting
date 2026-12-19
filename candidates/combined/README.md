# The last half second: contest before release, and shot quality

## Summary

This entry reads the nearest defender at release and again 0.5 s earlier. In ten ACB games, catch-and-shoot defenders close 4.80 ft more in the final 0.48 s than in the window ending 1.52 s earlier, mostly by moving (post hoc). For dribble-created shots the answer is unresolved (window-dependent). Late recovery has no detectable association with makes once release distance is fixed, and does not help held-out prediction. SkillCorner's `shotQuality` does rise with it.

## The measurement

Data: SkillCorner's Liga ACB 2025-26 open data, the 10 games with tracking (25 Hz). The unit is a jump shot: 691 in all, 372 catch-and-shoot, 316 dribble-created (pull-up, stepback, shake-and-raise, off-move) and three others. For each shot, d is the distance from the shooter to the nearest player on the defending team, chosen per frame. Recovery R is d at onset (12 frames, 0.5 s, before release) minus d at release, in feet. Positive R means the defender closed.

To give R a baseline, the same closing is measured in an earlier window, the 12 frames ending 1.52 s before release. D is the final window's closing minus the earlier window's.

![Mean distance before release](figures/fig_combined_closing.png)

*Figure 1. Mean distance by family, with both windows shaded and the change in each.*

## Catch-and-shoot closeouts arrive late

D is +4.80 ft (97.5% CI 4.54 to 5.11, 371 shots, minimum detectable effect 0.36): detected. Defenders close 3.5 ft in the final window and open 1.3 ft in the earlier one; 77% close by 2 ft or more at the end, 5% did earlier. Dropping any one game leaves D between 4.69 and 4.86. It holds on shots where shooter and defender are tracked, not extrapolated (+4.88), and against a nearer window (+3.48). A post hoc split attributes 3.9 of the 4.8 ft to defender movement, the rest to the shooter stopping.

The pattern was seen in an exploratory probe before pre-registration, so the test adds game-clustered inference and a blind re-derivation, not discovery. For 98.4% of catch-and-shoot shots the earlier window lies wholly before the touch (post hoc), so the comparison is with earlier play, not with no closeout.

## Dribble-created closeouts: unresolved (window-dependent)

The pre-registered primary D is +0.19 ft (97.5% CI -0.15 to 0.49, 313 shots, MDE 0.40): not detected. The pre-registered nearer-window secondary, ending 1.0 s before release, detects a small excess, +0.78 ft (0.50 to 1.07), as does an 8-frame window (post hoc, +0.28). The conclusion depends on the comparison window. Post hoc, these defenders close about 1.7 ft in both windows while shooters move away, so most of the 0.93 ft final-window R is background movement. Any late closing is about 1 ft or less (post hoc).

## Does late recovery matter for shot quality?

A logistic model of makes (238 of 687 shots) on recovery per SD (2.16 ft), holding fixed release distance, shot distance and its square, three-point status and family, gives an odds ratio of 1.008 (95% CI 0.782 to 1.270): not detected. The design could only detect odds ratios outside 0.715 to 1.399, so the bound is wide. It is the same on tracked frames only (1.004), and at 0.4 s and 0.8 s leads and without blocked or fouled shots (post hoc).

Held out by game, adding recovery makes prediction worse in 10 of 10 games (Table 1).

|Quantity|Estimate|Interval|Reading|
|---|---|---|---|
|Closing D, catch-and-shoot (ft)|+4.80|97.5% CI 4.54 to 5.11|detected|
|Closing D, dribble-created (ft)|+0.19|97.5% CI -0.15 to 0.49|not detected, MDE 0.40; unresolved|
|Makes, odds ratio per SD of R|1.008|95% CI 0.782 to 1.270|not detected, MDE 0.715 to 1.399|
|`shotQuality` per SD of R (points)|+2.34|95% CI 1.80 to 2.73|detected|
|Held-out log loss: constant rate, base model, base + R|0.6473, 0.6521, 0.6542||R worse in 10 of 10 games|
|Held-out log loss: `shotQuality`/100|0.6386|gain over constant -0.0087 (-0.0179 to +0.0015)|post hoc|

*Table 1. Results; the last row is post hoc.*

There is a tension. After the same adjustments, the vendor's `shotQuality` rises 2.34 points per SD of recovery. On held-out games it scores slightly better than the constant rate, within noise (post hoc), and may have been fit on these shots. Makes themselves show no recovery effect at this sample size. `shotQuality` is SkillCorner's model on the same tracking, so the slope partly reflects its inputs.

## Also tested

A separate pre-registered test on 1,060 half-court shots: those after a marked pick-and-roll, screen, handoff or drive-and-kick are not scored detectably differently by `shotQuality` than shots with no marked action (-1.24 points, 95% CI -4.14 to +1.65, MDE 4.18). A shooter's own drive scores 9.14 points lower than those no-action shots, a mixed group (-12.13 to -6.13), surviving multiple-testing correction; makes cannot tell (odds ratio 0.61, 0.31 to 1.06, post hoc).

## Limits

- Ten games. Intervals resample games, and with ten clusters they may be too narrow.
- Positions are partly extrapolated: mean error is 1.5 to 1.9 ft overall, 4.4 to 5.1 ft on extrapolated positions. Results are means, not per-shot readings.
- No shooter-skill control. The nearest defender is chosen per frame and can change.
- Associations, not causes.
- Blind re-derivations shared the bootstrap seed: they check the code, not the sampling.

## What the code gives you

`basketball_shot_trace` turns SkillCorner's public event and tracking files into nearest-defender distance over the two seconds before any release, and one row per jump shot. Each test has a spec frozen before its code (`*_SCOPE.md`), a script that writes its own report, and a blind re-derivation in `verify/`. The figure script stops if its numbers drift from the verified report, and a test proves it. [`docs/CLAIMS.md`](docs/CLAIMS.md) traces every number here to its source.

## Run it

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'
python scripts/acquire_data.py   # downloads and checksums the 10 games
python scripts/build.py          # every number and figure above, about 8 to 10 min
pytest   # tested on Python 3.12 and 3.14
```
