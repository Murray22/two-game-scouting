# RECOVERY_OUTCOME blind verification: my numbers (written before opening the run's outputs)

Spec: `RECOVERY_OUTCOME_SCOPE.md` (0696544). Script: `verify/recovery_outcome_blind.py`; raw stdout: `verify/recovery_outcome_blind_raw.txt`.
Blindness: I did not open the run's script, reports, figures or scratch, `closing_placebo*`, `BRIEFING.md` or `fresh_eyes/`, and ran no `git log/show/diff`.
No run numbers appeared in my context before this file was written. (`git status` showed another agent's modified `verify/closing_placebo_blind*` files, which I did not open.)
Choices R1 to R9 as given. Bootstrap = weighted refit with per-game resample counts (identical to concatenating resampled games).

## Sample chain (per family: catch-and-shoot / dribble-created)
| Step | Total | C&S | Dribble | Made (C&S / dribble) |
|---|---|---|---|---|
| 1 build_jumper_dataset | 691 | 372 | 316 | (3 shots are family "other") |
| 2 family in {C&S, dribble} | 688 | 372 | 316 | |
| 3 d_rel and d_m05 non-null | 687 | 372 | 315 | |
| 4 merge shots, outcome/distance/three non-null | 687 | 372 | 315 | 238 total = 128 / 110 |

shotQuality non-null 687. Games 10, shots per game 56 to 79. S4 sample 648 (C&S 355, dribble 293; made 222). Recomputed nearest-defender distances at release and release-12 equal the dataset's d_rel / d_m05 exactly.

## Primary (logit made ~ BASE + R05_z)
- beta = 0.00762; **OR per SD = 1.0077**; SD of R05 = 2.1611 ft (mean R05 2.325 ft)
- Game-clustered bootstrap 95% CI for OR = **[0.7816, 1.2696]** (beta [-0.2464, 0.2387])
- SE (SD of bootstrap betas, ddof 1) = 0.1200; MDE = 2.8 x SE = 0.3359 -> OR range **[0.7147, 1.3992]**
- p = 0.9770; iterations 5 (converged); bootstrap failed draws 0 of 2,000 (max 6 iterations)
- Not detected (CI includes 1).

## S1 held-out (leave-one-game-out, pooled per-shot log loss, 687 shots)
- Naive (training-fold rate) 0.64731; BASE 0.65209; BASE+R05 0.65423
- Difference (BASE+R05 minus BASE) = +0.00214, bootstrap CI [0.00098, 0.00342], p = 0.0005
- "Detected" by the R6 rule (CI excludes 0) = yes, but the direction is WORSE; "improvement" (CI wholly below 0) = **no**.
- BASE minus naive +0.00478 (CI [-0.0038, 0.0174]); BASE+R05 minus naive +0.00692 (CI [-0.0023, 0.0199]). No fold failed.

## S2 vendor shotQuality (OLS, n = 687)
- Coefficient on R05_z = **2.338 points per SD**, CI [1.804, 2.731], p = 0.0005

## S3 by family
- C&S OR = 0.9418, CI [0.7151, 1.1937], p = 0.6110
- Dribble OR = 1.1626, CI [0.8089, 1.8162], p = 0.4360
- Iterations 5, 0 failed draws

## S4 detected-only (n = 648)
- OR = 1.0041, CI [0.8105, 1.2360], p = 0.9920; SD of R05 in the subset 2.1171 ft; 0 failed draws

## BH, q = 0.05, family of 5
| Test | p | BH-adjusted | Decision |
|---|---|---|---|
| S1 | 0.0005 | 0.0013 | reject (but wrong direction: loss rises) |
| S2 | 0.0005 | 0.0013 | reject |
| S3-dribble | 0.4360 | 0.7267 | no |
| S3-C&S | 0.6110 | 0.7637 | no |
| S4 | 0.9920 | 0.9920 | no |

Primary p (outside the BH family) 0.9770.
Note: the 0.0005 p-values are the 1/2000 floor (no draw on one side). S1's tail is one-sided in practice because the difference is a paired mean of fixed losses, which makes it narrow; it should not be read as detecting improvement.

## Comparison with `reports/recovery_outcome.md` (read after the commit of the section above)

| Quantity | Mine | Theirs | Result |
|---|---|---|---|
| Sample chain 691 / 688 / 687 / 687 | same | 691 / 688 / 687 / 687 | MATCH |
| Per family 372+316(+3 other) / 372+315 | same | same | MATCH |
| Made 238 (C&S 128, dribble 110) | same | same | MATCH |
| SD of R05 (ft) | 2.1611 | 2.1611 | MATCH |
| Primary beta | 0.0076 | +0.0076 | MATCH |
| Primary OR per SD | 1.0077 | 1.0077 | MATCH |
| Primary CI (OR) | [0.7816, 1.2696] | [0.7816, 1.2696] | MATCH |
| SE (log-odds) | 0.1200 | 0.1200 | MATCH |
| MDE OR range | [0.7147, 1.3992] | [0.7147, 1.3992] | MATCH |
| Primary p | 0.9770 | 0.977 | MATCH |
| Iterations / failed draws | 5 / 0 | 5 / 0 | MATCH |
| S1 naive / BASE / BASE+R05 | 0.64731 / 0.65209 / 0.65423 | same | MATCH |
| S1 difference, CI, p | +0.002139 (0.00214), [0.000984, 0.003419], 0.0005 | same | MATCH |
| S1 BASE minus naive | +0.00478 | +0.004779 | MATCH |
| S2 points per SD, CI, p | 2.3378, [1.8042, 2.7313], 0.0005 | same | MATCH |
| S3 C&S OR, CI, p | 0.9418, [0.7151, 1.1937], 0.611 | same | MATCH |
| S3 dribble OR, CI, p | 1.1626, [0.8089, 1.8162], 0.436 | same | MATCH |
| S4 n | 648 | 648 | MATCH |
| S4 OR, CI, p | 1.0041, [0.8105, 1.2360], 0.992 | same | MATCH |
| BH decisions (S1, S2 reject; S3 x2, S4 not) and adjusted p | same, 0.0013 / 0.0013 / 0.7267 / 0.7637 / 0.9920 | same | MATCH |

All 20 comparison rows MATCH, to the 4 decimals reported, including the bootstrap quantities (same seed and same resample construction, so exact agreement is expected rather than evidence of independence of the bootstrap step). Not independently checked: their statements corr(R05, d_rel) = 0.136, corr(R05, d_m05) = 0.666, "worse in all 10 games" (my per-fold table shows full >= base in 8 of 10 folds; folds 114099 and 179612 are equal to 4 decimals, so "worse in all 10" is not supported at 4 decimals, minor wording point), and 39 shots dropped for S4 (I get 687-648 = 39, match).

One interpretive note: the report calls S1 "Rejected: yes (worsening)" and the "Reading" cites "S1 not detected as an improvement"; under R6 S1 is "detected" (CI excludes 0) but not an "improvement", which the report states correctly in substance.

Correction to the comparison note above (found in the skeptic run, which prints unrounded values): BASE+R05 is worse than BASE in all 10 held-out folds (smallest gap +0.00009, game 114099), so the report's "worse in all 10 games" is correct; my "8 of 10" remark was a rounding error of mine.

## Skeptic checks (post hoc)

Not pre-registered; script `verify/recovery_outcome_skeptic.py`, raw `verify/recovery_outcome_skeptic_raw.txt`. Same 2,000 game resamples as above.

| # | Check | Result |
|---|---|---|
| 1 | R04 (0.4 s) in place of R05 | OR/SD 1.0005 (SD 1.80 ft), game CI [0.7844, 1.2469], p 0.974 |
| 1 | R08 (0.8 s), n = 686 (one shot lacks d_m08) | OR/SD 1.0101 (SD 3.53 ft), game CI [0.8084, 1.1854], p 0.951 |
| 2 | Crude, made ~ R05_z only | OR 0.9699, game CI [0.8191, 1.1368], p 0.713; corr(R05, made) = -0.0145 |
| 3 | Shot-level bootstrap, primary OR | CI [0.8015, 1.2415], SE 0.1107, versus game-clustered [0.7816, 1.2696], SE 0.1200; game CI is 1.11 times wider |
| 4 | Per-fold BASE vs naive | BASE beats naive in 5 of 10 folds; pooled BASE 0.65209 vs naive 0.64731 (+0.0048, game CI [-0.0038, +0.0174]) |
| 4 | Vendor shotQuality/100 as a probability, same 687 shots | pooled log loss 0.63862: beats naive by -0.0087 (CI [-0.0179, +0.0015]) and beats BASE by -0.0135 (CI [-0.0236, -0.0037]) |
| 5 | Drop blocked (7 shots, 0 made) and fouled (18, 5 made); n = 662 | OR/SD 1.0007, game CI [0.7912, 1.2495], p 0.976 |
| 5 | Blocked only (680) / fouled only (669) | OR 1.0076 [0.7802, 1.2733] / 1.0009 [0.7940, 1.2437] |

Reading:
- The null does not depend on the lead: R04, R05 and R08 all give an OR near 1.00 with similar CIs (R04 and R05 correlate 0.996, so check 1 for R04 is nearly a restatement; R08 at corr 0.935 adds a little).
- The null does not depend on the BASE adjustment: the crude association is also null (OR 0.97).
- Shot-level resampling gives a narrower CI than game-clustering (11%), so the clustering matters little here; the shooter-level ICC of about 0 is consistent with that. With 10 clusters the game CI may still be a little narrow.
- BASE is a weak model: it does not beat the constant rate (5 of 10 folds; pooled +0.0048 worse). It has five parameters with a 238-make outcome, and the held-out fold sizes are 56 to 79. So the S1 conclusion (adding R05 does not help) is a statement about adding one coefficient to a model that already overfits relative to the base rate; it is not strong evidence that recovery carries no information. The vendor's own shotQuality (which uses information we do not, such as shooter and defender context) beats both, by a clear margin over BASE.
- Excluding blocked and fouled attempts does not change anything (OR 1.0007).
- The pre-registered spec's probe correlation corr(shotQuality, make) 0.386 was computed on all shot types; on these 687 jumpers it is 0.126.
