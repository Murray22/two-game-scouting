# Fact sheet for Steve's README and video (scouting entry)

Written 2026-11-18 from the committed files at 5636b28; updated 2026-12-05 (card numbers open their plays: shipped; Figure 1 is now that view; the spec flaw's pooled rates recomputed by a committed script; Wong's raw and league rates added for the script); updated 2026-12-11 (the card's trust verdict and its rule; the post hoc intervals on m; the direct-picks convention is SkillCorner's documented one, not an inference; the gain shown positive); updated again 2026-12-11 evening (the verdict split at n = m in place of the 0.25 / 0.5 weight bands, after the round-3 judges; who did the blind re-derivation; the ball's detected flag counted). **These are facts and an order, not sentences.** Use only these
numbers; if you want one that isn't here, ask first. Line numbers are 1-based.

Labels:
- **REGISTERED**: from the pre-registered run (`TWO_GAME_RECOVERY_SCOPE.md`, frozen at 624d54c before any code).
- **POST HOC**: computed after the result was seen. Say or write "checked afterwards" next to it.
- **PAGE**: a descriptive number the page shows (two-game counts, season totals). No inference.
- **DERIVED**: arithmetic on a registered or post hoc number, written by `scripts/fig_scouting_recovery.py` into
  `reports/fig_scouting_recovery_output.txt` (so it has a committed source).
- House vocabulary: "detected" (CI excludes 0) or "not detected" with its MDE. Nothing causal.

Short names: `OUT` = `reports/two_game_recovery_output.txt`; `PH` = `reports/two_game_recovery_posthoc_output.txt`;
`FIG` = `reports/fig_scouting_recovery_output.txt`; `SCOPE` = `TWO_GAME_RECOVERY_SCOPE.md`;
`BLIND` = `verify/two_game_recovery_blind_numbers.md`; `MCI` = `reports/two_game_m_intervals_and_fouled_output.txt` (POST HOC, 2026-12-11); `J1328` = `outputs/scouting_1328.json` (gitignored, regenerated
byte-identically by `scripts/scouting.py`, `verify/scouting_review.md:16`); `LAY` = `reports/layers_output.txt`.

## 1. What I did (the tool)

| Fact | Value | Source | Label |
|---|---|---|---|
| Data | 10 ACB games, 17 teams, 208 rostered players | `BRIEFING.md:33`; 208 also `OUT:7` | PAGE |
| Teams with two tracked games | 3: Breogán, Zaragoza, Dreamland Gran Canaria | `SCOUTING_SCOPE.md:17-25`; `OUT:96-98` | PAGE |
| Featured team chosen by a rule written before the run | Dreamland 34 cells, Zaragoza 30, Breogán 25 | rule `SCOPE:76-79`; counts `OUT:96-99`; blind match `BLIND:37` | REGISTERED |
| Dreamland's two games | vs Bitci Baskonia (8 Feb 2026, home), at BC Barcelona (3 May 2026) | `J1328:6134`, `J1328:6145`; header of `figures/fig_scouting_report.png` | PAGE |
| Dreamland offensive possessions / set half-court chances | 145 / 154 | `J1328:6149`, `J1328:6185`; `SCOUTING_SCOPE.md:20-21` | PAGE |
| Dreamland players on the page | 16 | `J1328:6150`; `LAY:30` | PAGE |
| Dreamland event counts (two games) | 130 shots (127 located), 78 drives, 514 non-self passes, 147 picks, 184 chances | `LAY:17-22` | PAGE |
| "Most common spot" | peak of a smoothed map of every tracked frame (2 ft cells, 3 ft smoothing), not the median | `explorer/README.md:23-26` | PAGE |
| Hollow marker | fewer than 20 tracked possessions | `explorer/README.md:27` | PAGE |
| Zones agree with SkillCorner's own region labels | 99.0% (30,253 of 30,552 locations) | `explorer/README.md:157` | PAGE |
| Replay | 8.3 frames a second from the tracking; ball predicted, not detected, about 1.8 ft error; SkillCorner's per-frame `isDetected` flag is 0 in every sampled frame of the 10 games (33,175 frames with a ball, every 25th frame) | `explorer/README.md:85-87`; `BRIEFING.md:36`; `reports/ball_detected_share_output.txt:11` | PAGE |
| Every drawn shot, drive, pass, pick and possession-log row opens its possession in the replay | yes, at aa66bbe | `explorer/README.md:79-80` | PAGE |
| **Card numbers open their plays** | shipped (47827fc; id gates cb7a3cf; wording f0ed9ad). Every number a card prints that counts tracked plays is a button: its plays are listed and drawn, one more click shows the exceptions, each row opens its replay. Season numbers answer "season total: no tracked plays"; the most-common-spot frame counts are tracking frames and are not linked (so say "built from tracked plays", not "every number"). Checked for all three teams by id against an independent rebuild from the raw events | `explorer/README.md` ("The plays behind a number"); `docs/handoff_evidence.md`; review `verify/evidence_review.md` (ACCEPT WITH NOTES, fixes landed) | PAGE |
| Figure 1 (since 2026-12-05) | Wong's "Drives to the left" opened: 11 that fit, 7 exceptions, card 55% blended | `scripts/fig_scouting_report.py` copies `explorer/checks/shots/evidence/1_drives_left_plays_1440x900.png`; rule: most tracked drives (`explorer/checks/screenshots.mjs`) | PAGE |

**Isaiah Wong, Dreamland** (picked by the screenshots' fixed rules: most tracked shots on the team, `LAY:26`, 19 shots; also most drives, `LAY:27`, 18; Figure 1 and the video use the drives rule):

| Fact | Value | Source | Label |
|---|---|---|---|
| Season games | 32 | `J1328:6425-6427` | PAGE |
| Tracked offensive possessions | 91 | `J1328:6322` | PAGE |
| Most common spot | right corner; 25% of his half-court time within 6 ft of it (5,992 of 23,504 frames) | `J1328` offense.players.15347.usual_spot (from line 6782: peak_share, zones); card in `figures/fig_scouting_report.png` | PAGE |
| Season shot zones (made / attempts) | restricted area 52/71, paint 36/91, mid-range 21/46, corner three 5/15, above-break three 28/82 | `J1328:6643-6684`; key in `figures/fig_scouting_report.png` | PAGE |
| Three-point share | season 33% (105/319); two games 2/19 = 11% raw; card shows **16%, blended** (m 4.187, L 0.4140: (2 + 4.187 x 0.4140) / (19 + 4.187) = 16.1%), raw 11% beside it (19 > 4.2, so until 2026-12-11 the card showed the raw 11%) | `J1328:6430` (season T1), `J1328:6749` (tracked T1); `outputs/two_game_recovery_m.json` | PAGE |
| Drives to the left | season 49% (124/255); two games 11/18; card shows **55%, blended** (18 < 39.1), raw 61% beside it | `J1328:6434`, `J1328:6753`; blend rule `explorer/src/model.ts:8-14` | PAGE |
| Drives to the left, the blend's parts | raw two-game 61% (11/18 = 61.1%); league 52% (L_T2 0.5232); blend (11 + 39.150 x 0.5232) / (18 + 39.150) = 55.1%, shown 55% | `J1328:6753`; `OUT:33`; `outputs/two_game_recovery_m.json`; `video/checks/make-data.mjs` recomputes it from those files | PAGE |
| Drive ends in a kick-out | season 20% (51/255); two games 3/18; card 25% blended, raw 17% beside it | `J1328:6438`, `J1328:6757` | PAGE |
| Drive ends at the rim | season 45% (114/255); two games 8/18; card 41% blended, raw 44% beside it | `J1328:6442`, `J1328:6761` | PAGE |
| Drive off a pick | season 45% (114/255); two games 7/18 = 39% raw; card shows **40%, blended** ((7 + 3.645 x 0.4576) / (18 + 3.645) = 40.0%), raw 39% beside it (18 > 3.6, so until 2026-12-11 the card showed the raw 39%) | `J1328:6446`, `J1328:6765` | PAGE |
| Trust verdict on his card (since 2026-12-11; rule in section 3) | his two games' share of the blend's weight, w = n / (n + m), and which side of m his n is on: three-point share 19 shots against m 4.2, "Leans on his games: 82%"; drives to the left 18 against m 39.1, **"Leans on the league: his games carry 31%"** (18 / (18 + 39.15)); kick-out 18 against 33.6, leans on the league, 35%; rim 18 against 31.4, leans on the league, 36%; drive off a pick 18 against 3.6, leans on his games, 83%; handler rate, direct picks 91 possessions against m 7.4, leans on his games, 92% | `J1328:6749-6765` (tracked n); `outputs/two_game_recovery_m.json` (m); rule `explorer/src/model.ts` (`verdict`) | PAGE (display rule set after the study) |

## 2. Why this problem

| Fact | Value | Source | Label |
|---|---|---|---|
| The question | how much of a season tendency do two tracked games recover, and how far to pull a two-game number toward the league average | `SCOPE:1`, `SCOPE:7-9` | REGISTERED |
| Small samples on the page | median shooter 6 shots; 182 of 208 players in one game only | `BRIEFING.md:33-34` | PAGE |
| Steve's thesis (scouts need numbers they can see the plays behind) | in his words | `GameVibe/game-lab/scouting-program/ROADMAP.md`, "Why this exists" | Steve's own |
| *(Your own reason goes here, in your words.)* | | | |

## 3. How I approached and solved it

| Fact | Value | Source | Label |
|---|---|---|---|
| Pre-registered before any result was seen (count probes before the spec are disclosed in `SCOPE:11-19`; say "before any result was seen", not "before I ran anything") | commit 624d54c; run 5bfb769 | `reports/two_game_recovery.md:3`; `SCOPE:3`, `SCOPE:93` | REGISTERED |
| Target | the player's rate in his untracked season games (season total minus tracked games) | `SCOPE:40-41` | REGISTERED |
| Three estimates | raw tracked rate (one or two games); league average (players in none of the 10 games); blend (empirical Bayes, strength m fitted on untracked players) | `SCOPE:49-57` | REGISTERED |
| Six tendencies | three-point share; drives left; drive ends in kick-out; drive ends at the rim; drive off a pick; pick-and-roll handler rate | `SCOPE:29-36` | REGISTERED |
| Sample | 826 player-tendency pairs, 200 players in the bootstrap | `OUT:27`, `OUT:40` | REGISTERED |
| Tracked games per player | 182 of 208 rostered players in one tracked game, 26 in two, none in more; 706 of the 826 kept pairs (85.5%) and 174 of the 200 study players come from one-game players (counted from each game's roster; counting by team gives 666 and 160, since 44 players are on the three two-game teams but only 26 appear in both games) | `reports/blind_check_counts_output.txt:4`, `:7-8` (`scripts/blind_check_counts.py`) | DESCRIPTIVE (post hoc count) |
| Leave-one-game-out D | -0.007707 to -0.006120 (all-data -0.006847); the CI resamples players only, not games | `OUT:93`; `SCOPE` (player bootstrap) | REGISTERED |
| **Primary D** (blend minus the better baseline, mean over tendencies; negative = blend wins) | **-0.006847, 95% CI [-0.008743, -0.003905], MDE 0.003472: DETECTED**. Shown as the blend's gain (-D): 0.0068 in squared error, 95% CI 0.0039 to 0.0087 (README and video) | `OUT:47-48` | REGISTERED |
| Leave one game out | D from -0.007707 to -0.006120 | `OUT:93` | REGISTERED |
| Sensitivity (no subtraction) | D -0.007920 [-0.009708, -0.005215] | `OUT:73` | REGISTERED |
| Blind re-derivation from the spec | every item reproduced, no mismatches. Done by a separate AI coding agent given only the written plan (say "a separate AI agent, given only the written plan", never just "blind") | `BLIND:68` | REGISTERED (verification) |
| m (actions before his own number gets half the weight) | three-point share 4.2 shots; drives left 39.1; kick-out 33.6; rim 31.4; off a pick 3.6 drives; handler rate 7.4 possessions | `OUT:59-64` | REGISTERED |
| 95% bootstrap interval on m (untracked pool resampled by player, L and m refit per draw, 2000 draws) | three-point share 3.0 to 6.5 shots; drives left 23.1 to 109.7; kick-out 20.1 to 100.0; rim 17.5 to 100.2; off a pick 2.6 to 6.3 drives; handler rate 5.5 to 9.8 possessions. Say "around twenty to a hundred drives" for drive direction and endings (17.5 to 109.7) | `MCI:5-10` | **POST HOC** |
| Most tracked drives anyone has in the 10 games (T2 to T5) | 27 (three-point share: 31 shots; handler rate: 115 possessions). Players with tracked drives at or above the interval's low end: drives left 1, kick-out 1, rim 5; at or above m: 0. Say "nobody here has over twenty-seven", never "nobody reaches half the weight" | `MCI:6-8`; `reports/max_tracked_drives_output.txt:1-4` | **POST HOC** (count) |
| Card trust verdict rule | Two bands, split at n = m, the blend's own half-weight point (W = round(100 n / (n + m))). n < m: "Leans on the league: his games carry W%"; n >= m (n = m included, W = 50): "Leans on his games: W%". Tooltip: "Weight on his own tracked games in the blend, n/(n+m); half at m = M unit (post hoc 95% range LO to HI)." There is no 0.25 band and no other cut-off: the 0.25 / 0.5 weight bands of the first version ("little / some / strong signal") were dropped on 2026-12-11 after the round-3 judges, because Wong's drives-left row read "some signal" while the study finds drive direction from two games close to noise. The verdict reports weight, not a tested gain: the study measured m, not whether a given weight helps. Every tracked tendency row with an m and n > 0 (T1 to T5, and the direct-picks handler rate with T6's m); none on counts-only rows, without an m, or at 0 tracked | `explorer/src/model.ts` (`verdict`, `verdictBand`); intervals exported to `manifest.json` by `scripts/scouting_export.py` from `MCI` | PAGE (display rule, post hoc) |
| Blend error as % of the better baseline | three-point share 51.8%; drives left 97.5%; kick-out 97.0%; rim 94.4%; off a pick 63.7%; handler (registered) 130.2% | `FIG:7-12`; same values computed blind, `BLIND:40` | DERIVED from REGISTERED |
| Typical miss, raw vs league vs blend (percentage points, = 100 x sqrt(MSE)) | three-point share 21.3 / 22.5 / 15.3; drives left 34.7 / 10.0 / 9.9; kick-out 28.0 / 9.0 / 8.8; rim 31.4 / 10.0 / 9.8; off a pick 27.5 / 24.6 / 19.6 | `FIG:7-11`; MSEs `OUT:51-55` | DERIVED from REGISTERED |
| Blend beats raw / league, pairs | e.g. drives left 99 / 60 of 112 | `OUT:52` | REGISTERED |
| **Spec flaw** | my tracked handler count included every pick; SkillCorner's data notes say the season picks aggregates count direct picks only ("Picks convention": `direct` = true on the picks table, about 52% of pick events), and the pooled rates agree (direct non-handoff picks give 0.0952). Tracked 0.1877 picks per possession against season 0.0971; direct only 0.1017 (pooled over the 205 players with tracked possessions and a season row). The note was in the data repo before the spec; I missed it. Found after the run because the blend was worse than the league average (130%). Registered result stands as run, flaw included. | `data/raw/source/docs/KNOWN_ISSUES.md:9` (SkillCorner, "Picks convention"); `SCOPE:93-100`; the pooled rates recomputed by `scripts/t6_pooled_rates.py` -> `reports/t6_pooled_rates_output.txt:3-5` (205 players; identical to the note) | documented by SkillCorner; disclosed after the run |
| Handler rate, direct picks | typical miss raw 7.3 / league 11.5 / blend 5.9 per 100 possessions; blend 66.2% of raw's error | `PH:23`; `FIG:13` | **POST HOC** |
| D with direct picks in place of all picks | -0.007766 [-0.009363, -0.005056] | `PH:24` | **POST HOC** |
| D on five tendencies, handler rate out | -0.008957 [-0.010900, -0.005730] | `PH:33`; `BLIND:42` | **POST HOC** |
| The page uses the direct-pick handler rate, labelled | yes | `explorer/README.md:9` | PAGE |

## 4. Implications and open-source potential

| Fact | Value | Source | Label |
|---|---|---|---|
| Rule for a two-game card | blend drive direction and endings hard (31 to 39 drives before his own number gets half the weight; post hoc intervals 17.5 to 109.7, `MCI:6-8`); trust three-point share and pick drives after about 4 | `OUT:59-64` | REGISTERED (intervals POST HOC) |
| Data layer reviewed independently | 273 field comparisons match, 1 differs (a diagnostic, not a shown number) | `verify/scouting_review.md:3` | verification |
| Layers reviewed independently, after fixes | 1,450 comparisons, 0 mismatches | `verify/layers_review.md:103` | verification |
| Reruns byte-identical | scouting outputs byte-identical on regeneration | `verify/scouting_review.md:16` | verification |
| Clean-clone run of the README's steps (2026-12-05, clone of ab321a4, Python 3.14.4, Node 22.23.2) | 2414 s (40 min) in all, on a machine also rendering the video: venv 11 s, pip 64 s, acquire 29 s, scouting 94 s, layers 38 s, evidence 24 s, study 7 + 3 s, Figure 2 1 s, build.py 1339 s, pytest 698 s (208 passed), export 81 s, npm install + test (105 passed) + build 25 s; `git status` empty after the run (every tracked figure and report the steps rewrite came out identical); scouting, layers and evidence JSONs, `two_game_recovery_m.json` and all 35 explorer data files byte-identical to the working repo. The 2026-11-18 run (5636b28, 176 + 92 tests) took about 10 min on a quiet machine | `reports/handoff_2026-12-05_weekend_prep.md` (Clean clone section; log pasted) | verification |
| Reused, credited | court drawing (`explorer/src/court.ts`, `Court.tsx`), replay packing (`scripts/replay_pack.py`), replay decoder, playback and stage; Steve's own GameVibe code, MIT | `explorer/README.md:137`, `:226-228` | |
| Licence | MIT | `LICENSE.md:1` | |

## Disclosures that must survive any trim

- The labels (pick coverage, drive direction and endings) are SkillCorner model outputs; the season files are the same
  vendor's, so agreement is not independent evidence (`reports/two_game_recovery.md:137`).
- The gain sits in players with few tracked actions: on the 318 pairs with 10 or more tracked actions, D -0.001712, CI
  [-0.003574, +0.000239], spans 0 (`BLIND:42`, reproduced by `reports/blind_check_counts_output.txt:12-13`; **POST HOC**;
  T2-T5 have only 19 pairs each there). 186 of the 318 are the flawed handler rate; with direct picks instead, D
  -0.002778 [-0.004414, -0.001123] (`reports/blind_check_counts_output.txt:21-22`, **POST HOC**).
- The league average and m come from players in no tracked game, who may differ from tracked players in minutes and
  role (`SCOPE:49-57`).
- The interval resamples players, not games; leaving each game out gives D from -0.007707 to -0.006120 (`OUT:93`).
- The study tested blending every number. Since 2026-12-11 the page does the same: every tracked tendency with at least
  one tracked trial shows the blend as its headline, with the raw tracked rate and its count beside it
  (`explorer/src/model.ts:8-14`). Before that it switched to the raw number at m, a rule the study never tested.
- The spec flaw and the post hoc handler rate (above).
- Ball position is predicted, never detected, about 1.8 ft error (`BRIEFING.md:36`): the ball's `isDetected` flag is 0 in all 33,175 sampled frames with a ball (every 25th frame of the 10 games; `reports/ball_detected_share_output.txt:11`).
- Defence tab: two games only, no season data, no study (`SCOUTING_SCOPE.md:29`).
- Pairs where the tracked count exceeds the season count are dropped: 4 pairs (T1 1, T6 3; `OUT:21`, `OUT:26`). Season
  files cover 293 of 327 games and include the 10 tracked games (`data/raw/source/README.md:79`), so this is not a
  missing game; 0 handlers are inconsistent once picks are direct (`reports/two_game_recovery_posthoc_output.txt:4`),
  so the 3 T6 pairs match the spec flaw. (`SCOPE:15-16` guessed a tracked game might be missing; the data README says
  otherwise.)

## Budget

- Script: 368 spoken words before your own line (`SCRIPT_DRAFT.md`, 2026-12-11 evening revision).
  Read at 2.3 words a second with your line at about 20 words it runs 178.7 s; `npm run check` fails if it would pass
  180 s at that pace. The silent cut times it at 2.5 words a second: 165.2 s with an 8 s hold for your line.
- README: at most 1,000 words and two exhibits; the draft uses both on figures, so it has **no tables**. Counted as
  `wc -w` of everything above `## Facts used` (headings, both captions, the code block and your placeholder included):
  977 after the 2026-12-05 re-check fixes (974 after the blind check, 956 before). The placeholder is 6 words, so your
  own line, YouTube link included, can be 29 words (a link counts as one word: 28 words plus the link). The `## Facts used` appendix is for the draft check only and comes out before the README moves to the root.
- Without `scripts/build.py` (the earlier closeout analysis), one old smoke test fails
  (`tests/test_smoke.py::test_committed_figures_match_build_outputs` needs its outputs), so the steps keep it.
