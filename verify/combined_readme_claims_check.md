# Combined README: blind claims check

Target: `candidates/combined/README.md` (writer commit shown by `git log --oneline -1` is `aae0122`; no other writer commit message was read).
Sources used, all committed: the "Result (verified)" sections of `CLOSING_PLACEBO_SCOPE.md` (CP), `RECOVERY_OUTCOME_SCOPE.md` (RO) and `ACTION_QUALITY_SCOPE.md` (AQ);
`reports/*_output.txt` and `reports/*.md`; `verify/*_blind_numbers.md`, `verify/*_skeptic_raw.txt`; `fresh_eyes/review.md`; `reports/fig_combined_output.txt`;
the data dictionary under `data/raw/source/docs/`; and one read-only probe I wrote, `verify/combined_readme_probe_release_time.py` (output `verify/combined_readme_probe_release_time_raw.txt`).

## Blindness disclosure
- I did not open, grep or diff `candidates/combined/CLAIMS.md` before committing Part 1.
- Writer material that entered my context: the README itself (the object of the check); `git log --oneline -1` (subject only); the output of `git log --format='%h %ad'` on the scope and script paths (hashes and timestamps, no messages);
  and the **diff** (message suppressed) of commit `0c862ea` for `scripts/action_quality.py` and `fresh_eyes/probes/aq_links.py` (a 14 Oct packaging fix: `ROOT` taken from the file path, hash check adjusted). It contains no numbers.
  I also listed `candidates/` and `ls candidates/combined`, which shows CLAIMS.md exists.

## Table (README text | value | my source | status)
Statuses: MATCH, ROUNDING (how), MISMATCH, UNSOURCED, POST-HOC-NOT-LABELLED, OVERSTATED. Line numbers are of the file named (`cat -n`).
Abbreviations: CPo = `reports/closing_placebo_output.txt`; ROo = `reports/recovery_outcome_output.txt`; AQo = `reports/action_quality_output.txt`; CPk = `verify/closing_placebo_skeptic_raw.txt`; ROk = `verify/recovery_outcome_skeptic_raw.txt`; CPb/ROb/AQb = `verify/*_blind_numbers.md`.

### Summary
| # | README text | value | my source | status |
|---|---|---|---|---|
| 1 | "Contest is usually read at release." | framing | `data/raw/source/docs/data_dictionary/shots.md:43,46` (`contestLevel`, `closestDefDist` "at time of release") shows the vendor fields are release-time; "usually" (what analysts do) has no measured source | UNSOURCED (framing sentence; low stakes) |
| 2 | "reading 0.5 s earlier" | 12 frames = 0.48 s | CP scope:37-41 | ROUNDING (0.48 -> 0.5 s) |
| 3 | "In ten ACB games" | 10 | CPo:1 | MATCH |
| 4 | "close 4.80 ft more in the final 0.48 s than in the window ending 1.52 s earlier" | D 4.7951 | CPo:16; CP scope:40-41 | ROUNDING (4.7951 -> 4.80) |
| 5 | "97.5% CI 4.54 to 5.11" | [4.5440, 5.1120] | CPo:16 | ROUNDING (5.1120 -> 5.11) |
| 6 | "mostly by moving" | defender 3.875 of 4.795 (81%) | CPk:31-35; CPb:95-101 | POST-HOC-NOT-LABELLED (the split is post hoc and labelled so in the body, not in the Summary) |
| 7 | "For dribble-created shots the answer is unresolved." | window-dependent | CP scope Result:124-128 | MATCH |
| 8 | "Late recovery has no detectable association with makes once release distance is fixed, and does not help held-out prediction." | OR 1.0077 [0.7816, 1.2696]; held-out worse | ROo:30, 37-39; RO scope Result:114-119 | MATCH |
| 9 | "SkillCorner's `shotQuality` does rise with it." | +2.34 per SD | ROo:51 | MATCH |

### The measurement
| # | README text | value | my source | status |
|---|---|---|---|---|
| 10 | "Liga ACB 2025-26" | competition_name "Liga ACB", season "2025-2026" | `data/raw/source/data/matches.json` (all 10 rows); `data/raw/source/README.md:7`. Official page says "Liga Endesa ACB dataset 2025/2026" (`fresh_eyes/rules/analytics_cup_2_0_official_page.txt`) | MATCH (shortened name is the data's own) |
| 11 | "the 10 games with tracking (25 Hz)" | 10 games; 25 fps, `wallClock` step 40 ms | `fresh_eyes/review.md:82`; CPo:1 | MATCH |
| 12 | "691 in all, 372 catch-and-shoot, 316 dribble-created ... and three others" | 691 / 372 / 316 / 3 | CPo:3 | MATCH |
| 13 | dribble-created = "pull-up, stepback, shake-and-raise, off-move" | `FAMILY_DRIBBLE_TYPES` | `src/basketball_shot_trace/dataset.py:23`; sample subtypes pull-up 273, stepback 30, shake-and-raise 10, off-move 0 (CPk:19-27) | MATCH (definition; no off-move shot is actually in the sample) |
| 14 | "d is the distance from the shooter to the nearest defender of the shooter's chance" | nearest of the chance's `defPlayerIds` per frame, extrapolated positions included | CP scope:26-28; `shot_trace.py:27-33,136-140`; `data_dictionary/chances.md:25` (`defPlayerIds` = all defensive-team players on court during the chance) | MATCH in substance; wording is poor (see Notes 1) |
| 15 | "R is d at onset (12 frames, 0.5 s, before release) minus d at release" | R05 = d_m05 - d_rel | RO scope:30-31 | ROUNDING (12 frames = 0.48 s) |
| 16 | "the 12 frames ending 1.52 s before release"; "D is the final window's closing minus the earlier window's" | W(38) = d[0]-d[12]; D = W(0)-W(38) | CP scope:38-41 | MATCH |
| 17 | Figure 1 labels "-1.3", "+3.5" (C&S), "+0.7", "+0.9" (dribble) | -1.2849, +3.5102; +0.7378, +0.9277 | `reports/fig_combined_output.txt:2-5`; CPo:9,12; PNG opened | ROUNDING (to 1 decimal) |
| 18 | Figure 1 shading: earlier window and final window | indices 0-12 (-2.00 to -1.52 s), 38-50 (-0.48 to 0 s) | PNG axis and shading read directly: grey band spans -2.00 to -1.52, tan band -0.48 to 0.00; `scripts/fig_combined.py:41-42` | MATCH |
| 19 | Figure 1 legend n = 371 / 313; caption "Mean distance by family" | 371, 313 | CPo:3,8,11; `fig_combined_output.txt:2,4` | MATCH |

### Catch-and-shoot
| # | README text | value | my source | status |
|---|---|---|---|---|
| 20 | "D is +4.80 ft (97.5% CI 4.54 to 5.11, 371 shots, minimum detectable effect 0.36): detected." | 4.7951; [4.5440, 5.1120]; n 371; MDE 0.3581 | CPo:16 | ROUNDING (4.7951, 5.1120, 0.3581 -> 2 dp) |
| 21 | "Defenders close 3.5 ft in the final window and open 1.3 ft in the earlier one" | +3.510; -1.285 | CPo:9 | ROUNDING (-1.285 -> 1.3) |
| 22 | "77% close by 2 ft or more at the end, 5% did earlier" | 0.774; 0.054 | CPo:10 | ROUNDING |
| 23 | "Dropping any one game leaves D between 4.69 and 4.86" | LOGO [4.6946, 4.8569] | CPo:16; CPb:20 | ROUNDING |
| 24 | "shots where shooter and defender are tracked, not extrapolated (+4.88)" | S3, n 331, 4.8842 | CPo:24; CP scope:58-60 (`isDetected == 1` at all four frames) | MATCH (4.8842 -> 4.88) |
| 25 | "against a nearer window (+3.48)" | S2 3.4835 (window ending 1.0 s before) | CPo:22; CP scope:55 | MATCH (pre-registered secondary, correctly not labelled post hoc) |
| 26 | "A post hoc split attributes 3.9 of the 4.8 ft to defender movement" | defender +3.875 (CI 3.59, 4.18) | CPk:31-35; CPb:95-98 | ROUNDING (3.875 -> 3.9); post hoc label present |
| 27 | "the rest to the shooter stopping" | shooter part of D +0.920 (CI 0.67, 1.14): shooter moves away -0.989 ft in the earlier window, -0.070 in the final | CPk:31-35; CPb:95-101 ("the shooter's stopping adding 0.9") | MATCH with a caveat: the decomposition is of position displacement, so what it shows is "the shooter stops drifting away", not a measured stop, and nearest-defender switches are folded into "defender movement" (CPb:101-102). See Notes 2 |
| 28 | "The pattern was seen in an exploratory probe before pre-registration, so the test adds game-clustered inference and a blind re-derivation, not discovery." | disclosure | CP scope:13-18; `reports/closing_placebo.md:3-6` | MATCH |
| 29 | "The earlier window mostly precedes the catch: the comparison is with earlier play, not with no closeout." | the spec says "usually precedes the catch (median release time 0.80 s)" | CP scope:67-69, `fresh_eyes/comparison.md:58`; my probe `verify/combined_readme_probe_release_time_raw.txt`: 98.4% of C&S shots have `releaseTime` < 1.52 s, so the whole earlier window (2.00 to 1.52 s before release) lies before the touch starts; 99.5% < 2.0 s (`releaseTime` = seconds from touch start to release, `shots.md:44`) | MATCH (conservative: "almost always" is supported, "mostly" understates). The family itself is defined partly by `releaseTime` <= 1.5 s (`shots.md:40`), which is why |

### Dribble-created
| # | README text | value | my source | status |
|---|---|---|---|---|
| 30 | "pre-registered D is +0.19 ft (97.5% CI -0.15 to 0.49, 313 shots, MDE 0.40): not detected" | 0.1899; [-0.1542, 0.4887]; n 313; MDE 0.4039 | CPo:17 | ROUNDING |
| 31 | "Against a nearer window, ending 1.0 s before release, the excess is +0.78 ft (0.50 to 1.07)" | S2 dribble 0.7799; 97.5% CI [0.5007, 1.0671] | CPo:23 | MATCH (97.5% level, same as the line before; pre-registered secondary) |
| 32 | "an 8-frame window (post hoc) gives +0.28" | 0.2808, 95% CI [0.0663, 0.4684] | CPk:46 | MATCH (post hoc label present; the CI excludes 0, which README does not say, but it does say the conclusion depends on the window) |
| 33 | "The conclusion depends on the comparison window." | k=13/25/38: +1.17 / +0.78 / +0.19 | CPk:11-16; CPb:82-89 | MATCH |
| 34 | "Post hoc, these defenders close about 1.7 ft in both windows while shooters move away" | defender +1.745 / +1.701; shooter -0.818 / -0.963 | CPk:37-38 | MATCH (post hoc label present) |
| 35 | "so most of the 0.93 ft final-window R is background movement" | W(0) 0.928 vs W(38) 0.738 (80% of it is in the earlier window too) | CPo:12; CPk:37-38 | MATCH (interpretive, supported) |
| 36 | "Any late closing is about 1 ft or less." | nearer windows give +0.78 (S2) and +1.17 (k=13, post hoc); stepback +1.17 | CP scope Result:124-129; CPk:11-16 | ROUNDING (largest value 1.17 -> "about 1 ft") |

### Does late recovery matter
| # | README text | value | my source | status |
|---|---|---|---|---|
| 37 | "makes (238 of 687 shots)" | 238 / 687 | ROo:11-14 | MATCH |
| 38 | "recovery per SD (2.16 ft)" | 2.1611 | ROo:15 | ROUNDING |
| 39 | "holding fixed release distance, shot distance and its square, three-point status and family" | BASE | RO scope:45-46; ROo:21-27 | MATCH |
| 40 | "odds ratio of 1.008 (95% CI 0.782 to 1.270): not detected" | 1.0077 [0.7816, 1.2696] | ROo:30 | ROUNDING |
| 41 | "could only detect odds ratios outside 0.715 to 1.399" | [0.7147, 1.3992] | ROo:31 | ROUNDING |
| 42 | "odds changes of about 20% per SD cannot be ruled out" | CI contains 0.80 and 1.20 | RO scope Result:129-130; ROo:30 | MATCH |
| 43 | "same on tracked frames only (1.004)" | S4 1.0041, n 648 | ROo:60-66 | ROUNDING |
| 44 | "and at 0.4 s and 0.8 s leads and without blocked or fouled shots (post hoc)" | 1.0005; 1.0101; 1.0007 | ROk:7-8, 41 | MATCH (the "(post hoc)" sits only after the last item; leads and blocked/fouled are all post hoc, tracked-frames is pre-registered S4, so the placement is ambiguous but defensible) |
| 45 | "Held out by game, recovery does not improve prediction: it is worse in 10 of 10 games" | BASE+R05 > BASE in 10/10 folds (min +0.00009) | ROo:38-40; ROk:22-32 | MATCH |

### Table 1
| # | README text | value | my source | status |
|---|---|---|---|---|
| 46 | row 1: +4.80, 97.5% CI 4.54 to 5.11, detected | see #20 | CPo:16 | ROUNDING |
| 47 | row 2: +0.19, 97.5% CI -0.15 to 0.49, "not detected, MDE 0.40; unresolved" | see #30 | CPo:17; CP scope:124 | ROUNDING |
| 48 | row 3: OR 1.008, 95% CI 0.782 to 1.270, "not detected, MDE 0.715 to 1.399" | see #40-41 | ROo:30-31 | ROUNDING |
| 49 | row 4: shotQuality per SD +2.34, 95% CI 1.80 to 2.73, detected | 2.3378 [1.8042, 2.7313] | ROo:51 | ROUNDING |
| 50 | row 5: log loss 0.6473 / 0.6521 / 0.6542 | 0.64731 / 0.65209 / 0.65423 | ROo:37 | ROUNDING |
| 51 | row 6: shotQuality/100 0.6386; "gain over constant -0.0087 (-0.0179 to +0.0015)"; post hoc | 0.63862; -0.00869 [-0.01791, +0.00151] | ROk:33-35; ROb:96 | ROUNDING (post hoc label present) |
| 52 | caption "the last row is post hoc" | | ROb:85 ("Skeptic checks (post hoc)") | MATCH |
| 53 | "There is a tension. After the same adjustments, the vendor's shotQuality rises 2.34 points per SD of recovery" | | ROo:42-51 | MATCH |
| 54 | "and is the best held-out make predictor here" | beats BASE (-0.0135, CI [-0.0236, -0.0037]); beats the constant rate by -0.0087 with CI spanning 0 | ROk:33-37; `fresh_eyes/review.md:313-314` ("`shotQuality` may have been fit on these shots (unknown). It is not a held-out comparator.") | OVERSTATED: `shotQuality` is a fixed vendor score, not a model held out from these shots, and the review says exactly that; nothing in the README carries the "may have been trained on these shots" caveat. Better: "scores lowest log loss of the three, as a probability" |
| 55 | same sentence, prose | the figure is a skeptic check | ROb:85-96; ROk:1 | POST-HOC-NOT-LABELLED (only the Table 1 row is tagged post hoc; the prose sentence "best held-out make predictor" is not) |
| 56 | "though its edge over the constant rate is within noise" | CI [-0.0179, +0.0015] | ROk:35 | MATCH |
| 57 | "`shotQuality` is SkillCorner's model on the same tracking, so part of that slope is what the model uses, not basketball" | caveat | RO scope:69-71 | MATCH |

### Also tested
| # | README text | value | my source | status |
|---|---|---|---|---|
| 58 | "A separate pre-registered test on 1,060 half-court shots" | 1,060 | AQ scope Result:198; `reports/action_quality.md:38-39` | MATCH (the 1,060 are half-court, non-second-chance shots with a touch chain and a vendor score; README says only "half-court") |
| 59 | "not scored detectably differently by `shotQuality` than shots with no marked action (-1.24 points, 95% CI -4.14 to +1.65, MDE 4.18)" | est -1.235 (printed), -1.2346 (verifier); CI [-4.141, +1.653]; MDE 4.180 | AQo:55; AQb:31 | ROUNDING (-1.2346 rounds to -1.23; the -1.24 is a double rounding via the 3-dp printout -1.235; CI and MDE match) |
| 60 | "A shooter's own drive scores 9.14 lower (-12.13 to -6.13), surviving multiple-testing correction" | S1 DRV_SELF -9.14 [-12.13, -6.13], BH-adjusted p 0.006, 12 tests | AQ scope Result:200-202; `reports/action_quality.md:58`; AQb:41 | OVERSTATED: numbers match, but the sentence omits the reference group ("than no-action half-court shots at the same location and shot type"), and that group is a mix (70 of 181 are catch-and-shoot threes; the drive group has 1 three in 201). Source reading: "an adjusted association against a heterogeneous reference group, not a statement about drives" (`reports/action_quality.md:83-86`) |
| 61 | "makes cannot tell (odds ratio 0.61, 0.31 to 1.06, post hoc)" | OR 0.605 [0.307, 1.063]; MDE OR 2.41 or 0.41 | AQb:134-136; `verify/action_quality_blind_skeptic_raw.txt:17-19` | ROUNDING (0.605 -> 0.61); post hoc label present. No MDE is given, so under the plan's vocabulary it is neither "not detected (with MDE)" nor a bound; "cannot tell" is acceptable wording but the MDE (OR outside 0.41 to 2.41) would make it explicit |
| 62 | "See `reports/action_quality.md`." | | file exists | MATCH |

### Limits
| # | README text | value | my source | status |
|---|---|---|---|---|
| 63 | "Ten games. Intervals resample games, and with ten clusters they may be too narrow." | threat | CP scope:77; RO scope:91; skeptics: game CI vs shot-level CI are 1.11x wider (RO), narrower for closing C&S (CPb:106-107) | MATCH (hedge; the skeptic checks did not find it inflated) |
| 64 | "Positions are partly extrapolated, with error of roughly 1.5 to 1.9 ft" | mean `predError` per game 1.52 to 1.86 ft over ALL player positions; detected about 0.84-0.91 ft, extrapolated 4.4-5.1 ft; scope docs say "about 1.8 ft" | `fresh_eyes/review.md:114-115`; CP scope:79 | OVERSTATED (understates the limit): the figure is the mean over detected and extrapolated positions together; the sentence reads as if extrapolated positions carry 1.5-1.9 ft, when the review measures 4.4-5.1 ft for them. Shooter extrapolated at release in 7.3%, nearest defender 5.6% (`review.md:131-132`) |
| 65 | "results are means over hundreds of shots, not per-shot readings" | n 313-371 per family | CPo:3 | MATCH |
| 66 | "No shooter-skill control." | | RO scope:94 | MATCH |
| 67 | "The nearest defender is chosen per frame and can change." | | CP scope:28,77; CPb:101-102 | MATCH |
| 68 | "Associations, not causes. The makes bound is wide." | CI 0.78-1.27 | RO scope:60, Result:129-130 | MATCH |
| 69 | "Blind re-derivations shared the bootstrap seed: they check the code, not the sampling." | | RO scope Result:110-111; AQ scope Result:192-193; CPb:8,73 | MATCH |

### What the code gives you, Run it
| # | README text | value | my source | status |
|---|---|---|---|---|
| 70 | "`basketball_shot_trace` turns ... into nearest-defender distance over the two seconds before any release, and one row per jump shot" | PRE_FRAMES 50, 25 fps | `shot_trace.py`; `dataset.py:48-50` | MATCH |
| 71 | "Each test has a spec frozen before its code (`*_SCOPE.md`), a script that writes its own report, and a blind re-derivation in `verify/`" | scope commits precede scripts | `git log --format='%h %ad'`: CP scope 5ff8411 00:38:37 < script f02f214 00:42:31; RO scope 0696544 00:38:37 < aa5fbbf 00:46:04; AQ scope db797be 06:44:50 < 1f70252 06:49:42 (all 2026-10-09). Blind files exist for all three. Closing-placebo S4 was NOT blind-verified (CP scope Result:99-103), but README does not cite S4 | MATCH |
| 72 | "`tests/test_fig_combined.py` shows the figure script refuses to draw if its numbers drift from the verified report" | | `tests/test_fig_combined.py:1-60`; `scripts/fig_combined.py:55-62` (assertion before any drawing) | MATCH (run in Part 3) |
| 73 | "`python scripts/acquire_data.py   # downloads and checksums the 10 games`" | | `scripts/acquire_data.py:1-8,22-60` (SHA-256 against LFS pointer) | MATCH (run in Part 3) |
| 74 | "`python scripts/build.py          # every number and figure above, about 10 min`" | "about 10 min" | `scripts/build.py:1-12,141-145` runs the three evidence scripts; no committed source for the duration | UNSOURCED (timed in Part 3, see `verify/combined_clean_clone.md`) |

## Status counts
Counted over the 74 rows above (a row has exactly one status; the OVERSTATED and POST-HOC-NOT-LABELLED parts of the same sentence in #54/#55 are two rows).
- MATCH: 43
- ROUNDING: 24 (all explained in the row; none changes a reading; #59 is the only one where the printed value is off by 0.01 because of double rounding)
- MISMATCH: 0
- UNSOURCED: 2 (#1 framing sentence, #74 build time)
- POST-HOC-NOT-LABELLED: 2 (#6 "mostly by moving" in the Summary, #55 "best held-out make predictor" in the prose)
- OVERSTATED: 3 (#54 "best held-out make predictor", #60 DRV_SELF reference group omitted, #64 position error)

## Notes on the wording you asked about
1. **"the nearest defender of the shooter's chance".** The measure is sensible and matches the spec (CP scope:26-28: "the nearest player in the chance's `defPlayerIds`", per frame). `defPlayerIds` is every defensive-team player on court during the chance (`chances.md:25`), so d is "distance to the nearest player on the defending team", not to an assigned or guarding defender. The phrase "defender of the shooter's chance" reads as if a defender were designated for the chance. Suggest: "the nearest player on the defending team, chosen separately in each frame". It does not match any narrower reading (e.g. the shot's `closestDefId`, which is the vendor's field at release only).
2. **"the rest to the shooter stopping".** Source: the post hoc "who moves" split (CPk:29-35). C&S final window +3.51 = defender +3.58 + shooter -0.07; earlier window -1.29 = defender -0.30 + shooter -0.99. D parts: defender +3.875, shooter +0.920. So the shooter component is that the shooter drifts about 1 ft away in the earlier window and does not in the final one. The blind verifier's own words: "the shooter's stopping adding 0.9". Supported as "stops drifting away"; speed or catch time was not tested. It also says nothing about the catch (the earlier window precedes it, #29).
3. **"The earlier window mostly precedes the catch".** Supported and understated: 98.4% of catch-and-shoot shots (366 of 372; 1 has a null `releaseTime`) have `releaseTime` under 1.52 s, so the entire earlier window precedes the touch. Caveat: "catch" here is "start of the touch" (`shots.md:44`).
4. **"Liga ACB 2025-26", "25 Hz", "1,060 half-court shots".** All sourced (#10, #11, #58). The 1,060 also exclude second-chance shots and need a touch id, which the README does not say.
5. **"error of roughly 1.5 to 1.9 ft"**: a real number (mean `predError` by game, 1.52 to 1.86), but see #64.
6. **"with ten clusters they may be too narrow"**: a hedge from the specs; the skeptic checks found game CIs not narrower than shot-level ones for the primary RO and CP results (CPb:106-109; ROk:15-19), and narrower for AQ's primary (`action_quality_blind_skeptic_raw.txt:26-28`). The hedge stays true.

## Evidence vocabulary
- "detected": used only where a 97.5% (pre-registered co-primary) or 95% CI excludes 0: C&S D, shotQuality slope, DRV_SELF. Consistent with the plan.
- "not detected (with MDE)": dribble D (MDE 0.40), makes OR (MDE 0.715 to 1.399), AQ primary (MDE 4.18) all carry an MDE. The post hoc makes OR for DRV_SELF (#61) lacks one (MDE OR 2.41).
- "unresolved": used for dribble-created D, where the conclusion changes with the comparison window (S2 detects, 8-frame window detects, pre-registered placebo does not). This is the plan's definition.
- Nothing that failed held-out is described as predictive. The one near miss is #54: `shotQuality` is called "the best held-out make predictor", but its edge over the constant rate is not detected and it is not a held-out model (see #54).
- Post hoc numbers without a label: #6 (Summary) and #55 (prose). Others are labelled.

## Rules compliance (`fresh_eyes/rules/analytics_cup_2_0_official_page.txt`, "Submission Requirements")
| Requirement | Result |
|---|---|
| README.md of up to 1000 words | `wc -w candidates/combined/README.md` = 985 (964 tokens that contain a letter or digit). Pass, margin 15 words by `wc` |
| At most two figures or tables in total | 1 image (Figure 1) + 1 table (Table 1) = 2. Pass, no slack. The code block is not a table |
| LICENSE.md present | `LICENSE.md` at repo root (MIT, Steve Murray). Pass |
| Instructions for a clean environment | "Run it" block: venv, `pip install -e '.[dev]'`, `acquire_data.py`, `build.py`, `pytest`. Present; executed in Part 3 |
| Public repo, code, no data | data/ is gitignored (`acquire_data.py:7-8`). Not checked on GitHub |
| Links resolve once the file sits at the repo root | `figures/fig_combined_closing.png`, `reports/action_quality.md` resolve. **`CLAIMS.md` does not**: it lives at `candidates/combined/CLAIMS.md`, and there is no `CLAIMS.md` at the root. The link breaks unless the file is moved to the root together with the README (or the link becomes `candidates/combined/CLAIMS.md`) |
| Mentioned paths exist at the root | `tests/test_fig_combined.py`, `verify/`, `scripts/acquire_data.py`, `scripts/build.py`, `*_SCOPE.md` all exist |

## Post hoc audit
Post hoc numbers in the README, with label status: stepback/subtype (not used); 8-frame +0.28 (labelled); who-moves 3.9 / 1.7 / shooters (labelled); leads 0.4/0.8 s and blocked/fouled (labelled, placement ambiguous); shotQuality/100 log loss (labelled in table only); DRV_SELF makes OR (labelled). Pre-registered and correctly unlabelled: S2 +3.48 and +0.78, S3 +4.88, S4 1.004, LOGO range, AQ primary and DRV_SELF.

---

# Part 2: comparison with the writer's map (`candidates/combined/CLAIMS.md`, opened only after commit d404daf)

Method: each row of CLAIMS.md (51 rows over six tables) compared with my row for the same README text. AGREE = same source and a compatible status. I re-opened the writer's line citations against the files (they are accurate; the ones I spot-checked were CP out 3/9/10/16/17/22-24, CP skeptic 31-35/37-38/46, RO out 12/15/31/51/65, RO skeptic 7-8/33-36/42, AQ out 5-9/55/65/114, AQ scope 198-206, and the verify-file rows cited).

## Rows that DISAGREE (3)
| CLAIMS.md row | Writer | Mine | Cause |
|---|---|---|---|
| "Any late closing is about 1 ft or less" (Dribble-created table) | post hoc reading | #36 ROUNDING | My table was too lenient. The writer's own status says the sentence is a post hoc reading; the README sentence does not carry the label itself (the "Post hoc," in the sentence before it covers only that sentence). Revised status: **POST-HOC-NOT-LABELLED** |
| "Unresolved" (dribble-created heading and Table 1 row 2) | post hoc reading (spec flaw note, CP scope 91-94) | #7 MATCH | My table was too lenient. The spec has no reading for "S2 disagrees with the primary" (CP scope:91-94 says anything added is post hoc), so "unresolved" for dribble-created is a post hoc reading, and the README never says so (heading, Summary and Table 1 all state it flat). The pre-registered S2 and the post hoc 8-frame window are what drive it. Revised status of #7: **POST-HOC-NOT-LABELLED** |
| "Marked actions vs no action: -1.24 points" | verified (AQ verify 31, 86) | #59 ROUNDING | The verifier's own value is -1.23 (unrounded -1.2346, AQ verify 31, with a note at line 85 that the 0.005-0.01 gap is unexplained); the run's printout is -1.235 (AQ out 55) and the scope's rounded -1.24 is a double rounding. CLAIMS says "verified" and does not mention the 0.01 gap. CI and MDE agree exactly |

## Rows that AGREE (48), with notes where the writer's status carries a README problem
- All sample, count, definition and Table 1 rows (CLAIMS rows for games/rate, jump shots, types, d/R, windows, D, samples, C&S D/MDE/LOGO, 3.5, 1.3, 77/5%, +4.88, +3.48, defender movement, seen-before disclosure, figure curves and n, dribble D, nearest window, 8-frame, final-window R, defender closing, OR, MDE range, SD of R, covariates, 20%, 1.004, leads, blocked/fouled, log losses, 10 of 10, shotQuality slope, shotQuality/100, vendor-model caveat, AQ primary CI and MDE, own drive, own-drive makes, label list, process rows): same sources, same values.
- "Earlier window mostly precedes the catch": writer cites the CP scope reading (descriptive; the "median release time 0.80 s" comes from a probe, `fresh_eyes/comparison.md:58`, which is not blind-verified). My probe supports it (98.4% of C&S shots; `verify/combined_readme_probe_release_time_raw.txt`). AGREE.
- "Best held-out make predictor here, edge within noise": writer marks it post hoc with the right source (RO skeptic 33-36). AGREE on source. The map does not mention the trap in `fresh_eyes/review.md:313-314` (the vendor score may have been fit on these shots, so it is not a held-out comparator), and the README prose does not carry the post hoc label (my #54 OVERSTATED, #55 POST-HOC-NOT-LABELLED stand).
- "Positions partly extrapolated, error roughly 1.5 to 1.9 ft": writer cites `review.md:114` (mean `predError` 1.52 to 1.86). AGREE on source. The map does not note that this is the mean over detected and extrapolated positions together (extrapolated 4.4 to 5.1 ft, `review.md:114-115`), so my #64 OVERSTATED stands.
- "Defender movement 3.9 of 4.8; rest from shooter stopping": writer marks post hoc (CP skeptic 33-35, CP verify 95-102). AGREE with my #26/#27. The README's Summary "mostly by moving" drops the label (my #6).

## README text with no row in the writer's map (not a disagreement, a gap)
"Liga ACB 2025-26" (#10, sourced by me in `matches.json`); "Contest is usually read at release" (#1, UNSOURCED); "about 10 min" for `build.py` (#74); the Limits list items "Ten games ... may be too narrow", "No shooter-skill control", "nearest defender is chosen per frame and can change", "Associations, not causes. The makes bound is wide" (#63, #66-68; all traceable to the specs' Known threats); "results are means over hundreds of shots" (#65). The Run-it commands are instructions, not claims.

## Verified-by-writer rows I could not trace
None. Every "verified" row traced to a line that says what the writer says it says. One caution: "Rounding: README digits are the source's digits, except the window changes quoted to one decimal" is not literally true, because the README also rounds 0.774 to 77%, 0.054 to 5%, 3.875 to 3.9 and 0.48 s to 0.5 s; each is in a CLAIMS row, so nothing is lost.

## Other points from comparing
- CLAIMS.md line 3 says the README "moves" to the repo root; it does not say CLAIMS.md moves. The README's relative link `CLAIMS.md` breaks at the root unless the file moves with it.
- CLAIMS.md omits S4 (same defender) on purpose ("not blind-verified, omitted"); the README does not cite S4. Consistent.
- Correction to my own table: #44's skeptic line for the blocked/fouled run is `verify/recovery_outcome_skeptic_raw.txt:42`, not 41 (the writer's cite of 42 is right).

## Revised status counts after Part 2 (74 rows; original table above is unchanged)
- MATCH 42, ROUNDING 23, MISMATCH 0, UNSOURCED 2 (#1, #74), POST-HOC-NOT-LABELLED 4 (#6 "mostly by moving", #7 "unresolved", #36 "about 1 ft or less", #55 "best held-out make predictor"), OVERSTATED 3 (#54, #60, #64).
- DISAGREE with the writer's map: 3 (two where I was too lenient, one where the writer's "verified" glosses a 0.01 gap).
