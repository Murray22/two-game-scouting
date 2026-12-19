# CLAIMS: source of every number in the combined README.md

This file moves to `docs/CLAIMS.md` when the README is promoted to the repo root; the README links it there. Until then the link does not resolve.

Paths are relative to the repo root. The README's image path (`figures/fig_combined_closing.png`) and links are written as they resolve from the repo root, where the README moves after the author reads it; from `candidates/combined/` they do not resolve.

Sources:
- **CP scope** = `CLOSING_PLACEBO_SCOPE.md`, "Result (verified)" lines 96-129. **CP report** = `reports/closing_placebo.md`. **CP out** = `reports/closing_placebo_output.txt`. **CP verify** = `verify/closing_placebo_blind_numbers.md`; **CP skeptic** = `verify/closing_placebo_skeptic_raw.txt`.
- **RO scope** = `RECOVERY_OUTCOME_SCOPE.md`, "Result (verified)" lines 106-130. **RO report** = `reports/recovery_outcome.md`. **RO out** = `reports/recovery_outcome_output.txt`. **RO verify** = `verify/recovery_outcome_blind_numbers.md`; **RO skeptic** = `verify/recovery_outcome_skeptic_raw.txt`.
- **AQ scope** = `ACTION_QUALITY_SCOPE.md` lines 187-215; **AQ report** = `reports/action_quality.md`; **AQ out** = `reports/action_quality_output.txt`; **AQ verify** = `verify/action_quality_blind_numbers.md`. Line numbers for AQ rows are carried from `candidates/action_quality/CLAIMS.md`, which cites them.
- **Check** = `verify/combined_readme_claims_check.md` (blind claims check of this README, commits d404daf, 339fe9b); **Clone** = `verify/combined_clean_clone.md` (clean-clone run, 02e7b83); **Release probe** = `verify/combined_readme_probe_release_time_raw.txt`.
- **Fig out** = `reports/fig_combined_output.txt` (written by `scripts/fig_combined.py`, which asserts the window changes equal the verified CP values).

Status key:
- **verified**: reproduced by the blind rebuild and listed as MATCH in the verify file's comparison table.
- **post hoc**: from a blind verifier's skeptic checks. Not pre-registered.
- **descriptive**: a count, definition or spec statement; no test attached.
- **record**: a statement about how the work was done, taken from the spec or the verify files.

Rounding: README digits are the source's digits, except the window changes quoted to one decimal (3.5, 1.3), which round the unrounded values in Fig out. No number in the README was computed for this file. The CP report rounds the earlier-window change to -1.29 from a 3-decimal -1.285 (unrounded -1.2849), so a 2-decimal reading of the unrounded value would be -1.28; the README uses one decimal (1.3) to avoid the clash.

## Measurement and sample

| README claim | Value as written | Source | Status |
|---|---|---|---|
| Games, rate | 10 games, 25 Hz | CP scope data line 22 (CP out 1) | descriptive |
| Data set | SkillCorner's Liga ACB 2025-26 open data | `fresh_eyes/rules/analytics_cup_2_0_official_page.txt` line 114 ("Liga Endesa ACB dataset 2025/2026"); AQ report data line | descriptive |
| Jump shots | 691; 372 catch-and-shoot, 316 dribble-created, 3 others | CP out 3; RO out 6; CP verify 13 | verified |
| Dribble-created types | pull-up, stepback, shake-and-raise, off-move | `src/basketball_shot_trace/dataset.py` `FAMILY_DRIBBLE_TYPES` | descriptive |
| d definition | nearest player on the defending team, chosen per frame, extrapolated positions included | CP scope 26-28; `src/basketball_shot_trace/shot_trace.py` 27-33, 136-140; Check row 14 (`defPlayerIds` = all defensive-team players on court during the chance) | descriptive |
| R definition; 12 frames = 0.5 s | R = d at 12 frames before release minus d at release | RO scope "Shared definitions" (R05 = d_m05 - d_rel); CP scope "Measures" | descriptive (spec definitions) |
| Final and earlier windows | 12 frames (0.48 s); earlier window ends 1.52 s before release | CP scope "Measures" lines 37-41 | descriptive (spec definitions) |
| D definition | final-window closing minus earlier-window closing | CP scope line 41 | descriptive |
| Closing samples | 371 catch-and-shoot, 313 dribble-created | CP out 3; CP report 31 | verified (CP verify 58) |
| Makes sample | 238 of 687 shots | RO out 12; RO report 33 | verified (RO verify 58-60) |
| Action sample | 1,060 shots | AQ scope 198; AQ out 5-9 | verified (AQ verify 14-21) |

## Catch-and-shoot (Figure 1, text, Table 1 row 1)

| README claim | Value as written | Source | Status |
|---|---|---|---|
| Summary and section: D | +4.80 ft, 97.5% CI 4.54 to 5.11, detected | CP scope 106; CP report 38; CP out 16 | verified (CP verify 60) |
| MDE | 0.36 | CP out 16 (0.3581); CP report 38 | verified (CP verify 60) |
| Leave-one-game-out | 4.69 to 4.86 | CP out 16 (4.6946 to 4.8569); CP report 38 | verified (CP verify 61) |
| Final-window closing | 3.5 ft | CP out 9 (3.510); Fig out 2 (3.5102) | verified (CP verify 65) |
| Earlier-window change | open 1.3 ft | CP out 9 (-1.285); Fig out 2 (-1.2849) | verified (CP verify 65); see rounding note |
| Share closing 2 ft or more | 77% final, 5% earlier | CP out 10 (0.774, 0.054); CP report 41 | verified (CP verify 66, S1) |
| Detected-only shots | +4.88 | CP out 24 (S3, n=331); CP report 51 | verified (CP verify 68) |
| Nearer window | +3.48 | CP out 22 (S2); CP report 49 | verified (CP verify 67) |
| Summary "mostly by moving"; defender movement | 3.9 of 4.8 ft; rest from shooter stopping | CP skeptic 33-35 (defender +3.875, shooter +0.920); CP verify 95-102 | post hoc |
| Seen before pre-registration | pattern seen in a probe | CP scope lines 13-18 ("Disclosure"); CP report 3-6 | record |
| Earlier window lies wholly before the touch | 98.4% of catch-and-shoot shots (366 of 372; one has no `releaseTime`): `releaseTime` under 1.52 s, so the whole earlier window (2.00 to 1.52 s before release) precedes the touch. "Catch" is the start of the touch | Release probe (line 2); Check row 29 and notes; CP scope "Reading for each outcome" says "usually precedes" | post hoc |
| Mean curves in Figure 1 | per-family mean distance, windows shaded, window labels +3.5, -1.3, +0.9, +0.7 | Fig out 2-6; CP out 9, 12 | verified (assert in `scripts/fig_combined.py`; CP verify 65) |
| Figure n | 371 and 313 | Fig out 2, 4 | verified |

## Dribble-created

| README claim | Value as written | Source | Status |
|---|---|---|---|
| Pre-registered D | +0.19 ft, 97.5% CI -0.15 to 0.49, MDE 0.40, not detected | CP scope 109-110; CP report 39; CP out 17 | verified (CP verify 62-64) |
| Nearer window (pre-registered secondary S2, window ending 1.0 s before release) | +0.78 (0.50 to 1.07) | CP scope 112; CP report 50; CP out 23 (97.5% CI) | verified (CP verify 67); a secondary, BH-rejected |
| 8-frame window | +0.28 | CP scope 116; CP skeptic 46 (95% CI 0.07 to 0.47) | post hoc |
| Final-window R | 0.93 ft | CP out 12 (0.928); CP report 42 | verified (CP verify 65) |
| Defender closing in both windows, shooter moving away | about 1.7 ft in both windows | CP skeptic 37-38 (+1.745, +1.701); CP scope 118 | post hoc |
| "Any late closing is about 1 ft or less (post hoc)" | restates | CP scope 124-128 ("Reading for the paper") | post hoc reading |
| "Unresolved (window-dependent)": primary not detected, pre-registered S2 and post hoc checks detect a small excess | window-dependent | CP scope 124-128; CP skeptic 1-17 | post hoc reading (spec flaw note, CP scope 91-94) |

## Shot quality (Table 1 rows 3 to 6)

| README claim | Value as written | Source | Status |
|---|---|---|---|
| Odds ratio per SD of R | 1.008, 95% CI 0.782 to 1.270, not detected | RO scope 114-115; RO report 42; RO out 30 | verified (RO verify 63-64) |
| MDE odds range | 0.715 to 1.399 | RO out 31; RO report 42 | verified (RO verify 66) |
| SD of R | 2.16 ft | RO out 15, 32 (2.1611) | verified (RO verify 61) |
| Covariates | release distance, shot distance and its square, three, family | RO scope "Measures" lines 42-49 | descriptive (spec definition) |
| "Changes of about 20% per SD cannot be ruled out" | reading of CI 0.78 to 1.27 | RO scope 129-130 | verified (reading) |
| Tracked-frames-only | 1.004 | RO out 65 (S4, n=648); RO report 54 | verified (RO verify 76) |
| Same at 0.4 s and 0.8 s leads | R04 1.0005, R08 1.0101 | RO skeptic 7-8; RO verify 91-92 | post hoc |
| Without blocked or fouled shots | 1.0007 | RO skeptic 42; RO verify 97 | post hoc |
| Held-out log loss, constant / base / base + R | 0.6473 / 0.6521 / 0.6542 | RO out 37; RO report 56 | verified (RO verify 69) |
| Worse in 10 of 10 games | R added to base worsens held-out loss in every game | RO out 40 (all ten differences positive); RO skeptic 34 | verified (RO verify 83) |
| `shotQuality` slope | +2.34 points per SD, 95% CI 1.80 to 2.73, detected | RO scope 117-118; RO out 51; RO report 51 | verified (RO verify 72) |
| `shotQuality`/100 log loss | 0.6386; gain over constant -0.0087 (-0.0179 to +0.0015) | RO skeptic 33, 35; RO verify 96 | post hoc |
| `shotQuality` scores slightly better than the constant rate on held-out games, within noise; may have been fit on these shots | the claim "best held-out make predictor" was removed (Check #54, overstated). Beats base by -0.0135 (CI -0.0236 to -0.0037) but the constant rate by -0.0087 with CI spanning 0; the vendor score is not a held-out comparator | RO skeptic 33-36; `fresh_eyes/review.md` 313-314 | post hoc |
| `shotQuality` is the vendor's model on the same tracking | caveat | RO scope S2 caveat; RO report 76 | record |

## Also tested (action quality)

| README claim | Value as written | Source | Status |
|---|---|---|---|
| Marked actions vs no action | -1.24 points, 95% CI -4.14 to +1.65, MDE 4.18, not detected | AQ scope 200; AQ report 46-49; AQ out 55 | verified for the CI, MDE and decision. The point estimate differs by 0.01: the run prints -1.24 (3-decimal printout -1.235), the blind rebuild -1.23 (-1.2346); cause not identified (AQ scope 190-192; Check row 59) |
| Own drive, reference group | "than those no-action shots, a mixed group": no marked action, 181 shots, 70 of them catch-and-shoot threes | AQ scope 214; AQ verify 131-132; Check row 60 | descriptive (the count is in the skeptic section, not the blind comparison) |
| Own drive | -9.14 (-12.13 to -6.13), survives multiple-testing correction | AQ scope 201; AQ report 58; AQ out 65, 114 | verified (AQ verify 41, 91, 108) |
| Own drive, makes | odds ratio 0.61 (0.31 to 1.06) | AQ scope 206; AQ verify 134 | post hoc |
| Label list in the sentence | pick-and-roll, screen, handoff, drive-and-kick | AQ scope 198-199 | descriptive |

## Process statements

| README claim | Source | Status |
|---|---|---|
| Each test has a spec frozen before its code | the three scope docs' headers (CP and RO lines 3-5, AQ lines 3-5) | record |
| Blind re-derivations shared the bootstrap seed, so they check the code, not the sampling | RO scope 108-110, AQ scope 190-193, CP verify 8 and 73 | record |
| Figure script refuses to draw if numbers drift | `scripts/fig_combined.py` `assert_matches_verified`; `tests/test_fig_combined.py` | record |
| Limits: positions partly extrapolated, mean error 1.5 to 1.9 ft overall, 4.4 to 5.1 ft on extrapolated positions | `fresh_eyes/review.md` 114-115 (mean `predError` 1.52 to 1.86 ft per game; extrapolated 4.4 to 5.1 ft); CP scope 79; Check row 64 | descriptive |
| Limits: ten games; ten clusters may make intervals too narrow | CP scope 77 and RO scope 92 (Known threats); RO report 72 | descriptive |
| Limits: results are means, not per-shot readings | per-shot R lies inside position error for most dribble-created shots (`fresh_eyes/comparison.md` row 3, probe p14, not blind-verified) | descriptive |
| Limits: no shooter-skill control | RO scope 94; RO report 75 | descriptive |
| Limits: nearest defender chosen per frame and can change | CP scope 78; `shot_trace.py` 136-140 | descriptive |
| Limits: associations, not causes | RO scope 60; RO report 73 | record |
| Limits and text: the makes bound is wide ("so the bound is wide") | CI 0.782 to 1.270, MDE 0.715 to 1.399; RO scope 129-130 | verified (reading) |
| Run it: build time "about 8 to 10 min" | clean clone 487 s (Clone line 12); in place on the author's machine 10 min 8 s (`time` of `scripts/build.py`, not a committed output) | record |
| Run it: "tested on Python 3.12 and 3.14" | Clone lines 5, 9, 22-24 (3.14.4 full run; 3.12.13 `pytest` 22 passed). 3.10 and 3.11 are untested; `pyproject.toml` still says `>=3.10`, and all `.py` files parse under the 3.10 grammar | record |

## Dropped from the old draft (root README as of this commit)

These numbers appeared in the old README without a committed script, or against a flaw `fresh_eyes/comparison.md` found, and are not in the new README:

- "onset distance explains about two thirds of release-frame contest" and r 0.83 (a property of the chosen lead; comparison row 1).
- Figure 1 caption values 13.1 ft and 3.6 ft, and the 4.0 ft at release (comparison row 7; the trace gives 11.24 and 4.45). The old Figure 1 is not used.
- "18 of 30 sampled jumpers within 0.1 s of ball-height onset", "earlier in 7, later in 4", the 30-shot raw-tracking check, and the 0.96 ball-height rank agreement (no script).
- "r 0.91; median absolute difference 0.0 ft" against `closestDefDist` (not a validation; comparison row 5).
- "323 of 691" closeouts rows, "250 of 326 (77%)", "Spearman 0.69" (no script).
- "0.905" onset correlation (not reproducible; comparison row 12).
- The pressure-trajectory categories (291 of 690, 42.2%, 29.9%, 21.2%, 6.8%, 219 of 372, 168 of 316) and the "two times in three" share: reproducible, but they use the provider's contest label and do not serve this story.
- The old Figure 2 and the old results table (`docs/results_table.md`, still produced by `scripts/build.py`); the medians 9.8 to 5.7 and 5.1 to 4.1 ft.
- The "season-scale sample" future-work paragraph (the provided data cannot run it) and "point it at a different competition's export" (untested).
- Same-defender closing (S4, +4.05 ft): not blind-verified, omitted.
- Stepback signal (n=30), post hoc and too small to report.
- "Contest is usually read at release" (unsourced claim about common practice, Check row 1) and "the best held-out make predictor here" (overstated, Check row 54).
