# TWO_GAME_RECOVERY: result

Pre-registered in `TWO_GAME_RECOVERY_SCOPE.md` (commit 624d54c). Every number below is formatted from `reports/two_game_recovery_output.txt`, written by `scripts/two_game_recovery.py` run on all the data.

## Resolutions

Decided before any result was looked at; the script implements exactly these.

R1. **Season rows after alias mapping.** Both sources are mapped to canonical ids. A player with a `team_name == "total"`
row uses that row. Otherwise, if the alias file maps several season ids to one canonical id (same team, separate rows),
those rows are summed, since the spec's "single team row" does not exist for them. Counts of both cases are in the data
section below.
R2. **"Appears in a tracked game"** (the pool for L_T and m_T) = a canonical id on the roster of any of the 10 games
(`*_game_data.json`, both teams). This is the broader reading (includes rostered players with no recorded action) so no
tracked player can leak into the league average.
R3. **T6 denominator.** Possessions are every row of the `possessions` table whose `offPlayerIds` contains the player;
numerator is every row of `picks` with the player as `ballhandlerId`. The 20% rule counts players with tracked
possessions **and** a picks season row; players with no picks season row are not counted either way (the count that
treats them as inconsistent is printed beside it). A pair is inconsistent when season x < tracked x or season n < tracked n.
R4. **Variance in m_T** is the sample variance (ddof = 1) of the season rates, unweighted, over players in no tracked game
with season n >= 20; L in the m formula is the pooled L_T over all players in no tracked game. For T6 the formula is used
as written, rates above 1 included.
R5. **Dropping and stops.** The stop rule and the sample chain are evaluated on the primary sample (T6 out if the rule drops
it); the all-six counts are printed beside them. A metric with zero kept pairs is left out of D.
R6. **Negative m_T.** The spec defines no value for a negative method-of-moments result (undefined as a prior strength).
It is clipped at 0 (S = R); the unclipped value is printed.
R7. **Bootstrap.** `numpy.random.default_rng(20261118)`; players are the canonical ids with at least one kept pair in the
analysis being resampled (primary and sensitivity each use their own player set and a fresh generator with this seed).
L_T and m_T are held fixed across resamples (they come from players outside the tracked games). Bootstrap SE uses ddof = 1.
Percentile CI uses the 2.5 and 97.5 percentiles. The per-metric CIs in secondary 1 use the primary resamples.
R8. **"S beats R / L"** is a strict squared-error comparison per pair; ties are reported separately.
R9. **Leave-one-game-out.** Tracked counts are rebuilt from the other nine games; the target subtracts those nine games'
tracked counts from the season total, and the consistency and other-n >= 20 rules are re-applied. L_T and m_T are held at
the all-data values. Sensitivity (secondary 3) keeps tracked n >= 1 and requires season n >= 20.
R10. **Team choice.** Cells are (player on that team's roster in the games it played) x (metric in the primary) with
tracked n >= max(m_T, 1), tracked n counted over all 10 games; no consistency or other-n filter. Ties go to Dreamland.
R11. **Tracked trials.** T1 uses all shots with a `shooterId`; T2 drives with direction `left` or `right`; T3 to T5 all
drives with a `ballhandlerId`.
R12. **Scripted report.** The report and its figure are written by the same script run that writes the output file, so
every number in it is from that run.

## Data and sample chain

- Tracked games: 10. Rostered canonical players in any of them: 208.
- Season shots file: 326 rows, 308 canonical players; 5 players use a `total` row; 8 players are alias-merged sums.
- Season drives file: 301 rows, 284 canonical players; 5 players use a `total` row; 7 players are alias-merged sums.
- Season picks file: 319 rows, 301 canonical players; 5 players use a `total` row; 8 players are alias-merged sums.
- T6 rule: 3 of 205 players with tracked possessions and a picks season row are inconsistent (0.0146; 0.0146 if players with no season row are counted). Threshold 0.20: T6 kept in the primary.

| Metric | Pairs with a tracked trial | No season row | Inconsistent (dropped) | Other-games n < 20 (dropped) | Kept |
|---|---|---|---|---|---|
| T1 Three-point share of attempts | 191 | 0 | 1 | 10 | 180 |
| T2 Drives to the left | 138 | 0 | 0 | 26 | 112 |
| T3 Drive ends in a kick-out | 138 | 0 | 0 | 26 | 112 |
| T4 Drive ends in a shot at the rim | 138 | 0 | 0 | 26 | 112 |
| T5 Drive comes off a pick | 138 | 0 | 0 | 26 | 112 |
| T6 Pick-and-roll handler rate (per possession) | 205 | 0 | 3 | 4 | 198 |

## Prior strength and league average

| Metric | L_T | m_T used | raw m | V_between | players in pool | players in fit |
|---|---|---|---|---|---|---|
| T1 | 0.4140 | 4.187 | 4.187 | 0.046767 | 101 | 67 |
| T2 | 0.5232 | 39.150 | 39.150 | 0.006213 | 87 | 44 |
| T3 | 0.2925 | 33.626 | 33.626 | 0.005976 | 87 | 44 |
| T4 | 0.3879 | 31.385 | 31.385 | 0.007331 | 87 | 44 |
| T5 | 0.4576 | 3.645 | 3.645 | 0.053440 | 87 | 44 |
| T6 | 0.0964 | 7.396 | 7.396 | 0.010371 | 94 | 83 |

## Primary

Metrics in D: T1, T2, T3, T4, T5, T6, equal weight; 200 players in the bootstrap (2000 resamples, seed 20261118).

**D = -0.006847**, 95% percentile CI [-0.008743, -0.003905], bootstrap SE 0.001240, **MDE = 0.003472** (2.8 x SE). Negative D means the shrunk estimate had lower error than both the raw two-game rate and the league average.

Verdict: **DETECTED** (CI excludes 0).

## Secondaries

### 1. Per-metric error (mean squared error against the other-games rate; 95% player-bootstrap CIs)

| Metric | Kept | MSE R | MSE L | MSE S | S beats R | S beats L |
|---|---|---|---|---|---|---|
| T1 | 180 | 0.04525 [0.03285, 0.05912] | 0.05048 [0.04203, 0.05927] | 0.02342 [0.01937, 0.02805] | 106 of 180 (ties 0) | 117 of 180 (ties 0) |
| T2 | 112 | 0.12061 [0.09728, 0.14644] | 0.01009 [0.00747, 0.01309] | 0.00984 [0.00726, 0.01277] | 99 of 112 (ties 0) | 60 of 112 (ties 0) |
| T3 | 112 | 0.07862 [0.05542, 0.10499] | 0.00806 [0.00584, 0.01090] | 0.00782 [0.00549, 0.01060] | 88 of 112 (ties 0) | 64 of 112 (ties 0) |
| T4 | 112 | 0.09883 [0.07573, 0.12489] | 0.01008 [0.00749, 0.01310] | 0.00952 [0.00661, 0.01297] | 93 of 112 (ties 0) | 56 of 112 (ties 0) |
| T5 | 112 | 0.07587 [0.05142, 0.10253] | 0.06032 [0.04740, 0.07374] | 0.03843 [0.02928, 0.04846] | 71 of 112 (ties 0) | 70 of 112 (ties 0) |
| T6 | 198 | 0.02598 [0.01783, 0.03598] | 0.01226 [0.00956, 0.01544] | 0.01596 [0.01128, 0.02114] | 90 of 198 (ties 0) | 136 of 198 (ties 0) |

### 2. Crossover (actions needed before a two-game number is worth as much as the league average)

| Metric | m_T (tracked actions) |
|---|---|
| T1 Three-point share of attempts | 4.187 |
| T2 Drives to the left | 39.150 |
| T3 Drive ends in a kick-out | 33.626 |
| T4 Drive ends in a shot at the rim | 31.385 |
| T5 Drive comes off a pick | 3.645 |
| T6 Pick-and-roll handler rate (per possession) | 7.396 |

### 3. Sensitivity (no subtraction; target is the full season rate; inconsistent pairs kept)

Kept pairs: T1 182, T2 114, T3 114, T4 114, T5 114, T6 202.

D = -0.007920, 95% CI [-0.009708, -0.005215], MDE 0.003198. Gap to the primary D: -0.001072.

### 4. Leave one game out

D ranges from -0.007707 to -0.006120 over the ten left-out games (all-data D -0.006847).

| Left-out game | Kept pairs | D |
|---|---|---|
| 114086 | 761 | -0.006611 |
| 114099 | 730 | -0.006955 |
| 114169 | 741 | -0.007233 |
| 114234 | 808 | -0.006870 |
| 114243 | 741 | -0.007207 |
| 178442 | 731 | -0.006120 |
| 179612 | 717 | -0.006321 |
| 184439 | 728 | -0.007200 |
| 188630 | 770 | -0.007707 |
| 191313 | 817 | -0.007320 |

## Team choice

| Team | Cells with tracked n >= m_T |
|---|---|
| Breogan (1322) | 25 |
| Zaragoza (1331) | 30 |
| Dreamland (1328) | 34 |

Most cells wins: **Dreamland**.

## Caveats

- Event labels (pick, drive, direction, end type) are SkillCorner model outputs; the season files are the same vendor's aggregates, so agreement between the two sources is not independent evidence about the court.
- The season files may not contain every tracked game for every player; the subtraction and the consistency filter handle this only by dropping pairs where the season count is below the tracked count.
- Players with several season rows are handled by resolution R1; the sensitivity analysis does not apply the consistency filter.
- m_T comes from players outside the tracked games, who may differ from tracked players in minutes and role; the test measures estimation error against other games, nothing else.
- T6 uses the season file's `possessions_played` as the denominator; what that column counts is not documented here.
- The bootstrap resamples players only; games are not resampled, and a game-level check is secondary 4.

## Post hoc: T6 with direct picks (POST HOC, not pre-registered)

Reason: the spec-flaw note in `TWO_GAME_RECOVERY_SCOPE.md` records that the season `handler_total_picks` matches direct picks only. Here the T6 numerator counts only picks with `direct == True`; denominator, season side, sample rules, seed and resolutions are unchanged. This sits beside the registered primary above, which stands as run. Generated from `reports/two_game_recovery_posthoc_output.txt` (`scripts/two_game_recovery.py --posthoc`).

T6-direct sample chain: pairs with a tracked trial 205; no season row 0; inconsistent 0; other-games n < 20 4; kept 201. Players with inconsistent denominators or numerators: 0 of 205 (0.0000).

L_T = 0.0964; m_T = 7.396 (raw 7.396; V_between 0.010371).

| Metric | Kept | MSE R | MSE L | MSE S | S beats R | S beats L |
|---|---|---|---|---|---|---|
| T1 | 180 | 0.04525 [0.03335, 0.05926] | 0.05048 [0.04214, 0.05893] | 0.02342 [0.01927, 0.02792] | 106 of 180 (ties 0) | 117 of 180 (ties 0) |
| T2 | 112 | 0.12061 [0.09629, 0.14581] | 0.01009 [0.00751, 0.01307] | 0.00984 [0.00728, 0.01279] | 99 of 112 (ties 0) | 60 of 112 (ties 0) |
| T3 | 112 | 0.07862 [0.05522, 0.10834] | 0.00806 [0.00581, 0.01086] | 0.00782 [0.00543, 0.01068] | 88 of 112 (ties 0) | 64 of 112 (ties 0) |
| T4 | 112 | 0.09883 [0.07532, 0.12518] | 0.01008 [0.00744, 0.01332] | 0.00952 [0.00662, 0.01311] | 93 of 112 (ties 0) | 56 of 112 (ties 0) |
| T5 | 112 | 0.07587 [0.05224, 0.10398] | 0.06032 [0.04726, 0.07355] | 0.03843 [0.02879, 0.04851] | 71 of 112 (ties 0) | 70 of 112 (ties 0) |
| T6d | 201 | 0.00535 [0.00267, 0.00972] | 0.01317 [0.01036, 0.01661] | 0.00354 [0.00231, 0.00517] | 62 of 201 (ties 0) | 169 of 201 (ties 0) |

| Post hoc D | D | 95% CI | MDE |
|---|---|---|---|
| T1-T5 + T6-direct | -0.007766 | [-0.009363, -0.005056] | 0.003083 |
| T1-T5 only | -0.008957 | [-0.010900, -0.005730] | 0.003688 |

Team-choice counts with T6-direct in place of T6 (the registered choice stands): Breogan 25; Zaragoza 30; Dreamland 34. Post hoc winner: Dreamland.

