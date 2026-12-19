# CLOSING_PLACEBO result

Spec: `CLOSING_PLACEBO_SCOPE.md` (commit 5ff8411), followed unchanged. Every number below is copied from
`reports/closing_placebo_output.txt`, the stdout of `scripts/closing_placebo.py` on all 10 games. The pattern was seen
in fresh-eyes probe p14 before pre-registration (spec "Disclosure"); this is formal inference and a blind-style
re-measurement of a seen pattern, not discovery. The paper must say so.

## Resolutions (decided before looking at results)
1. Figures: the spec names none, so none are produced.
2. Bootstrap: each draw is one `rng.integers(0, 10, size=10)` call on `default_rng(20261009)`; the 2,000 draws are
   generated once and reused for every statistic. Each family's statistic is the pooled mean over the resampled games'
   shots (sum over resampled games / count). Games are indexed in `list_games` order.
3. "Excludes 0" means the percentile interval lies wholly above or wholly below 0. SE uses ddof = 1.
4. p-value: tail shares are inclusive (share of draws <= 0 and >= 0); p = 2 x the smaller, floored at 1/2000 and capped
   at 1. BH is the standard step-up at q = 0.05 over the nine tests.
5. S1 uses all sample shots; the share threshold is W >= 2.0 ft inclusive. S2, S3, S4 are subsets of the sample
   (S2: indices 13 and 25 non-null; S3: see 7; S4: all four same-defender distances non-null).
6. Leave-one-game-out: the family's mean over the other nine games.
7. S3 nearest defender at a frame = nearest among the chance's `defPlayerIds` with a position in that frame (as in
   `build_trace`). A shot qualifies only if at all four frames the shooter and that defender have `isDetected == 1`.
8. S4 defender = the nearest at release (index 50); distance null if the shooter or that defender is missing at any of
   the four frames.
9. Reading rule for S3/S4 "disagreeing in sign or detection": detection is judged by the same 97.5% CI criterion as the
   primary, applied to the S3/S4 mean D.

## Sample chain
| step | all | catch-and-shoot | dribble-created |
|---|---:|---:|---:|
| 1. `build_jumper_dataset` jump shots | 691 | 372 | 316 (+3 other) |
| 2. family in the two kept | 688 | 372 | 316 |
| 3. `distance_trace` non-null at 0, 12, 38, 50 | 684 | 371 | 313 |

Counts match the spec's expected 691 / 372 / 316. All 10 games contribute shots to both families (24 to 49 per game).

## Primary (mean D = W(0) - W(38), feet; 2,000 game-clustered draws; MDE = 2.8 x SE)
| family | n | mean D | SE | MDE | 97.5% CI | 95% CI | leave-one-game-out | verdict |
|---|---:|---:|---:|---:|---|---|---|---|
| catch-and-shoot | 371 | +4.795 | 0.128 | 0.358 | [+4.544, +5.112] | [+4.572, +5.071] | [+4.695, +4.857] | **Detected** |
| dribble-created | 313 | +0.190 | 0.144 | 0.404 | [-0.154, +0.489] | [-0.094, +0.464] | [+0.132, +0.298] | **Not detected** |

Components: catch-and-shoot mean W(0) +3.51 ft vs mean W(38) -1.29 ft (share >= 2 ft 0.774 vs 0.054, matching p14).
Dribble-created mean W(0) +0.93 ft vs W(38) +0.74 ft (share >= 2 ft 0.214 vs 0.214).

## Secondaries (not gating; BH q = 0.05 over S1 to S5, nine tests)
| test | family | n | estimate | 97.5% CI | p | BH |
|---|---|---:|---:|---|---:|---|
| S1 share difference | C&S | 371 | +0.720 | [+0.666, +0.777] | 0.0005 | reject |
| S1 | dribble | 313 | 0.000 | [-0.056, +0.053] | 0.982 | no |
| S2 W(0)-W(25) | C&S | 371 | +3.484 | [+3.202, +3.788] | 0.0005 | reject |
| S2 | dribble | 313 | +0.780 | [+0.501, +1.067] | 0.0005 | reject |
| S3 detected-only D | C&S | 331 | +4.884 | [+4.564, +5.225] | 0.0005 | reject |
| S3 | dribble | 274 | +0.221 | [-0.133, +0.515] | 0.129 | no |
| S4 same defender D_same | C&S | 370 | +4.051 | [+3.786, +4.360] | 0.0005 | reject |
| S4 | dribble | 313 | +0.064 | [-0.314, +0.415] | 0.630 | no |
| S5 contrast (C&S minus dribble) | both | 684 | +4.605 | [+4.253, +4.926] | 0.0005 | reject |

p = 0.0005 is the 1/2000 floor (no draw on the other side of 0). S3 and S4 agree with the primary in sign and in
detection for both families, so the alignment-dependence flag does not fire.

## Reading
- **Catch-and-shoot: detected.** Closing in the final 0.48 s exceeds closing in the window ending 1.52 s earlier by
  4.8 ft (97.5% CI 4.5 to 5.1), far above the MDE of 0.36 ft. It holds with detected-only frames (S3) and with the
  defender held fixed (S4, 4.1 ft, so defender switching explains about 0.7 ft of the 4.8, not the effect). Per the
  spec, the placebo window usually precedes the catch (median release time 0.80 s), so this compares against earlier
  play, not against "no closeout". The nearer placebo (S2) also shows 3.5 ft.
- **Dribble-created: not detected.** Mean D is +0.19 ft, 97.5% CI [-0.15, +0.49], MDE 0.40 ft. The final-window closing
  (mean +0.93 ft) is the same size as the earlier-window movement (+0.74 ft), and the share at or above 2 ft is
  identical (0.214 in both windows). Per the spec the draft's dribble-created recovery claim is dropped or restated as
  a bound: the final-window excess over 1.5 s earlier is at most about 0.5 ft (97.5% upper bound). S2 against the nearer
  window (ending 1.0 s before) is positive (+0.78 ft, rejected by BH), so some excess exists over the nearer
  window; it is a secondary and not gating, and the pre-registered primary placebo is the one stated above.
- S5: the families differ by 4.6 ft, as the draft's contrast implies.

## Caveats
- Only 10 game clusters; the bootstrap CI may be too narrow. Leave-one-game-out ranges stay on the same side of 0 and
  within about 0.1 ft of the estimate for both families, which is the check the spec names.
- The pattern was seen before pre-registration (p14); disclosed above.
- Nearest-defender identity can switch; S4 addresses this (effect shrinks by about 0.7 ft for catch-and-shoot, not
  for dribble-created).
- Extrapolated positions and about 1.8 ft position error are in all traces; S3 keeps 331 of 371 and 274 of 313 shots (79 dropped in total) and
  does not change the result.
- The placebo window is not a null for catch-and-shoot: it is earlier play, often before the catch.
- No blind verification has been run by this report; the spec lists `verify/` files that this run did not produce.
