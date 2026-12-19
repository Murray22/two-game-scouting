# Fresh-eyes review: PySport x SkillCorner Analytics Cup 2.0, basketball

Date: 2026-10-09. Written before looking at the existing draft.

## 0. Disclosures (what I saw that I was meant not to)

1. The session context contained a memory-index summary about a prior SkillCorner-cup entry (it named a basketball entry
   and a 2000-word-notebook plus 500-word-abstract format, and a couple of status phrases). I did not use it. The format
   claim is wrong for this edition: the official page says a 1000-word README, at most two figures or tables, and a
   1-minute video (Section 1).
2. `pyproject.toml` (the one file I was allowed) carries a description of the draft: nearest-defender distance and ball
   height in the two seconds before a jump shot. Candidate question 2 below overlaps that, so treat that overlap as
   not independent.
3. A web search surfaced the title of a third-party repo, `mattiacoltro/analytics-cup-basketball` ("Basketball track:
   Shot Quality"). I did not open it. It is evidence that other entrants are on the suggested theme.

I did not read README, STATUS, docs/, figures/, outputs/, src/, scripts/, tests/, notebooks, git history, or anything in
the GameVibe game-lab or football repo.

## 1. The competition (official page, snapshotted)

Sources, all in `fresh_eyes/rules/`:
- `analytics_cup_2_0_official_page.txt`: https://pysport.org/analytics-cup/editions/analytics-cup2 (also
  https://analytics-cup.org, which redirects to pysport.org/analytics-cup). The site is a JavaScript single-page app that
  fetch tools render as an empty shell, so the text was extracted from the page's own embedded JSON in
  `https://pysport.org/static/js/main.f1116a80.js` (`slug: analytics-cup2`). Rendered to text, nothing edited.
- `submission_portal_pretalx.txt`: https://pretalx.pysport.org/analytics-cup-2/cfp (what https://submissions.analytics-cup.org
  redirects to).
- `data_licence_MIT.txt`, `data_publisher_limitations.txt`: from the data repo's own LICENSE, README, KNOWN_ISSUES.
- There is no separate rules, judging or submission sub-page. The rules, criteria and requirements are sections of the
  one page above; the submission portal adds the form description.

**What is judged (five criteria, 20% each):** Relevance (meaningful sporting question or real-world problem), Methodology
(technically sound, transparent, appropriate), Originality (fresh idea, approach or application), Communication (clear,
supported by effective evidence or visualisation), Open-source potential (others can reproduce, reuse, develop it).
Reviewers are a panel from sports, data and open-source analytics.

**Theme:** Basketball: "Shot Quality. What makes one shot better than another?" It is a suggestion only: the FAQ says
participants "are free to explore another question". There are no fixed tracks.

**Hard limits and format:**
- One public YouTube video, at most 1 minute, voiced by the entrant.
- Public GitHub repo with all code and files except the data, with an open-source licence and a `LICENSE.md`. It must
  work out of the box.
- `README.md` of at most 1000 words, at most **two figures or tables in total**, with reproduction instructions for a
  clean environment.
- Reproducible without proprietary software (no Excel, Tableau, PowerBI).
- Substantial new work made for the Cup; a previous project may not be resubmitted or lightly adapted.
- Individuals or pairs. One region only (Europe/Paris 17 Feb 2027, or USA/Boston 24 Feb 2027). One basketball and one
  football entry allowed, same region.
- Deadline 18 Dec 2026 on the page (portal text: closes 2026-12-19 00:01 UTC). Finalists announced 8 Jan 2027. From
  today that is 70 days.
- Six finalists per region get EUR/USD 500 each, must present in person (remote talks not accepted). Regional winner gets a
  1,500 grant conditional on turning the work into a Python package or a functional PR to an existing package.

**Disqualifies:** additional data of any kind (the page names video and extra SkillCorner tracking/event data), late
submission, work that does not run out of the box, plagiarised or non-original work, false registration info,
manipulating review, breach of the code of conduct.

**Data licence:** the data repo is MIT, (c) 2026 SkillCorner (`rules/data_licence_MIT.txt`). The rules add that SkillCorner
retains rights to the datasets and may use submissions for promotional purposes. The portal says both datasets will be
released as open data after the competition. The data README asks entrants to credit SkillCorner.

**Where the official page and the data repo disagree (official page wins, but I list measured truth):**
- Aggregates: the official page says "shots, picks and drives from 327 games". The data README says 293 of 327. Measured:
  the sum over teams of the largest `games_played` is 585, which implies 292.5, so about 293 games (probe 06).
- Ball `isDetected`: documentation says 1.0 means detected. Measured: it is 0.0 on every ball frame in all 10 games
  (probe 03). The flag carries no information.
- The per-game `data/raw/source/data/matches/*/..._tracking_data.jsonl.gz` files are 133-byte Git LFS pointers. The real
  tracking is in `data/raw/tracking/`.
- Docs say about half of frames are dead time. Measured: 26 to 55 percent of file frames are dead (45 to 74 percent carry
  players), game dependent (probe 02).

## 2. The data, measured

All numbers below are from `fresh_eyes/probes/pNN_*.py`, outputs in `pNN_out.*`. Run with
`.venv/bin/python -I`. Probe 01 parses the tracking into a cache outside the repo.

### 2.1 Inventory
- 10 ACB 2025-26 games (Oct 2025 to May 2026), 20 team-games, **17 teams** (Zaragoza, Breogan, Gran Canaria appear twice).
  208 rostered players: **182 appear in one game, 26 in two** (probe 06). Rosters are 11 or 12 per team-game.
- Tracking: gzip JSONL, 25 fps, one row per frame. 121,793 to 172,257 frames per game (81 to 115 minutes of video).
  `wallClock` steps are 40 ms in every game; the median and minimum are 40 (probe 02).
  Player objects: `xyz` (feet, origin court centre), `speed` (ft/s), `jersey`, `playerId`, `isDetected`, `predError`.
  Ball object: `xyz`, `speed`, `isDetected`, `predError`. Fields per frame: clocks, period, stopped flag, shot clock.
- Active frames (players present) are 45 to 74 percent of frames. On every active frame there are **exactly 5 home plus
  5 away players** and a ball (probe 02). Players are only the on-court ten. Period sets are 1 to 4 (game 178442 has an
  overtime period).
- Game-clock coverage is high: tracking is present for 95.9 to 99.0 percent of the seconds the game clock runs
  (probe 10a). Per game, 38.5 to 44.3 tracked live minutes.
- Frame gaps: 3 to 4 per game. Most sit in dead time, but 114169 loses 3,070 frames (about 2 minutes) between active
  frames, with a 2,359-frame (94 s) single gap, and 114086 loses 738 (probe 03).
- Event file: 20 tables per game. Totals over 10 games: 2,055 chances, 1,564 possessions, **1,459 shots**, 430 free
  throws, 768 rebounds, 248 turnovers, 443 fouls, 6,662 touches, 4,786 passes, 13,962 dribbles, 1,520 picks, 660 drives,
  1,103 off-ball screens, 601 closeouts, 417 handoffs, 180 isolations, 105 posts (probe 05).
- Season aggregates (not tracking): shots 326 rows / 316 players / 308 columns / 38,029 attempts; drives 301 rows;
  picks 319 rows / 684 columns. About 293 games. Offence only, player-team-season grain, 5 "total" rows for traded players,
  9 players carry two ids (alias file). **No column in the shots aggregate carries defender distance or shotQuality**
  (probe 06). The 10 games are a strict subset of the aggregates: a player's 10-game shots are on average 7.7 percent of
  their season attempts (median 4.6 percent).

### 2.2 Coordinates and linkage
- Tracking x is **not normalised**: the sign of the event `location` x matches the tracking x of the shooter for only
  49.6 percent of shots. Resolving the attack direction (taking the better of same or mirrored) the event location equals
  the tracking position at `startFrame` exactly (median and p90 error 0.0 ft, max 2.9 ft; probe 07). Without the flip the
  median error is 27 ft. Events are computed from this same tracking, so they are **not independent validation** of it.
- Event frames index straight into tracking frames; all 1,459 release frames exist in the tracking file, and 1,458 have
  all ten players.
- Players are z = 0 in every row of every game (probe 02). Ball z is real: median 3.5 ft, p99 about 14.5 ft, minimum
  down to -6.4 ft (calibration noise), release-frame ball z mean 8.64 ft, sd 1.13 (probe 07). Positions outside the
  court lines: 0.8 to 1.5 percent of player-frames (0.2 to 0.4 percent beyond 3 ft outside).

### 2.3 Detection, error and smoothing
- Detected share of player positions: 76.2 to 82.8 percent per game. Mean `predError` 1.52 to 1.86 ft, p95 4.9 to 6.3 ft;
  detected about 0.84 to 0.91 ft, extrapolated 4.4 to 5.1 ft. These match the publisher's stated ranges (probe 02).
  Ball `predError` mean 1.76 to 1.94 ft, p95 4.4 to 5.7 ft. Ball detection flag: see Section 1, useless.
- **Who is off camera is structured, not random** (probe 04). Detected share by distance from the ball: 0.901 (<8 ft),
  0.844, 0.843, 0.820, 0.669 (32 to 48 ft), **0.275 (>48 ft)**. By |x| from midcourt: 0.622 within 10 ft, 0.867 at 30 to
  40 ft. Home versus away within 0.03. By quarter and clock bucket flat (0.785 to 0.816).
  Undetected runs: 33,065 runs, median 1.12 s, p90 4.68 s, p99 10.6 s, max 85 s; 71 percent of extrapolated frames sit in
  runs longer than 2 s.
- Per-player-game detection rate (191 player-games with at least 20,000 tracked frames): mean 0.805, sd 0.033, range
  0.696 to 0.866. Its first-half versus second-half correlation is r = 0.31 (Spearman-Brown 0.48) (probe 09): coverage
  itself is a mildly stable per-player trait.
- Speed: reported speed matches a first difference of position (r 0.997 to 0.998). Implausible frames are rare: reported
  speed above 30 ft/s on 0 to 14 frames per game out of 0.7 to 1.1 million, though a game's maximum can reach 62.6 ft/s.
  Second differences (acceleration proxy): p99 46 to 52 ft/s^2; 0.5 to 0.7 percent above 60 ft/s^2. Lag-1 autocorrelation
  of fully detected x-acceleration is +0.16 to +0.18 (white measurement noise would give about -0.67), so the series is
  already smoothed. Extrapolated stretches are smoother still: median acceleration 1.65 to 2.40 ft/s^2 against 2.0 to
  3.2 for detected stretches (probe 03). "Smoother" in extrapolated stretches is an artifact, not calm play.
- Where the shots are: at the release frame the shooter is extrapolated in 7.3 percent of shots, the nearest defender in
  5.6 percent, either in 12.2 percent (probe 07). Over the 2 s before release, 99.3 percent of shots have 51 contiguous
  frames; for jump shots the shooter is detected in all frames in 93.3 percent (all shots 83.8 percent) (probe 11). At
  release, 65.5 percent of shots have all ten players detected, 94.7 percent at least eight (probe 13). **Shots are
  better covered than play in general** (camera follows the ball), so shot-centred measures are the best case, and
  off-ball and transition measures are the worst.

### 2.4 How the event fields are built
- `closestDefDist` is the tracking nearest-opponent distance to the shooter at `startFrame`: exact (|diff| <= 0.01 ft)
  for 1,347 of 1,433 shots; 28 differ by more than 1 ft; same defender id in 99.4 percent (probe 07). It is therefore
  computed including extrapolated positions. Where either end is extrapolated, mean `closestDefDist` is 3.16 ft versus
  4.55 ft (median 2.42 versus 3.80); that confounds with shot type (probe 08).
- `contestLevel` is not a function of distance: non-blocked Spearman 0.50 against distance, overlapping ranges (light
  median 4.13 ft, average 4.48 ft, open 5.98 ft, plus 2.77 ft) (probe 08).
- `shotQuality` (vendor, 0 to 100, method undocumented, **present on 1,433 shots and absent from every aggregate**): decile
  means 16.9 to 86.8 against make rates 19.4 to 82.6 percent, overall mean 43.2 against FG 41.7 percent, correlation with
  make 0.386, Brier 0.207 against 0.243 for the league rate. Public columns reproduce 49 percent of its variance in
  sample (distance alone: 23 percent); residual sd 13.6 points. It is close to a calibrated make probability, so it is
  the benchmark any "shot quality" model is implicitly compared against.
- Assigned matchup interval covers the release for 86.6 percent of shots; the assigned defender is the nearest defender in
  68.9 percent of those (probe 12). Vendor chance `qualityIndex` marks 93 percent of chances usable; 93 shots sit in chances
  flagged below 3.
- 26 shots (1.8 percent) lack location, region, shot type, contest level and shotQuality.
- Fields defined by the result or its aftermath: `contestLevel == 'blocked'` (51 shots, 0 made), `blocked` (same 51),
  `assisted` (**320 shots, all made**), `fouled` (143 shots, make rate 22.4 percent) (probe 13).

### 2.5 Repeatability, measured (probe 09, halves = periods 1 to 2 versus 3 to 4, at least 2 min tracked per half)
| Measure | Unit | n | r | Spearman-Brown |
|---|---|---|---|---|
| mean speed | player-game | 201 | 0.61 | 0.76 |
| mean distance to nearest opponent | player-game | 201 | 0.67 | 0.80 |
| same, both ends detected only | player-game | 201 | 0.73 | 0.85 |
| mean abs y position | player-game | 201 | 0.92 | 0.96 |
| detection rate | player-game | 201 | 0.31 | 0.48 |
| team spread (mean distance to own centroid) | team-game | 20 | 0.63 | |
| mean shotQuality of a team's shots | team-game | 20 | 0.13 | 0.23 |
| mean closestDefDist of a team's shots | team-game | 20 | 0.11 | 0.19 |
| FG% of a team's shots | team-game | 20 | 0.10 | 0.18 |

Shot-level variance shares (ICC(1), probe 09): by shooter, closestDefDist 0.076, shotQuality 0.101, distance 0.190,
catch-and-shoot 0.231, release time 0.132, **made 0.000 (-0.005)**; by team-game, all at or below 0.017. Shooter ICC is
inflated by the fact that most shooters appear in one game (shooter and game are confounded). Continuous tracking
measures are reliable at the player-game level; single-shot outcomes are not reliable at any grouping available here.

## 3. Review

### 3.1 Measurement resolution
Can resolve: where players are to about 0.9 ft when detected (about 4.4 to 5.1 ft when extrapolated), how fast they move,
5v5 geometry at 25 fps, the shooter and nearest defender at release (about 88 percent of shots have both detected), the
2 s before a shot (99 percent present), ball height at the 1 ft scale (sd 1.13 at release, minimum -6 ft means calibration
noise).
Cannot resolve: anything about limbs, hands, jump height, or facing (players z = 0, no pose in the basketball release);
"open" in the sense of arm reach; off-ball positions of players more than 32 ft from the ball (67 percent, then 28 percent
detected); events shorter than a few frames; the identity of a defender through a pile-up (nearest defender 69 percent
agrees with the assigned matchup).

### 3.2 Sample size and detectable effects (probe 10, two-sided alpha 0.05, 80 percent power, Fisher z)
| Unit | n | smallest detectable |r| |
|---|---|---|
| shots with tracking context | 1,433 | 0.074 |
| player-games | 201 | 0.197 |
| shooters (any) | 191 | 0.202 |
| shooters with at least 10 shots | 56 | 0.367 |
| shooters with at least 20 shots | 6 | 0.924 |
| team-games | 20 | 0.591 |
| teams | 17 | 0.634 |
| games | 10 | 0.785 |
| season aggregate rows, all | 321 | 0.156 |
| season aggregate rows, at least 100 attempts | 176 | 0.210 |
| season aggregate rows, at least 300 attempts | 16 | 0.651 |

- Shots per shooter across the 10 games: mean 7.6, median 6, max 31; 56 shooters with 10 or more, 6 with 20 or more.
  Drives per player: median 3, 19 players with 10 or more. Closeouts: 7 players with 10 or more. Pick-handler events: 62
  players with 10 or more. Touches: 176 players with 10 or more.
- Shot-level logistic regression on a standardised covariate: smallest detectable slope 0.150 (OR 1.16) ignoring
  clustering; 0.193 (OR 1.21) with an assumed (prior) ICC of 0.10 over shooter clusters of 7.5.
- Open versus plus-contested FG%: a gap under about 9.8 points is not detectable (before clustering).
- A player's observed FG% over this sample has reliability about 0.03 to 0.07 under a prior true-skill sd of 3 to 5 FG%
  points (n = 7.6 shots), about 0.07 to 0.17 at n = 20 (probe 10). Observed shooter ICC of the make outcome is zero.
- Power is a feature of the unit, not the data size: 1,433 shots is decent for shot-level questions, fatal for
  per-player and per-team ones.

### 3.3 Missing context
Player position, height, wingspan, handedness, age; any pose or hand data; opponent strength, team ratings; lineup
history beyond the chance rosters; play calls; officiating; arena or camera setup; shot clock is null on 22 to 47 percent
of active frames (probe 02); no defensive aggregates ("offence-only" per publisher); nothing for the other 283 games at
tracking level; no ids for players beyond 10 games, so no cross-team pooling beyond the 26 two-game players and the 3
repeat teams. External stats (heights, ratings) would be "additional data" under the rules; the page names video and
extra SkillCorner data, so anything else is ambiguous. Ask on the Discord before using it.

### 3.4 Answerable versus never answerable
Answerable here:
- Shot-level descriptive and predictive questions on 1,433 shots with leave-one-game-out validation.
- How the vendor's shot-context fields behave under tracking error (coverage-aware features).
- What action preceded the shot (pick, drive, off-ball screen, closeout, handoff, touch chain via `touchId`), as long as
  the unit is the shot, not the player.
- Season-scale player shot profiles from the aggregates (no tracking), at n about 176 to 321 players.
- Team-level geometry descriptions (spread, shape) where the measure is reliable (r 0.63 at n = 20), but only as
  description, not comparison between teams.

Never answerable (any modelling skill):
- A player's shot-making skill above expectation from the 10 games: reliability about 0.03 to 0.17 (prior), observed ICC
  of make 0.
- Causal effect of a defender or contest on a make: no randomisation, shooters and defenders select each other.
- Defender or defence quality at player level: events rarely repeat a defender; no defensive aggregate.
- Anything needing limbs, hands, jump height or gaze: not recorded.
- Season-long or between-game stability of any player or team measure: 182 of 208 players appear once.
- Any claim about all 17 teams from 3 teams with two games.

### 3.5 Top three candidate questions

All effect sizes are PRIORS (my guess before data), not findings.

**Q1. How much of the "contest" signal is measurement, and does it survive coverage control?**
- Measure: `closestDefDist` at release and `contestLevel`, recomputed from tracking with an uncertainty from `predError`
  and the extrapolation flags (7.3 percent shooter, 5.6 percent defender, 12.2 percent either). Outcome: two layers. (a)
  Measurement layer: share of between-shot variance in `closestDefDist` that is measurement error, and whether the
  open-versus-contested difference in vendor `shotQuality` and in make rate shifts when restricted to fully detected
  shots (n about 1,258). (b) Outcome layer: leave-one-game-out log-loss.
- Prior: attenuation of the distance signal by tracking error 5 to 20 percent; make-rate gap open versus plus about 8 to
  12 points (large, from basic basketball knowledge).
- Detectable: (a) yes, it is a variance decomposition of a continuous variable (r_min 0.074 at n = 1,433). (b) borderline:
  detectable gap is about 9.8 points, my prior is about that size.
- Main confound: shot type and location drive both distance and make rate; extrapolated shots are systematically closer
  (3.16 versus 4.55 ft), so dropping them removes layups and putbacks.
- Why judges care: methodology and open-source potential (a reusable, tested "tracking features with uncertainty" layer
  for every future user of this open dataset) and a result a coach can act on: how far to trust the vendor's contest
  labels.

**Q2. Does anything the defender does in the last second add information beyond where they are at release?**
- Measure: nearest-defender closing speed and distance change over the 0.5 to 1.0 s before release, plus ball height at
  release (all computable: 51 contiguous frames on 99.3 percent of shots, 93 percent of jump shots with both ends detected
  at least 80 percent of the window, n = 640 jump shots). Outcome: make, and vendor `shotQuality` as a continuous check;
  compare against a baseline of location, shot type, and release distance, leave-one-game-out.
- Prior: log-odds per SD of closing speed about 0.05 to 0.10 (OR 1.05 to 1.10), small and uncertain.
- Detectable: no, not if the prior is right (smallest detectable OR 1.16 to 1.21). So the honest deliverable is a bound
  ("effects larger than X are excluded"), not a headline effect. Note overlap with the draft topic (Section 0).
- Main confound: shot type (pull-up versus catch-and-shoot) sets both defender approach and make rate; the defender who
  is closing may be the one who was beaten.
- Why judges care: the coach's closeout question, with an honest equivalence result, is rarer than a headline; weaker on
  Originality if many entrants model defender distance.

**Q3. Which actions create shot quality, measured on the vendor score instead of makes?**
- Measure: for each shot, the preceding action label from the event tables joined by `touchId`/`chanceId` (pick-and-roll
  with coverage, drive with kickout, off-ball screen, handoff, closeout, transition, isolation, post), and outcome
  `shotQuality` minus a location-and-type baseline (continuous, sd 19.1 points), with make rate as a secondary check.
  Using a continuous outcome gives r_min 0.074 where the binary make gives only the OR 1.16 floor.
- Prior: a few points of quality (about 3 to 8 shotQuality points, d about 0.15 to 0.4) for catch-and-shoot threes after
  drive-kickout and off-ball screens versus isolations and pull-ups.
- Detectable: two groups of 150 shots can detect d = 0.32, groups of 100 d = 0.40, groups of 50 d = 0.56 (probe 10), so
  my prior of d 0.15 to 0.4 is detectable only for the largest action groups. Group sizes by action were not probed;
  the small families (posts 105 events, isolations 180, handoffs 417 over 10 games) will be too small.
- Main confound: circularity. The vendor score is itself built from distance, contest and shot type, and the action labels
  come from the same tracking, so "pick-and-roll creates open shots" can be near-tautological. Cluster by game and team.
- Why judges care: it speaks to the stated theme in coach language (what produces a good shot, not what a good shot is).

Also considered and set aside: league-wide shot-makers from aggregates (reliability limited, and 10-game leakage, Section
3.7); spacing and gravity from off-ball positions (only 65.5 percent of shots have all ten players detected, and the
missing ones are the far-from-ball players the measure needs); pick coverage versus points per pick from the 10 games
(1,520 pick events split over five coverage types and two roles; not probed for power, expected to be thin).

### 3.6 Framing
Judges will see many entries on the suggested theme: an expected-FG model (location, defender distance, shot type, a
gradient-boosted classifier), shot heatmaps and zone maps, a defender-distance chart, a dashboard. With a 1-minute video
and a 1000-word README, a typical entry spends its space on the model and the figure. What stands out:
- A measurement contribution: show the data's limits (coverage by distance from ball, extrapolation share at the release
  frame) and a method that respects them, packaged as something others can pip install.
- Honest quantification: state the smallest effect the data could detect and report the result against it, including a
  clean "not detectable" or "bounded to under X".
- Benchmark against the vendor's `shotQuality` rather than ignoring it; most entrants will either not notice it or use it
  as a feature.
- Two figures or tables only: choose a coverage-versus-result figure and a single results table. The video should
  carry one number a viewer remembers.
- Open-source: loader with orientation fix, detection flags, and tests; the data is excluded from the repo but must be
  re-fetchable by a stated command.

### 3.7 Traps
1. **Leakage by result-defined columns.** `assisted` is 100 percent made (320 of 320); `contestLevel == 'blocked'` and
   `blocked` are 0 percent made (51); `fouled` is outcome-adjacent (and-one made 32 of 143). Using any as a predictor of
   make is leakage.
2. **Aggregates versus the 10 games.** The 10 games are a strict subset of the season aggregates; a player's season
   total contains the shots you would score. Any train-on-aggregates, test-on-10-games design is contaminated.
3. **Vendor score as input and as target.** `shotQuality` may have been fit on these shots (unknown). It is not a
   held-out comparator, and using it as a feature to predict makes inherits its fit.
4. **In-sample fit reported as prediction.** n = 1,433; shots cluster by shooter (ICC up to 0.19 for distance, 0.23 for
   catch-and-shoot) and by game. Use leave-one-game-out, not random K-fold. Report the Brier or log-loss gain over the
   best naive baseline (location and shot type), not R^2 or AUC.
5. **Camera coverage mistaken for behaviour.** Extrapolated positions are smoother and farther from the ball (27.5
   percent detected beyond 48 ft). "Stands still", "floats", "low acceleration" off the ball are coverage artifacts.
   Per-player detection has its own repeatability (r 0.31).
6. **Orientation.** Tracking x is not attack-normalised (sign matches 49.6 percent). Forget the flip and distances to
   the hoop are wrong by tens of feet. Overtime periods exist (game 178442).
7. **Per-player rankings at 7.6 shots per player.** FG% ICC is zero. Any "best shot-creators" list from the 10 games is
   noise, and the player ids differ between games for 9 players (alias file).
8. **Forking paths.** Dozens of tables, zone and contest buckets, 20 event families: pre-register one primary
   question; correct or declare exploratory the rest.
9. **Wrong tracking file.** `data/raw/source/data/matches/*` tracking files are LFS pointers; reading them fails or, worse,
   silently reads nothing.
10. **Rules traps.** Using any data outside the provided set (including video or external player heights) risks
    disqualification; README limit of 1000 words and two figures or tables counts tables too; the repo must run out of
    the box without the data committed, so the data-fetch step has to be documented and tested.

## 4. Probe index
01 parse tracking; 02 structure and ranges; 03 gaps, ball flag, speed, smoothing; 04 detection pattern; 05 events and
shots; 06 players, teams, aggregates; 07 shot to tracking link; 08 contest and shotQuality; 09 reliability and ICC;
10 coverage and power; 11 pre-release window; 12 matchups and chance quality; 13 leakage columns and off-ball coverage.
Probes only: no outcome analysis was run beyond calibration and reproducibility of the vendor's own shotQuality field and
descriptive make rates by label.
