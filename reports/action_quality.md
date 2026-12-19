# ACTION_QUALITY: run report

Spec: `ACTION_QUALITY_SCOPE.md` at `db797be` (frozen, not edited). Script: `scripts/action_quality.py`; every number below is
from `reports/action_quality_output.txt` (all 10 games, seed 20261009, 2,000 game-clustered bootstrap draws). Shared label and baseline
code: `fresh_eyes/probes/aq_links.py`, imported unchanged (blob hash asserted equal to commit `6ea3f27`).

## Resolutions (where the spec was ambiguous; decided before results, most literal reading)
1. Bootstrap draws: for each of 2,000 draws, `rng.integers(0, 10, 10)` indexes the 10 games (sorted ascending by id) and all their
   rows are used; the identical 2,000 draws serve every model, including models on subsamples (R2, R3, S2, R4, R5).
2. CI: `np.percentile` 2.5 and 97.5 of the bootstrap statistic; SE = SD (ddof 1); MDE = 2.8 x SE; two-sided p = 2 x the smaller tail
   share of the draws (at or below 0 / at or above 0), floored at 1/2000.
3. Standardisation: `dist`, `dist2` (square of raw distance, then standardised) and `ang` are standardised over each model's own
   analysis sample; `three`, shot-type dummies, group dummies and `closestDefDist` (raw feet) are not. Reference shot type LAYUP.
4. A draw "fails" if an exception occurs, the statistic is non-finite, a group column is empty, or a group coefficient is not
   identified (a group column in the span of the other columns). Collinearity among BASE columns alone does not count (see Deviation 1).
5. S2: the model is fit only on the two groups (transition-chance shots not second-chance, any label, against half-court NONE),
   BASE + a transition indicator; standardised over that sample.
6. S3: D is formed draw by draw from the primary and primary + `closestDefDist` fits. Figure 2 uses S1 with and without `closestDefDist`.
7. S4 outcome is `outcome` (made = 1). S4 failures also include non-convergence in 100 iterations (none occurred).
8. S5: full family model with PNR split into PNR_over and PNR_other by the `bhrDefType` of the labelled (latest-frame) pick; statistic
   coef(PNR_over) - coef(PNR_other). The other six families stay in the model, so the baseline uses all shots.
9. S6: closeout indicator = a closeout on T0, same chance, 0 < release - closeout `startFrame` <= 200, no other condition.
10. R1 drops the shot-type dummies only. R2 keeps NONE plus labelled shots whose qualifying events belong to exactly one family. R3 keeps
    every shot (ACT, NONE, OTHER) in cells with at least 10 ACT and 10 NONE shots. R4 recomputes labels and the whole sample chain at
    150 and 250 frames. R5 uses hops 0, 1 and 2; for R5 only, a drive on T-2 is DRV_KICK (a teammate's drive upstream; `aq_links`
    would call it DRV_SELF).
11. BH covers the 12 secondary tests S1 (7), S2, S3, S4, S5, S6; the primary and R1 to R5 are outside it.
12. The report adds a descriptive table of n and unadjusted mean `shotQuality` by label (no test; not in the spec).

## Deviations and run-time events
1. First run STOPped at R3: my failure rule treated rank deficiency of any column as a failed draw, but in the R3 subsample `three` is a
   function of the shot-type dummies (all five cells are all-three or all-two), so every draw "failed". I changed the rule to resolution 4
   before any R3 number existed. All results up to R3 are byte-identical before and after the change (diffed). No spec definition,
   threshold, inference or seed changed.
2. Figure layout was fixed twice (clipped labels); numbers unchanged (diffed).
3. S6 realised count 329, not the p19 count of 332 (p19 did not apply the 200-frame cap); the spec said to report the realised count.

## Sample chain (all steps equal the spec)
1,459 shots; 1,378 with `touchId`; 1,358 with `shotQuality`, location and shot type; 1,159 half-court; **1,060 not a second chance**.
Groups: ACT 567 (PNR 370, OBS 86, DRV_KICK 61, HAND 50), NONE 181, OTHER 312 (DRV_SELF 201, ISO 56, POST 55). NONE per game 10 to 29.
Gates: ACT >= 300, NONE >= 100, NONE >= 5 in 10 of 10 games: PASS. **Positivity 0.764 (gate 0.70): PASS.** All families >= 50.
Descriptive (unadjusted, no test) mean `shotQuality`: DRV_KICK 46.1, NONE 43.3, POST 42.7, PNR 41.5, OBS 38.6, DRV_SELF 38.5, HAND 38.5,
ISO 36.3.

## Primary
gamma_ACT = **-1.24 points, 95% CI [-4.14, +1.65], SE 1.49, MDE 4.18 points**, p 0.419; 0 of 2,000 draws failed. **Not detected.**
(Planning MDE in the spec was 3.79.) Marked-action half-court shots (mostly pick-and-roll, 65%) are not distinguishable in vendor shot
quality from half-court shots with no marked action, at the same location and shot type; differences outside about -4.1 to +1.7 points
are excluded.

## Secondaries (BH at q = 0.05, 12 tests)
| Test | Estimate (95% CI) | MDE | p | BH-adj p | Decision |
|---|---|---|---|---|---|
| S1 PNR (n 370) | -2.07 [-5.27, +1.06] | 4.53 | 0.209 | 0.418 | no |
| S1 OBS (86) | -0.63 [-3.84, +3.05] | 4.90 | 0.755 | 0.824 | no |
| S1 HAND (50) | -1.48 [-4.79, +1.75] | 4.62 | 0.373 | 0.497 | no |
| S1 DRV_KICK (61) | +1.48 [-1.18, +4.33] | 3.89 | 0.254 | 0.435 | no |
| **S1 DRV_SELF (201)** | **-9.14 [-12.13, -6.13]** | 4.27 | 0.0005 | **0.006** | **reject** |
| S1 ISO (56) | -2.71 [-7.34, +1.17] | 6.01 | 0.166 | 0.398 | no |
| S1 POST (55) | -3.65 [-8.53, -0.14] | 6.02 | 0.039 | 0.156 | no |
| S2 transition vs NONE (199 vs 181) | +3.01 [+0.25, +5.70] | 3.92 | 0.029 | 0.156 | no |
| S3 D through defender distance | -0.03 [-0.49, +0.45] | 0.69 | 0.910 | 0.910 | no |
| S4 make/miss, ACT | log-OR -0.12 (OR 0.887 [0.623, 1.284]) | OR outside [0.60, 1.68] | 0.538 | 0.646 | no |
| S5 PNR over (272) vs other (98) | -0.99 [-3.19, +1.32] | 3.20 | 0.363 | 0.497 | no |
| S6 closeout overlay (329 shots) | -1.64 [-3.22, +0.27] | 2.49 | 0.094 | 0.282 | no |

S3: with `closestDefDist` added the primary moves from -1.24 to -1.21; the primary is not detected, so no share is reported. S4: 1 of
2,000 draws failed, 0 non-converged; the make/miss MDE is wide and it says nothing about equality. Only DRV_SELF survives BH.

## Robustness (outside BH; primary model refit)
- R1 BASE without shot type: -2.20 [-5.39, +0.83], MDE 4.46.
- R2 exactly one qualifying family (ACT 293, NONE 181): +0.03 [-2.49, +3.07], MDE 3.93.
- R3 common support (5 cells; ACT 433, NONE 151, n 754): -2.04 [-5.60, +1.43], MDE 5.17.
- R4 window 6 s (ACT 562, NONE 192): -1.01 [-3.58, +1.59]; 10 s (identical sample to 8 s): -1.24 [-4.14, +1.65].
- R5 T-2 included (ACT 643, NONE 102): -0.56 [-3.59, +2.07], MDE 3.96.
None is detected and all agree in the sense that every CI contains 0.

## Reading
- **Primary, not detected:** no detectable difference in vendor shot quality between marked-action and no-action half-court shots beyond
  location and shot type in 10 games; differences outside [-4.1, +1.7] points are excluded. The pooled null does not rule out
  opposite-signed families, and S1 gives each family with its MDE: every family CI includes 0 except DRV_SELF and POST, and POST's
  upper bound is -0.14 and it is not rejected under BH.
- **DRV_SELF (rejected under BH):** shots the shooter took at the end of his own drive are scored 9.1 points (CI 6.1 to 12.1) below
  half-court no-action shots at the same location and shot type; the gap is unchanged when defender distance is added (-8.8). This is
  an adjusted association against a heterogeneous reference group (NONE includes many open layups and catch-and-shoot threes), not a
  statement about drives. The vendor score may use drive-related inputs we cannot see.
- **S3:** defender distance at release carries none of the primary or the drive result in this sample (D -0.03, MDE 0.69); the
  vendor's gap to the NONE group is not explained by release openness as measured by `closestDefDist`.
- **S4:** make/miss cannot confirm or deny any of this at OR 0.60 to 1.68.
- **Transition:** transition-chance shots score about 3 points above half-court no-action shots (CI 0.25 to 5.70) but do not survive BH
  (0.156). Report as an estimate only.
- No "creates" wording without the caveat that these are adjusted associations in 10 games.

## Caveats
Power (primary MDE 4.2 points; single families 3.9 to 6.0), a heterogeneous NONE reference (R5 shows its size matters: 102 shots when
T-2 is added), 55% of labelled shots qualify for two or more families (R2), label coverage differing by family, circularity with a vendor
model built on the same tracking, 10 game clusters, and no shooter-skill control. The spec's threats list applies in full.

## Files
`scripts/action_quality.py`, `reports/action_quality_output.txt`, `figures/action_quality_forest.png`,
`figures/action_quality_through_distance.png`.
