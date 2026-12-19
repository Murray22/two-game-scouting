# RECOVERY_OUTCOME result (2026-10-09)

Spec: `RECOVERY_OUTCOME_SCOPE.md` (commit 0696544), followed unchanged. Script: `scripts/recovery_outcome.py`; every
number below is copied from `reports/recovery_outcome_output.txt` (all data, 10 games). Figures:
`figures/recovery_outcome_bootstrap.png`, `figures/recovery_outcome_quintiles.png`. The blind verification files named in
the spec are not part of this run.

## Resolutions (decided before looking at results)
- R1 Population SD (ddof=0) for standardising. "distance squared" is raw distance squared, then standardised.
- R2 Standardisation constants come from the analysis sample (primary, S1 training folds, S2, S3) and are held fixed in
  bootstrap refits. S4 is "the primary model" on its own subset, so it re-standardises over the S4 subset.
- R3 The 2,000 game resamples are generated once (`default_rng(20261009).integers(0, 10, (2000, 10))` over sorted game
  ids) and reused by the primary, S1, S2, S3 and S4.
- R4 Bootstrap p = min(1, 2 x smaller of share(draws <= 0), share(draws >= 0)), floored at 1/2000.
- R5 A singular or non-converged fit is a failed draw; the STOP rule (>1%) applies to the primary (0 failed). Secondary
  failures are reported (all 0).
- R6 S1 "detected" = 95% percentile CI of the pooled log-loss difference excludes 0; "improvement" = CI wholly below 0.
- R7 S4 nearest defender is found separately at each of release-12 and release among the chance's `defPlayerIds` tracked
  in that frame; shooter and that defender need `isDetected == 1` at both frames; a missing frame or untracked shooter
  excludes the shot.
- R8 Log loss clips p to [1e-15, 1-1e-15]; CI = `np.percentile(.., [2.5, 97.5])`.
- R9 BH family = S1, S2, S3-C&S, S3-dribble, S4, q = 0.05, on the R4 p-values.
- R10 The two figures are descriptive/diagnostic only.

## Sample chain
| Step | n | C&S | dribble-created | other |
|---|---|---|---|---|
| 1 build_jumper_dataset | 691 | 372 | 316 | 3 |
| 2 family in {C&S, dribble-created} | 688 | 372 | 316 | 0 |
| 3 d_rel and d_m05 non-null | 687 | 372 | 315 | 0 |
| 4 merge one-to-one on shotId=id; outcome, distance, three non-null | 687 | 372 | 315 | 0 |

The merge lost no rows. All 10 games present (56 to 79 shots each). Made 238 of 687 (0.3464); C&S 128 of 372
(0.3441), dribble-created 110 of 315 (0.3492). `shotQuality` non-null on all 687. R05: mean 2.3254 ft, SD 2.1611 ft,
corr(R05, d_rel) = 0.136, corr(R05, d_m05) = 0.666.

## Primary
Logit made ~ BASE + R05_z. Newton-Raphson: 5 iterations, converged, max |score| 1.4e-14. 2,000 draws, 0 failed.

| | beta | OR per SD (2.16 ft) | 95% CI (OR) | bootstrap SE (log-odds) | MDE | p |
|---|---|---|---|---|---|---|
| R05_z | +0.0076 | 1.0077 | [0.7816, 1.2696] | 0.1200 | 2.8 x SE = 0.3359, OR in [0.7147, 1.3992] | 0.977 |

**Not detected.** The CI excludes ORs below 0.78 and above 1.27 per SD of recovery. The point estimate is essentially
null; the orchestrator's prior (0.85 to 1.0) sits inside the CI.

## Secondaries (BH q = 0.05 across five tests)
| Test | Estimate | 95% CI | p | BH-adjusted | Rejected |
|---|---|---|---|---|---|
| S1 held-out log loss, (BASE+R05) minus BASE | +0.002139 | [+0.000984, +0.003419] | 0.0005 | 0.0013 | yes (worsening) |
| S2 shotQuality points per SD | +2.3378 | [+1.8042, +2.7313] | 0.0005 | 0.0013 | yes |
| S3 C&S OR per SD (n=372) | 0.9418 | [0.7151, 1.1937] | 0.611 | 0.7637 | no |
| S3 dribble OR per SD (n=315) | 1.1626 | [0.8089, 1.8162] | 0.436 | 0.7267 | no |
| S4 detected-only OR per SD (648 of 687 shots) | 1.0041 | [0.8105, 1.2360] | 0.992 | 0.9920 | no |

- S1: pooled LOGO log loss: naive 0.64731, BASE 0.65209, BASE+R05 0.65423. Adding R05 did not improve held-out
  prediction; it was slightly worse (worse in all 10 games). BASE itself is also worse than the constant rate (+0.004779).
  Under the spec, any "predicts" wording is not allowed.
- S2: R05 is associated with +2.34 vendor shotQuality points per SD (CI [1.80, 2.73]), though the primary shows no such
  association with makes.
- S4: same sign and detection status as the primary (not detected); 39 shots dropped for detection flags.

## Reading
Per the spec's "Not detected" row: recovery has no detectable association with makes beyond release distance in 10
games; ORs outside [0.78, 1.27] per SD are excluded, and the design could only detect effects beyond about
[0.71, 1.40]. S1 not detected as an improvement: recovery does not improve held-out prediction. Per the spec's
"S2 detected but primary not" row: the vendor's shot-quality model reflects recovery, but makes do not show it at this
sample size. S4 agrees with the primary, so the null is not alignment-dependent. The family split (S3) shows no
detectable effect in either family; the dribble-created CI is wide.

## Caveats
- About 690 shots and 10 game clusters; game-clustered percentile bootstrap CIs with 10 clusters may be too narrow.
- Association, not prediction and not causal. R05 is onset distance at fixed release distance (R05 = d_m05 - d_rel with
  d_rel in BASE); corr(R05, d_rel) = 0.136.
- No shooter-skill control (shooter ICC about 0 makes it unestimable here); defenders may close harder on better shooters.
- `shotQuality` is SkillCorner's model on the same tracking, so S2 partly measures what the vendor model uses.
- Positions are partly extrapolated with error about 1.8 ft (S4 addresses detection only).
- S1 BH rejection is in the worsening direction, which is a small cost of an extra coefficient, not a finding about
  recovery.
