# ACTION_QUALITY blind verification: numbers (rebuilt from ACTION_QUALITY_SCOPE.md at db797be)

Script: `verify/action_quality_blind.py`; stdout in `verify/action_quality_blind_raw.txt`. Written before opening any run
file (scripts/action_quality.py, reports/action_quality*, figures/action_quality*, aq_links.py, the run's cache) and
without running git log/show/diff. No run result was in my context. All numbers below are copied from the raw file.

Rebuild notes (my reading of the text, not given in the brief):
- T-1 = the completed same-chance pass into T0's player with smallest |pass.endFrame - T0.startFrame| (<= 5), ties to latest
  pass startFrame, **excluding a pass whose own touchId is T0**. Without that exclusion T-1 exists for 1,244 shots (one
  self-pass quirk, shot-114086-2-64); with it 1,243, which is the number the spec states.
- Label ties among several picks at the same frame: S5 takes the first listed pick's `bhrDefType` (S5 over = 272 matches the spec).
- All 5 sample-chain counts, the group sizes and the 272 `over` count match the spec text; failed draws are listed per model.

## Sample chain
| step | n |
|---|---|
| all shots | 1459 |
| touchId present | 1378 |
| shotQuality, location, complexShotType non-null | 1358 |
| half-court | 1159 |
| not second chance (final) | 1060 |

T0 exists 1378, T-1 exists 1243.

## Groups (final sample)
PNR 370, OBS 86, HAND 50, DRV_KICK 61, DRV_SELF 201, ISO 56, POST 55, NONE 181. ACT 567, NONE 181, OTHER 312.
NONE per game (ascending game id): 10, 29, 15, 14, 18, 15, 24, 13, 16, 27 (range 10 to 29; 10 of 10 games >= 5 and >= 10).
Positivity share 0.7637 (gate >= 0.70: pass). Primary thresholds all met.

## Primary
gamma_ACT = -1.23 points, 95% CI [-4.14, +1.65], SE 1.49, MDE 4.18, p 0.4190, failed draws 0. Not detected.
(gamma_OTHER -6.54 [-9.70, -3.59], p 0.0005.)

## S1 per family (failed 0)
| family | n | est | 95% CI | MDE | raw p | BH p | decision |
|---|---|---|---|---|---|---|---|
| PNR | 370 | -2.07 | [-5.26, +1.06] | 4.53 | 0.2090 | 0.4180 | not rejected |
| OBS | 86 | -0.63 | [-3.84, +3.05] | 4.90 | 0.7550 | 0.8236 | not rejected |
| HAND | 50 | -1.48 | [-4.79, +1.75] | 4.62 | 0.3730 | 0.4973 | not rejected |
| DRV_KICK | 61 | +1.48 | [-1.18, +4.33] | 3.89 | 0.2540 | 0.4354 | not rejected |
| DRV_SELF | 201 | -9.14 | [-12.13, -6.13] | 4.27 | 0.0005 | 0.0060 | REJECT |
| ISO | 56 | -2.71 | [-7.34, +1.17] | 6.01 | 0.1660 | 0.3984 | not rejected |
| POST | 55 | -3.65 | [-8.53, -0.14] | 6.02 | 0.0390 | 0.1560 | not rejected |

## S2 to S6
| test | est | 95% CI | MDE | raw p | BH p | decision | failed draws |
|---|---|---|---|---|---|---|---|
| S2 transition (199 trans shots vs 181 NONE) | +3.01 | [+0.25, +5.70] | 3.92 | 0.0290 | 0.1560 | not rejected | 0 |
| S3 D = gamma(BASE) - gamma(+closestDefDist) | -0.03 | [-0.49, +0.45] | 0.69 | 0.9100 | 0.9100 | not rejected | 0 |
| S4 logistic log-odds ACT (OR 0.887 [0.623, 1.284]) | -0.119 | [-0.474, +0.250] | 0.516 (OR 1.675) | 0.5383 | 0.6459 | not rejected | 1 |
| S5 PNR_over - PNR_other (272 / 98) | -0.98 | [-3.19, +1.31] | 3.20 | 0.3630 | 0.4973 | not rejected | 0 |
| S6 closeout overlay coef | -1.64 | [-3.22, +0.27] | 2.49 | 0.0940 | 0.2820 | not rejected | 0 |

S3 detail: gamma(BASE+closestDefDist) = -1.20 [-4.01, +1.71]; share D/gamma 0.024 (primary not detected, so not reportable).
S4's one failed draw (index 1312) is quasi-separation: IRLS diverges and hits 100 iterations.
S6 realised count: **329** of 1060 shots (spec's p19 figure 332). Literal rule: closeout on T0, same chance, 0 < release - closeout startFrame <= 200.
S6 gamma_ACT with overlay -1.20 [-4.08, +1.63].

## Robustness (gamma_ACT)
| run | sample | est | 95% CI | MDE | failed |
|---|---|---|---|---|---|
| R1 location only (no shot-type dummies) | 1060 | -2.20 | [-5.39, +0.83] | 4.46 | 0 |
| R2 exactly one family (+NONE) | ACT 293, NONE 181, OTHER 94 | +0.03 | [-2.49, +3.07] | 3.93 | 0 |
| R3 common support (cells CS three, OFFMOVE three, PULLUP three, LAYUP two, RIMOTHER two) | n 754: ACT 433, NONE 151, OTHER 170 | -2.04 | [-5.60, +1.43] | 5.17 | 0 |
| R4 150 frames | ACT 562, NONE 192, OTHER 306 | -1.01 | [-3.58, +1.59] | 3.76 | 0 |
| R4 250 frames | ACT 567, NONE 181, OTHER 312 | -1.23 | [-4.14, +1.65] | 4.18 | 0 |
| R5 hops 0,1,2 (drive on T-2 = DRV_KICK) | ACT 643, NONE 102, OTHER 315 | -0.56 | [-3.59, +2.07] | 3.96 | 0 |

R3 cells are collapsed shot type x two/three (every one of the five is all-three or all-two). R2 keeps OTHER shots that have exactly one family (94) and the OTHER dummy.
R4 at 250 frames reproduces the 200-frame labels exactly in this sample (1 shot of 1,459 changes label overall, outside the final sample).
R5: NONE falls 181 -> 102 (T-2 labels 79 shots).


---
# Comparison with reports/action_quality.md (read after the first commit)

Tolerances: counts exact; point estimates within 0.05; CI bounds within 0.10. "Theirs" is the report's rounding.

| quantity | mine | theirs | result | note |
|---|---|---|---|---|
| sample chain 1459/1378/1358/1159/1060 | same | same | MATCH | |
| groups ACT 567 (PNR 370, OBS 86, DRV_KICK 61, HAND 50), NONE 181, OTHER 312 (201/56/55) | same | same | MATCH | |
| NONE per game | 10 to 29, 10 of 10 >= 5 | 10 to 29 | MATCH | |
| positivity share | 0.7637 | 0.764 | MATCH | |
| primary gamma_ACT | -1.23 | -1.24 | MATCH | unrounded mine -1.2346; 0.005 to 0.01 gap, cause not identified (it is not the T-1 self-pass rule: reversing it changes nothing) |
| primary CI / SE / MDE / p / failed | [-4.14, +1.65] / 1.49 / 4.18 / 0.419 / 0 | same | MATCH | |
| S1 PNR | -2.07 [-5.26, +1.06] MDE 4.53 | -2.07 [-5.27, +1.06] | MATCH | 0.01 CI rounding |
| S1 OBS | -0.63 [-3.84, +3.05] | same | MATCH | |
| S1 HAND | -1.48 [-4.79, +1.75] | same | MATCH | |
| S1 DRV_KICK | +1.48 [-1.18, +4.33] | same | MATCH | |
| S1 DRV_SELF | -9.14 [-12.13, -6.13], BH 0.0060 reject | same | MATCH | |
| S1 ISO | -2.71 [-7.34, +1.17] | same | MATCH | |
| S1 POST | -3.65 [-8.53, -0.14], BH 0.156 | same | MATCH | |
| S1 p and BH p for all 7 | as in table above | same | MATCH | |
| S2 | +3.01 [+0.25, +5.70] MDE 3.92 p 0.029 BH 0.156 | same | MATCH | |
| S3 D | -0.03 [-0.49, +0.45] MDE 0.69 p 0.910 | same | MATCH | |
| S3 gamma with closestDefDist | -1.20 | -1.21 | MATCH | rounding-level (unrounded -1.2049) |
| S4 | log-odds -0.119, OR 0.887 [0.623, 1.284], p 0.538, BH 0.646, 1 failed draw | same | MATCH | their MDE stated as "OR outside [0.60, 1.68]"; mine OR 1.675 (= exp(2.8 SE)) |
| S5 | -0.98 [-3.19, +1.31] MDE 3.20 p 0.363 BH 0.497 | -0.99 [-3.19, +1.32] | MATCH | rounding-level |
| S6 count | 329 | 329 | MATCH | spec's 332 is the p19 count without the 200-frame cap |
| S6 coef | -1.64 [-3.22, +0.27] MDE 2.49 p 0.094 BH 0.282 | same | MATCH | |
| R1 | -2.20 [-5.39, +0.83] MDE 4.46 | same | MATCH | |
| R2 | ACT 293, NONE 181; +0.03 [-2.49, +3.07] MDE 3.93 | same | MATCH | |
| R3 | n 754 (433/151); -2.04 [-5.60, +1.43] MDE 5.17 | same | MATCH | |
| R4 150 | ACT 562, NONE 192; -1.01 [-3.58, +1.59] | same | MATCH | |
| R4 250 | identical to 200-frame sample; -1.23 [-4.14, +1.65] | -1.24 [-4.14, +1.65] | MATCH | same rounding gap as the primary |
| R5 | ACT 643, NONE 102; -0.56 [-3.59, +2.07] MDE 3.96 | same | MATCH | |
| BH decisions (12 tests) | only S1 DRV_SELF rejected | same | MATCH | |

Result: every compared quantity is within tolerance (counts exact; largest point difference 0.01; largest CI-bound difference 0.01).
No MISMATCH. One cosmetic gap in the report: its Reading section says "every family CI includes 0 except DRV_SELF and POST", which matches
my S1 table (POST upper bound -0.14).


---
# POST HOC skeptic checks (run after commits a36a0f2 and 9ee59a5; none were pre-registered)

Script `verify/action_quality_blind_skeptic.py`, stdout `verify/action_quality_blind_skeptic_raw.txt`. Same 2,000 game draws unless stated.
All are exploratory; none enter the BH family.

**1. DRV_SELF (S1 family model, coefficient vs NONE).**
| variant | est | 95% CI | MDE |
|---|---|---|---|
| S1 as run | -9.14 | [-12.13, -6.13] | 4.27 |
| + closestDefDist | -8.83 | [-11.53, -6.02] | 3.95 |
| layup-only (n 317: DRV_SELF 107, NONE 42, PNR 102 ...) | -16.51 | [-22.42, -9.15] | 9.62 |
| two-pointers only (n 632: DRV_SELF 200, NONE 76) | -11.56 | [-16.68, -5.85] | 7.87 |
Layup-only with all seven family dummies gives -16.66 [-22.52, -9.44] but 78 of 2,000 draws (3.9%) fail (an empty family), so the table uses
DRV_SELF plus one dummy for every other labelled shot (0 failed). Leave-one-game-out range of the S1 coefficient: -10.30 to -8.03 (every game dropped
keeps it below -8). Within layups and within two-pointers the gap is larger, not smaller, so shot type does not explain it. Context: unadjusted means
DRV_SELF 38.5 vs NONE 43.3 (the adjusted gap is larger than the raw one because DRV_SELF is mostly layups, pull-ups and floaters, 1 of 201 is a three,
while 70 of 181 NONE shots are catch-and-shoot threes; NONE layups are probably unusually good ones).

**2. Makes.** Logistic made ~ BASE + 7 family dummies: DRV_SELF log-odds -0.502 [-1.179, +0.061], **OR 0.605 [0.307, 1.063]**, p 0.085, 1 failed draw.
MDE 0.881 log-odds = OR 2.41 (or 0.41). Not detected; the interval is far too wide to say the gap does or does not show in makes. Raw make rates DRV_SELF
0.368, NONE 0.431.

**3. NONE composition.** Spec says 74 NONE shots in the full 1,459 start from a live-ball turnover; the chance `startType == 'TO'` count is 74 (match).
In the final sample only 5 of 181 NONE shots are TO-start (they are high quality: unadjusted mean 54.4 vs 43.0 for other NONE shots). Dropping them:
gamma_ACT = -0.93 [-3.92, +1.96] (from -1.23 [-4.14, +1.65]): moves +0.30, well inside the CI. TO-start NONE is not driving the null.

**4. Shot-level bootstrap (not clustered).** Primary: -1.23 [-3.52, +0.95], SE 1.16 (game-clustered SE 1.49, CI width ratio 0.77): the clustered interval is
wider, as the spec worried it might not be. DRV_SELF: -9.14 [-12.59, -5.35], SE 1.86 (clustered SE 1.52, width ratio 1.21): the shot-level interval is
wider here, because ten game resamples hold the share of DRV_SELF nearly fixed. Neither changes a decision.

**5. Leave-one-game-out gamma_ACT.** Range -2.12 (drop 191313) to -0.19 (drop 184439); every value is negative and small. Dropping one game moves the
estimate by at most 0.9 points.
