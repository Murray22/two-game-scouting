# TWO_GAME_RECOVERY blind re-derivation: numbers (written before reading the run's report)

Source: `verify/two_game_recovery_blind.py`, stdout in `verify/two_game_recovery_blind_raw.txt`. Resolutions R1-R11 from the verifier brief.

Season rows: 13 canonical players (T1/T6) or 12 (T2-T5) have several rows after alias mapping; 5 use a "total" row in each file.
Tracked pool (rosters of the 10 games, canonical): 208 players. T6 rule: 205 players with tracked possessions and a picks row, 3 inconsistent (1.5%), so T6 stays in.

## L_T, m_T
| Metric | L_T | m_T |
|---|---|---|
| T1 | 0.413961 | 4.187373 |
| T2 | 0.523188 | 39.149768 |
| T3 | 0.292488 | 33.626408 |
| T4 | 0.387853 | 31.384802 |
| T5 | 0.457645 | 3.644591 |
| T6 | 0.096360 | 7.396062 |

## Sample chain (any tracked trial / no season row / inconsistent / other n<20 / kept)
T1 191/0/1/10/180; T2-T5 138/0/0/26/112 each; T6 205/0/3/4/198. Total kept 826, all six metrics have 20+. 200 players.

## Per-metric MSE (R, L, S); S beats R / L (no ties)
| Metric | R | L | S | S<R | S<L |
|---|---|---|---|---|---|
| T1 | 0.045252 | 0.050483 | 0.023417 | 106 | 117 |
| T2 | 0.120614 | 0.010090 | 0.009839 | 99 | 60 |
| T3 | 0.078624 | 0.008061 | 0.007820 | 88 | 64 |
| T4 | 0.098835 | 0.010082 | 0.009517 | 93 | 56 |
| T5 | 0.075865 | 0.060322 | 0.038430 | 71 | 70 |
| T6 | 0.025984 | 0.012263 | 0.015962 | 90 | 136 |

## Primary
D = -0.006847, bootstrap SE 0.001240, 95% CI [-0.008743, -0.003905], MDE 0.003472.
Sensitivity: D = -0.007920, CI [-0.009708, -0.005215] (pairs T1 182, T2-T5 114, T6 202).
Leave-one-game-out: min -0.007707 (drop 188630), max -0.006120 (drop 178442).

## Team choice
Breogan 1322: 25; Zaragoza 1331: 30; Dreamland 1328: 34. Winner: Dreamland.

## Skeptic checks (post hoc)
1. MSE(S)/min(R,L): T1 51.8%, T2 97.5%, T3 97.0%, T4 94.4%, T5 63.7%, T6 130.2% (S is worse than L on T6).
2. Placebo (shuffle tracked x,n across kept pairs, seed 1): MSE(S_shuf)/MSE(L): T1 1.41, T2 1.03, T3 1.14, T4 1.13, T5 1.53, T6 4.37. D with shuffled S = +0.016 (200 shuffles: +0.0134 to +0.0205). Shuffled S never beats L; the gain is not an artefact of the shrinkage formula alone.
3. D on T1-T5 only: -0.008957, CI [-0.010900, -0.005730]. D on tracked n >= 10 only: -0.001712, CI [-0.003574, +0.000239] (spans 0; T2-T5 have only 19 pairs each).
4. L_T, m_T fitted on all season players: D = -0.006630, CI [-0.008608, -0.003696]; pool choice moves D by 3%.

---

# Comparison with reports/two_game_recovery.md (read after the first commit)

Tolerances: counts exact; L_T, m_T 0.1%; MSE and D 2%; CI bounds 10%.

| Item | Mine | Theirs | Result |
|---|---|---|---|
| Rostered pool | 208 | 208 | MATCH |
| Season rows / canonical (shots, drives, picks) | 326/308, 301/284, 319/301 | same | MATCH |
| Total-row players | 5 each file | 5 each | MATCH |
| Alias-merged sums | 13 multi-row less 5 total = 8 (T1, T6), 12-5 = 7 (drives) | 8 / 7 / 8 | MATCH (derived by subtraction; my script printed multi-row totals) |
| T6 rule | 3 of 205 (1.5%), kept | 3 of 205, kept | MATCH |
| Sample chain, all 6 metrics (4 counts each) | 191/0/1/10/180; 138/0/0/26/112 x4; 205/0/3/4/198 | identical | MATCH (all 6) |
| L_T, m_T (12 values) | see above | 0.4140/4.187, 0.5232/39.150, 0.2925/33.626, 0.3879/31.385, 0.4576/3.645, 0.0964/7.396 | MATCH (all 12, to the printed digits) |
| MSE R, L, S (18 values) | see table | same to 5 decimals | MATCH (all 18) |
| S beats R / L counts | see table | same | MATCH (all 12) |
| Per-metric bootstrap CIs | see raw | same to 5 decimals | MATCH |
| Primary D, SE, CI, MDE | -0.006847, 0.001240, [-0.008743, -0.003905], 0.003472 | identical | MATCH |
| Sensitivity D, CI, pair counts | -0.007920, [-0.009708, -0.005215]; 182/114x4/202 | identical | MATCH |
| LOGO min / max (and all 10 values, pair counts) | -0.007707 / -0.006120 | identical | MATCH |
| Team counts and winner | 25 / 30 / 34, Dreamland | 25 / 30 / 34, Dreamland | MATCH |

Result: every item reproduced; no mismatches. The seeded bootstrap matched to 6 decimals, which also implies the same draw call (`rng.integers(0, P, size=P)` per resample) and the same player ordering (sorted canonical ids).

Their report does not give bootstrap SE for the sensitivity analysis beyond MDE; MDE matches (0.003198).

## Skeptic checks (post hoc; these are my additions, not in their report)

Already listed above in the first section (computed before reading their report). Reading of them:
- The largest single concern is T6: S is worse than L (MSE 0.01596 vs 0.01226, S is 130% of the best naive), yet it stays in the primary under the pre-registered 20% rule. D is more negative without T6 (-0.00896 vs -0.00685), so T6 pulls the headline toward zero and its inclusion is conservative, not flattering.
- T2-T4: S beats L by only 3-6% in MSE (97.5%, 97.0%, 94.4%); the headline D is carried by T1 and T5 (S at 52% and 64% of best naive). Those two metrics have the smallest m_T (4.2, 3.6), i.e. the least between-player-regularised rates.
- Placebo: shuffled tracked counts give S far worse than L in every metric (ratios 1.03 to 4.4), so the real gain depends on the tracked data being about the right player; it is not produced by the shrinkage formula.
- Restricting to tracked n >= 10 shrinks D to -0.0017 with a CI that spans 0, though T2-T5 then have only 19 pairs each; the effect is concentrated in small-n players, which is where shrinkage is expected to help.
- Pool choice (L_T, m_T from all season players) moves D by about 3%: not material.
