# CLOSING_PLACEBO blind verification: numbers

Built from CLOSING_PLACEBO_SCOPE.md (commit 5ff8411) and the shared code only (`dataset.py`, `shot_trace.py`), using the
eight resolutions in the verifier brief. Script: `verify/closing_placebo_blind.py`; raw stdout: `closing_placebo_blind_raw.txt`.
Blindness: I did not open `scripts/closing_placebo.py`, `reports/closing_placebo*`, `~/.cache/basketball-closing_placebo/`,
`recovery_outcome*`, `figures/`, `BRIEFING.md`, `fresh_eyes/`, and ran no git log/show/diff. No run numbers appeared in my context.
My own per-shot extraction reproduces `build_jumper_dataset` exactly (shot order, family, `distance_trace`; asserted).
Bootstrap: `default_rng(20261009)`, 2,000 x `rng.integers(0,10,size=10)`, game index = `list_games` order, pooled mean of resampled games' shots.

## Sample chain
| step | all | catch-and-shoot | dribble-created |
|---|---|---|---|
| jump shots | 691 (3 other) | 372 | 316 |
| family kept | 688 | 372 | 316 |
| d non-null at 0,12,38,50 | 684 | 371 | 313 |

## Primaries (D = W(0) - W(38), ft)
| family | n | mean D | SE | MDE | 97.5% CI | 95% CI | LOGO min | LOGO max | verdict |
|---|---|---|---|---|---|---|---|---|---|
| catch-and-shoot | 371 | 4.7951 | 0.1279 | 0.3581 | (4.5440, 5.1120) | (4.5721, 5.0705) | 4.6946 | 4.8569 | DETECTED |
| dribble-created | 313 | 0.1899 | 0.1443 | 0.4039 | (-0.1542, 0.4887) | (-0.0939, 0.4640) | 0.1316 | 0.2977 | NOT DETECTED |

Components: catch-and-shoot mean W(0) 3.5102, W(38) -1.2849; dribble-created mean W(0) 0.9277, W(38) 0.7378.

## Secondaries (BH q = 0.05 over nine tests; ties at p = 0.0005 all fall under the step-up cut)
| test | family | n | estimate | 97.5% CI | p | BH |
|---|---|---|---|---|---|---|
| S1 share(W0>=2) - share(W38>=2) | c&s | 371 | 0.7197 (0.7736 - 0.0539) | (0.6658, 0.7769) | 0.0005 | reject |
| S1 | dribble | 313 | 0.0000 (0.2141 - 0.2141) | (-0.0559, 0.0525) | 0.9820 | no |
| S2 mean W(0) - W(25) | c&s | 371 | 3.4835 | (3.2023, 3.7881) | 0.0005 | reject |
| S2 | dribble | 313 | 0.7799 | (0.5007, 1.0671) | 0.0005 | reject |
| S3 detected-only D | c&s | 331 | 4.8842 | (4.5638, 5.2252) | 0.0005 | reject |
| S3 | dribble | 274 | 0.2209 | (-0.1331, 0.5146) | 0.1290 | no |
| S4 same-defender D | c&s | 370 | 8.4759 | (8.0488, 9.0192) | 0.0005 | reject |
| S4 | dribble | 313 | 1.2279 | (0.5970, 1.8248) | 0.0005 | reject |
| S5 contrast c&s - dribble | - | - | 4.6052 | (4.2526, 4.9260) | 0.0005 | reject |

S3/S4 detection by the 97.5% CI criterion: S3 c&s detected, S3 dribble not; S4 c&s detected, S4 dribble detected.
Note: S4 dribble-created is detected while the primary is not, so by the spec's reading rule the dribble-created result is
"alignment-dependent" (defender switching drives it) and unresolved.

## Comparison with reports/closing_placebo.md (read only after the first commit, 70dfc99)

**Correction to my own first commit.** My S4 rows above (8.4759 / 1.2279) were wrong because of an indexing bug in my
script: I computed W_same(0) as d12 - d50 instead of d38 - d50. I saw the mismatch with the report, checked my formula,
and found the bug; the fix is a one-token index change (`ds_[1]` -> `ds_[2]`) to the spec formula, not a tuning toward
their value. The S4 rows below are the corrected re-run (`closing_placebo_blind_raw.txt` is overwritten with the
corrected run; the earlier output is in git history of commit 70dfc99). Nothing else changed (verified by diff: only
S4, its BH ranks, and the S4 detection line differ).

Corrected S4: c&s n=370 est 4.0511 CI97.5 (3.7856, 4.3599) p 0.0005 reject; dribble n=313 est 0.0637 CI97.5
(-0.3135, 0.4150) p 0.6300 no. Corrected BH ranks: S1c&s 1, S2c 2, S2d 3, S3c 4, S4c 5, S5 6, S3d 7, S4d 8, S1d 9;
reject set is now 6 of 9 (S1c, S2c, S2d, S3c, S4c, S5); S1d, S3d, S4d are not rejected (S4 dribble was wrongly rejected in the first run). The "alignment-dependent" note in my first numbers section no longer applies: S4 dribble is not
detected, agreeing with the primary.

| quantity | yours (blind) | theirs | result |
|---|---|---|---|
| sample chain 691 / 688 / 684; c&s 372/372/371; dribble 316/316/313 | same | same | MATCH |
| C&S n, mean D, SE, MDE | 371, 4.7951, 0.1279, 0.3581 | 371, +4.795, 0.128, 0.358 | MATCH |
| C&S 97.5% / 95% CI | (4.5440, 5.1120) / (4.5721, 5.0705) | [4.544, 5.112] / [4.572, 5.071] | MATCH |
| C&S LOGO min, max; verdict | 4.6946, 4.8569; detected | 4.695, 4.857; detected | MATCH |
| Dribble n, mean D, SE, MDE | 313, 0.1899, 0.1443, 0.4039 | 313, +0.190, 0.144, 0.404 | MATCH |
| Dribble 97.5% / 95% CI | (-0.1542, 0.4887) / (-0.0939, 0.4640) | [-0.154, 0.489] / [-0.094, 0.464] | MATCH |
| Dribble LOGO; verdict | 0.1316, 0.2977; not detected | 0.132, 0.298; not detected | MATCH |
| Components W(0), W(38) c&s; dribble | 3.5102, -1.2849; 0.9277, 0.7378 | 3.51, -1.29; 0.93, 0.74 | MATCH |
| S1 c&s / dribble | n 371 0.7197 (0.6658, 0.7769) p .0005 / 313 0.0000 (-0.0559, 0.0525) p .982 | same | MATCH |
| S2 c&s / dribble | 371 3.4835 (3.2023, 3.7881) / 313 0.7799 (0.5007, 1.0671) | same | MATCH |
| S3 c&s / dribble | 331 4.8842 (4.5638, 5.2252) / 274 0.2209 (-0.1331, 0.5146) p .129 | same | MATCH |
| S4 c&s / dribble (corrected run) | 370 4.0511 (3.7856, 4.3599) / 313 0.0637 (-0.3135, 0.4150) p .630 | 370 4.051 (3.786, 4.360) / 313 0.064 (-0.314, 0.415) p .630 | MATCH after my bug fix (first-commit S4 values MISMATCHED, cause: my index bug) |
| S5 | 4.6052 (4.2526, 4.9260) p .0005 | 4.605 (4.253, 4.926) p .0005 | MATCH (their n "684" is the pooled sample; mine left n blank) |
| BH decisions (nine tests) | reject S1c, S2c, S2d, S3c, S4c, S5; no S1d, S3d, S4d | same | MATCH |

Noise: bootstrap draws are identical in construction, so differences are zero at 4 decimals; tolerance not needed.
Matches: all quantities compared (counts, 2 primaries, components, 9 secondaries, BH). One initial mismatch (S4), cause mine.

## Skeptic checks (post hoc)

Not pre-registered; exploratory. Script `verify/closing_placebo_skeptic.py`, output `closing_placebo_skeptic_raw.txt`.
CIs are game-clustered percentile (same 2,000 draws). Sample for check 1 is the common set non-null at 0,12,13,25,37,38,50
(c&s 370, dribble 313).

1. **Placebo dependence.** Mean W(0)-W(k), 95% CI:
   - c&s: k=13 +1.27 (1.09, 1.41); k=25 +3.50 (3.24, 3.76); k=38 +4.81 (4.58, 5.08). Detected under all three.
   - dribble-created: k=13 +1.17 (0.98, 1.30); k=25 +0.78 (0.54, 1.03); k=38 +0.19 (-0.09, 0.46).
   Placebo window means: dribble W(13) -0.24, W(25) +0.15, W(38) +0.74; c&s W(13) +2.25, W(25) +0.02, W(38) -1.29.
   **Yes, the dribble-created conclusion depends on the placebo.** The pre-registered k=38 window happens to be an
   unusually "closing" window for dribble shots (+0.74 ft, the defender is closing 1.7 ft there, see 3); against the
   two later windows the final window shows a clear excess. The null is real only for the earliest placebo. For
   c&s the k=13 window overlaps the catch/closeout, so its smaller gap is expected.
2. **Dribble subtype** (primary D, 95% CI): dribblePullUp n=273 +0.14 (-0.16, 0.43); stepback n=30 +1.17 (0.50, 1.95);
   shakeAndRaise n=10 -1.48 (-3.10, 1.04); offMove n=0 in the sample. Pull-ups dominate (87%) and sit near the pooled
   value. Stepback is positive (excludes 0 at 97.5% too) but n=30; the 10 shakeAndRaise shots are the only negative
   subtype and far too few to cancel anything. Opposite subtypes do not materially cancel, but the pooled null hides a
   possibly real stepback effect (post hoc, small n, subgroup).
3. **Who moves** (mean ft, positive = closing): c&s final window total +3.51 = defender +3.58 + shooter -0.07;
   placebo -1.29 = defender -0.30 + shooter -0.99. D = defender +3.88 (CI 3.59, 4.18) + shooter +0.92 (0.67, 1.14).
   Dribble final +0.93 = defender +1.75 + shooter -0.82; placebo +0.74 = defender +1.70 + shooter -0.96. D = defender
   +0.04 (-0.34, 0.43) + shooter +0.15 (-0.12, 0.41). The defender moves toward the shooter by about 1.7 ft in
   BOTH dribble windows and the shooter moves away by about 0.8-1.0 ft in both: the dribble result is a constant
   defender-chase against a constant shooter-separation, not a final-window event. For c&s the effect is mostly the
   defender (3.9 of 4.8 ft), with the shooter's stopping adding 0.9. (Nearest defender is per-frame, so identity switches
   are folded into defender motion.)
4. **8-frame windows** (D8 = W8(0) - W8(38)): c&s +3.18 (3.02, 3.37) detected; dribble +0.28 (0.07, 0.47), 97.5%
   (0.04, 0.49), which excludes 0. Shortening the window to 0.32 s flips the dribble verdict from not detected to
   detected (small, 0.28 ft, MDE-scale), so the null is fragile to window width.
5. **Clustering**: c&s game-clustered 95% (4.57, 5.07) SE 0.128 vs shot-level (4.44, 5.12) SE 0.169; dribble
   clustered (-0.09, 0.46) SE 0.144 vs shot-level (-0.10, 0.48) SE 0.148. The game-clustered intervals are not wider
   than the shot-level ones, so the 10-game clustering does not inflate uncertainty here (between-game spread of D is
   small relative to within-game; per-game c&s means 4.4-5.8). The verdicts do not depend on clustering.

Overall skeptic reading: c&s is robust to every variant. Dribble-created "not detected" holds for the pre-registered
primary but is sensitive to the placebo window (k=38) and to window width; the evidence is "no excess over 1.5 s earlier",
not "no closing".
