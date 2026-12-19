# RECOVERY_OUTCOME: does late defender recovery change whether a jump shot goes in, beyond release distance?

Pre-registered 2026-10-09 by the orchestrator, before any code for this test exists. The spec below is frozen. Results
are appended later as a dated "Result" section; a flaw found after the run goes in a "Spec flaw" note before any
alternative is computed, and any alternative is labelled post hoc.

## Why
The competition's suggested basketball theme is Shot Quality. The draft measures how much contest arrives in the final
0.5 s before release but makes no outcome claim and never uses make/miss or the vendor `shotQuality`. The fresh-eyes
comparison ranked "tie it to shot quality" as the change with the largest expected gain. This test asks whether recovery
(distance lost by the defender in the final 0.5 s) is associated with makes after holding release distance, shot
distance, three-point status and shot family fixed. A bound is an acceptable result.

## Disclosure of what has already been seen
- No one has looked at make/miss or `shotQuality` against recovery. Probe p14 and the draft are descriptive geometry
  only.
- Seen from probes: shot-level make rate overall 606 of 1,459; `shotQuality` mean 51.9 on makes vs 37.0 on misses,
  corr(shotQuality, make) 0.386; shooter ICC of make/miss about 0; `assisted` is made 320 of 320 and
  `contestLevel == 'blocked'` 0 of 51 made (result-defined, never used as predictors here).
- The orchestrator's PRIOR (a guess): OR per SD of recovery between 0.85 and 1.0 (more late closing, slightly fewer
  makes), probably not detectable at about 690 shots.

## Data
`data/raw/source/data/matches/*/*_dynamic_events.json` (the `shots` table), `data/raw/source/data/matches.json`,
`data/raw/tracking/*_tracking_data.jsonl.gz` (10 ACB games). No other data.

## Shared definitions (reuse, do not re-implement)
- `src/basketball_shot_trace/dataset.py`: `build_jumper_dataset`, `event_bundle`, `list_games`, `frames_for_game`.
- `src/basketball_shot_trace/shot_trace.py`: `build_trace`, `player_positions`.
- `d_rel` (nearest-defender distance at release) and `d_m05` (at 12 frames before release) as produced by
  `build_jumper_dataset`; `R05 = d_m05 - d_rel`.

## Sample
1. `build_jumper_dataset` (expected 691).
2. Keep `family` in {catch-and-shoot, dribble-created}.
3. Keep rows with `d_rel` and `d_m05` non-null.
4. Merge one-to-one on `shotId` = shots-table `id` with the shots-table columns `outcome`, `distance`, `three`,
   `shotQuality`, `gameId`. Keep rows with `outcome`, `distance` and `three` non-null.
Report counts at each step, per family. Blocked and fouled shots stay in (they are real attempts); nothing is dropped
for being result-defined because no result-defined column is used as a predictor.

## Measures
- Outcome: made = `outcome` is true.
- Exposure: `R05_z` = R05 standardised to mean 0, SD 1 over the analysis sample.
- Baseline covariates (BASE): `d_rel` (ft), `distance` (ft), `distance` squared, `three` (0/1), catch-and-shoot
  indicator (1 = catch-and-shoot, 0 = dribble-created). Numeric covariates standardised over the analysis sample.
- Model fit: unpenalised logistic regression by Newton-Raphson (IRLS) in numpy, start at zeros, stop when the max
  absolute coefficient change < 1e-10 or after 100 iterations (report iterations and whether it converged).

## Primary estimand and inference
- Model: logit P(made) = BASE + beta * R05_z, fit on the full analysis sample.
- Estimand: OR per SD of recovery = exp(beta).
- Inference: game-clustered percentile bootstrap: resample the 10 games with replacement, 2,000 draws,
  `numpy.random.default_rng(20261009)`, refit (standardisation constants held at the full-sample values), percentile 95%
  CI on beta, reported as OR. A draw whose fit does not converge is counted and reported; it is kept unless more than 1%
  of draws fail, in which case STOP and report. SE = SD of the bootstrap betas. MDE = 2.8 x SE on the log-odds scale,
  reported as exp(+-MDE).
- **Detected:** the 95% CI for the OR excludes 1. Otherwise **not detected**, with the MDE. Only CI bounds exclude
  effects; the MDE bounds detectability.
- This is an association estimate, not a prediction. Do not describe it as predictive.

## Secondaries (reported, not gating; Benjamini-Hochberg at q = 0.05 across S1 to S4)
p-values: two-sided bootstrap p from the same game resamples (2 x the smaller tail share on either side of 0, floored at
1/2000).
- S1 Held-out prediction: leave-one-game-out (10 folds) predictions from BASE and from BASE + R05_z (standardisation
  constants from the training fold). Estimand: mean per-shot log loss (BASE + R05) minus mean per-shot log loss (BASE);
  game-paired bootstrap (resample games, recompute the pooled mean difference from the fixed held-out per-shot losses),
  same seed. Also report the constant-rate naive baseline (training-fold make rate) log loss.
- S2 Vendor shot quality: OLS of `shotQuality` (0 to 100) on BASE + R05_z, rows with non-null `shotQuality`;
  coefficient on R05_z (shotQuality points per SD). Caveat: `shotQuality` is SkillCorner's model on the same tracking, so
  this partly measures what the vendor model uses, not basketball.
- S3 By family: logit P(made) = BASE + beta_C * R05_z * C&S + beta_D * R05_z * dribble; report both ORs (two tests).
- S4 Detected-only: the primary model on shots where shooter and nearest defender (nearest among the chance's
  `defPlayerIds` at that frame) both have `isDetected` == 1 at release - 12 and at release.
S3 contributes two tests; the BH family has five tests.

## Reading for each outcome
- Detected, OR < 1: shots where the defender recovered more late are made less often after holding release distance
  fixed; the release-only contest reading misses part of the defence's effect. Paper: state the OR with CI.
- Detected, OR > 1: more late recovery goes with more makes; likely a selection effect (shooters release against
  late-arriving, off-balance closeouts). Report it with that caveat, not as causal.
- Not detected: "recovery has no detectable association with makes beyond release distance in 10 games; effects outside
  [CI] are excluded." This is a valid result and goes in the paper as a bound.
- S1: any "predicts" wording in the paper requires S1 detected (improvement). If S1 is not detected, the paper says
  recovery does not improve held-out prediction.
- S2 detected but primary not: the vendor's shot-quality model reflects recovery, but makes do not show it at this
  sample size.
- S4 disagreeing with the primary in sign or detection: alignment-dependent.

## Known threats
- Power: about 690 shots; per-SD OR near 1.2 is near the floor (probe p10 rough guide).
- 10 game clusters: bootstrap CIs may be too narrow.
- Collinearity: R05 = d_m05 - d_rel with d_rel in BASE; beta is the effect of onset distance at fixed release distance.
- Selection: defenders close harder on better shooters; there is no shooter-skill control (shooter ICC about 0 makes one
  unestimable here).
- Extrapolated positions and position error about 1.8 ft (S4).

## Files
- `scripts/recovery_outcome.py` (writes all stdout to `reports/recovery_outcome_output.txt`)
- `reports/recovery_outcome.md` (Resolutions, sample chain, primary with CI and MDE, secondaries with BH, reading,
  caveats)
- Scratch: `~/.cache/basketball-recovery_outcome/`
- Blind verification: `verify/recovery_outcome_blind.py`, `verify/recovery_outcome_blind_raw.txt`,
  `verify/recovery_outcome_blind_numbers.md`

## Result (verified), appended 2026-10-09
- Run: `aa5fbbf` (`scripts/recovery_outcome.py`, `reports/recovery_outcome.md`, `reports/recovery_outcome_output.txt`;
  the run also added two unrequested descriptive figures, `figures/recovery_outcome_*.png`). Blind verification:
  `2fc1de7` (numbers committed before opening the report), `1827d8e` (comparison), `689f64a` (skeptic checks). Match:
  20 of 20 rows, 0 mismatches, to 4 decimals. The seed and resample construction were shared (as specified), so the
  bootstrap agreement confirms the implementation, not an independent sampling of uncertainty.
- Sample chain: 691 jumpers; 688 in the two families; 687 with d_rel and d_m05 (372 catch-and-shoot, 315
  dribble-created); 687 after the merge. Made 238 of 687 (34.6%). SD of R05 2.16 ft.
- **Primary: OR per SD of recovery 1.008, 95% CI [0.782, 1.270], bootstrap SE 0.120 (log-odds), MDE 0.336 = OR outside
  [0.715, 1.399]; p 0.977; converged, 0 of 2,000 draws failed. Not detected.**
- Secondaries (BH, 5 tests): S1 held-out log loss BASE + R05 minus BASE +0.0021 [+0.0010, +0.0034], worse in all 10
  games (rejected in the worsening direction; naive 0.6473, BASE 0.6521, BASE + R05 0.6542); S2 vendor shotQuality +2.34
  points per SD [1.80, 2.73] (rejected); S3 catch-and-shoot OR 0.94 [0.72, 1.19], dribble-created OR 1.16 [0.81, 1.82]
  (neither); S4 detected-only (648 shots) OR 1.004 [0.81, 1.24] (no).
- Skeptic checks (post hoc, blind verifier): R04 OR 1.0005 and R08 OR 1.0101 (null); crude R05-only OR 0.970 [0.819,
  1.137]; shot-level bootstrap CI [0.802, 1.242] (game CI is 10% wider, not narrower); BASE beats the naive rate in only 5
  of 10 held-out games; vendor shotQuality/100 as a probability scores held-out log loss 0.6386, better than naive and
  BASE; dropping blocked and fouled shots (n=662) OR 1.0007.
- Reading for the paper: late defender recovery has no detectable association with makes once release distance is held
  fixed: in 10 games, effects outside OR 0.78 to 1.27 per SD (about 2.2 ft) are excluded, and the null holds at other
  leads, without the baseline, on detected-only frames, and without blocked or fouled shots. Recovery does not improve
  held-out prediction, so no "predicts" wording. The vendor's shotQuality model does rise with recovery (+2.3 points per
  SD) and is the best held-out predictor of makes here, but makes do not show the recovery effect at this sample size.
  Honest caveat: the bound is wide (a 20% change in odds per SD cannot be ruled out), simple location covariates do not
  beat a constant make rate on held-out games, and there is no shooter-skill control.
