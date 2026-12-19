# ACTION_QUALITY: which half-court actions come with a better shot, on the vendor's shot-quality score, beyond where and how the shot is taken?

Pre-registered 2026-10-09 by the orchestrator, before any analysis code exists. Drafted by a Sonnet agent from feasibility
probes p15 to p19 (commit `6ea3f27`), reviewed and committed by the orchestrator. The spec below is frozen. Results are appended
later as a dated "Result" section; a flaw found after the run goes in a "Spec flaw" note before any alternative is computed, and any
alternative is labelled post hoc.

## Why
The suggested basketball theme is Shot Quality ("what makes one shot better than another"). The blind review
(`fresh_eyes/review.md` 3.5 Q3) proposed asking what produces a good shot in coach language: the action before the shot (pick-and-roll,
drive and kick, off-ball screen, handoff, isolation, post, transition). The outcome is SkillCorner's own `shotQuality` (0 to 100,
continuous, SD 19 points) rather than make/miss, because a continuous score has far more power than the binary result (make/miss
floor OR about 1.16 at 1,433 shots; review 3.2). The honest framing is an adjusted association ("shots after X are scored Y points
better than shots after nothing, at the same location and shot type"), not a causal claim. A bound is an acceptable result.

## Disclosure of what has already been seen
- **The blind review** (`fresh_eyes/review.md`): marginal facts only. `shotQuality` mean 43.2 against FG 41.7%, correlation with make
  0.386, Brier 0.207 against 0.243 for the league rate; 17 public columns reproduce 49% of its variance, distance alone 23%, residual
  SD 13.6; shooter ICC of `shotQuality` 0.101 (inflated: 182 of 208 players appear in one game), of make 0.000. Marginal make rate
  606 of 1,459. Result-defined columns: `assisted` (320 of 320 made), `contestLevel == 'blocked'` (0 of 51 made), `fouled`.
- **RECOVERY_OUTCOME (verified)**: on 687 jump shots the vendor `shotQuality` rises +2.34 points per SD of late defender recovery and,
  read as a probability, is the best held-out predictor of makes (log loss 0.6386 against the constant rate 0.6473), while location
  covariates did not beat the constant rate on held-out games (BASE 0.6521). Nothing about action families.
- **Probes p15 to p19 (this stage)**: join rates, timing, label counts, group sizes, tracking coverage by label, and a marginal residual
  spread of `shotQuality`. What they showed: group sizes by family, game, shot type and two/three; shot-type composition of each family
  (for example 66 of 89 off-ball-screen shots are threes, 1 of 222 own-drive shots is a three); `shotQuality` R^2 and residual SD from
  the baseline below (R^2 0.316, residual SD 13.75 in the final sample; adding defender distance lifts the full-sample R^2 from 0.345
  to 0.439); game-level ICC of the baseline residual 0.0024. **Not seen**: `shotQuality`, make rate, or any outcome summarised by
  action family or label, in any form. The check "is a link more likely when the shot was made" was deliberately not run.
- **The draft** (probe p14, `fresh_eyes/comparison.md`): descriptive defender geometry; no action labels.
- **Design choices made after seeing counts, none after seeing an outcome by group**: (a) the first idea (own-creation
  isolation/post/drive against off-ball screen/drive-kick) was dropped because the two groups barely overlap in shot type (share of
  the first group in cells with at least 10 of the second: 0.633 and 0.474, p18); (b) closeouts were kept out of the labels after
  28.5% were seen to end after release (p16); (c) the 8 s window was chosen from label stability (p16); (d) group-size thresholds
  below were set after seeing counts.
- **PRIOR (a guess, drafted by the stage-1 agent and adopted by the orchestrator)**: ACT shots score about 0 to +4 points above NONE; per-family differences of 3 to 8 points
  are plausible for off-ball screens and drive-and-kick. At the planning MDE below (about 3.8 points) this is borderline for the
  primary and out of reach for most single families.

## Data
`data/raw/source/data/matches/*/*_dynamic_events.json` (tables `shots`, `touches`, `passes`, `picks`, `drives`, `handoffs`,
`off_ball_screens`, `isolations`, `posts`, `closeouts`, `chances`) for the 10 ACB games, and `data/raw/source/data/matches.json`.
Tracking is not needed (the p19 coverage table uses the p07 tracking cache, descriptive only). No other data.

## Shared definitions (reuse; the verifier rebuilds them from the text below)
`fresh_eyes/probes/aq_links.py` at `6ea3f27`: `build_chain`, `build_events`, `link_events`, `assign_labels`, `baseline_frame`,
`design_matrix`. The run may copy these into `scripts/action_quality.py` verbatim (probes are not a package) and cite the commit.

## Action label (exactly one per shot)
1. **Chain.** T0 = the shot's `touchId`. T-1 = the `touchId` of the completed pass (`complete` true) in the same `chanceId` whose
   `receiverId` is T0's player and whose `endFrame` is within 5 frames of T0's `startFrame` (smallest gap, then latest `startFrame`).
   No T-2. Shots with no `touchId` are `NO_TOUCH` and leave the sample. (T0 exists for 1,378 of 1,459 shots; T-1 for 1,243.)
2. **Events.** `picks` and `handoffs` and `off_ball_screens` at their `frame`; `drives`, `isolations`, `posts` at `startFrame`. An
   off-ball screen links through `touchId` (cutter's touch) and separately through `scrTouchId` (screener's touch). `closeouts` are
   excluded from labels.
3. **Link.** The event's touch is T0 or T-1, its `chanceId` equals the shot's (this removes 36 table rows whose `touchId` points into
   another chance: 29 drives, 2 isolations, 5 closeouts, p15), and its marked frame is before release: 0 < shot `startFrame` - ref
   <= 200 frames (8 s). No kept link has a marked frame at or after release (p16).
4. **Family.** pick = PNR; off-ball screen (either side) = OBS; handoff = HAND; isolation = ISO; post = POST; a drive on T-1 (the
   passer drove and passed to the shooter) = DRV_KICK; a drive on T0 (the shooter's own drive) = DRV_SELF.
5. **Precedence.** The label is the family of the linked event with the **latest marked frame**. Exact frame ties (20 shots in 1,459)
   go OBS, HAND, PNR, DRV_KICK, DRV_SELF, ISO, POST. A shot with a touch but no qualifying event is `NONE`.
6. **Never read by the label:** `outcome`, `assisted`, `fouled`, `blocked`, `contestLevel`, `contested`, `closestDefDist`, `direct`,
   any `*Outcomes`/`outcomes` list, `ledToShot`/`ledToTouch`, `endType`, `bhrAction`, closeout geometry, `shotQuality`. These are
   result-defined or defined by what followed the action (p19 (a)). Blocked and fouled shots stay in the sample.

## Sample
Counts at each step (expected values from p18; any difference of more than 2 at a step is a STOP):
1. All shots: 1,459.
2. `touchId` present (a chain exists): 1,378.
3. `shotQuality`, `location` and `complexShotType` non-null: 1,358 (the 26 missing shots lack all three together).
4. Half-court: the shot's chance has `transition` false: 1,159.
5. Not a second chance: chance `startType` not `FGORB` or `FTORB`: 1,060.

Groups in the final sample: **ACT** = PNR 370 + OBS 86 + DRV_KICK 61 + HAND 50 = 567; **NONE** = 181; **OTHER** = DRV_SELF 201 + ISO
56 + POST 55 = 312. NONE per game 10 to 29 (10 of 10 games at least 10). Thresholds fixed in advance: primary needs ACT >= 300
and NONE >= 100 and NONE >= 5 in at least 8 games; a family gets its own test only if n >= 50 in the sample (all seven do; HAND is
exactly 50); a coverage or overlay secondary needs both sides >= 50. **Positivity gate:** the share of ACT shots whose cell (collapsed
shot type x two/three) holds at least 10 NONE shots must be >= 0.70 (expected 0.764); below that, STOP and report.

## Measures
- Outcome: `shotQuality` (0 to 100).
- Baseline BASE (location and shot type only): `distance` (ft), `distance`^2, |angle| = atan2(|y|, x + 40.75) of the shot location off
  the hoop's forward axis (the hoop is at x = -40.75; `distance` equals the distance to it exactly for every shot, p18), `three`
  (0/1), and shot-type dummies from `complexShotType` collapsed as: catchAndShoot = CS; offMove = OFFMOVE; dribblePullUp = PULLUP;
  stepback and shakeAndRaise = SIDESTEP; layup = LAYUP (reference); floater = FLOATER; hook, postFadeaway, leaner, heave =
  POSTMISC; dunk, lob, tip = RIMOTHER. Numeric covariates standardised over the final sample.
- **Deliberately not in BASE:** `closestDefDist`, `contestLevel`, `contested` (the mechanism by which an action makes a shot open, and
  SkillCorner's model uses contest), `catchAndShoot` (the flag includes `releaseTime` <= 1.5 s, a consequence of the action),
  `releaseTime`, `dribblesBefore`, `shotClock`, `passerId`, and every result-defined column. Shot type is kept (as requested), so the
  estimate is the effect beyond how the shot was taken; where shot type is itself created by an action (a pass makes a catch-and-
  shoot) the primary understates the total effect. R1 below shows how much.
- ACT and OTHER indicators (NONE = reference).
- Fit: OLS by `numpy.linalg.lstsq`. Logistic (S4) by IRLS from zeros, stop at max |coefficient change| < 1e-10 or 100 iterations.

## Primary estimand and inference
- Model: `shotQuality` = BASE beta + gamma_ACT * ACT + gamma_OTHER * OTHER + error, on the final sample (expected n = 1,060).
- **Estimand: gamma_ACT, the adjusted mean `shotQuality` difference (points) between shots whose last marked action is a pick-and-roll,
  off-ball screen, handoff or drive-and-kick, and half-court shots with no marked action on the last two touches.** ACT is 65% pick-
  and-roll by count, so the primary is mostly a pick-and-roll contrast; S1 gives each family.
- Inference: game-clustered percentile bootstrap: resample the 10 games with replacement, 2,000 draws,
  `numpy.random.default_rng(20261009)`, refit (standardisation constants and shot-type levels held at full-sample values), percentile
  95% CI. SE = SD of the bootstrap gamma_ACT. MDE = 2.8 x SE, in points. A draw that cannot be fit is counted and reported; if more
  than 1% fail, STOP. Shooters sit inside games for 182 of 208 players, so the game bootstrap also covers most shooter clustering; no
  player-level claim is made (shooter ICC of make is 0).
- **Planning MDE (p18, approximate, before the run):** residual SD 13.75, design effect 1.33 (an upper bound from the game ICC 0.0024):
  3.79 points (d = 0.28). The realised MDE is the bootstrap one.
- **Detected:** the 95% CI for gamma_ACT excludes 0. Otherwise **not detected**, reported with the CI and the MDE; only the CI bounds
  exclude effects.

## Secondaries (reported, not gating; Benjamini-Hochberg at q = 0.05 across the tests below)
p-values: two-sided bootstrap p from the same game resamples (2 x the smaller tail share on either side of 0, floored at 1/2000).
- **S1 Per family (7 tests):** the primary model with one dummy per family (PNR, OBS, HAND, DRV_KICK, DRV_SELF, ISO, POST), NONE as
  reference; points and 95% CI each. Planning MDEs (p18): PNR 4.03, DRV_SELF 4.55, OBS 5.81, DRV_KICK 6.57, ISO 6.79, POST 6.83, HAND
  7.09. Estimates for families below their MDE are reported as such, never as "no effect".
- **S2 Transition (1 test, only if n >= 50 after the second-chance exclusion):** transition-chance shots (any label) against the
  half-court NONE shots, same BASE. (199 transition shots in the 1,358-shot sample, p18.)
- **S3 Through defender distance (1 test):** add `closestDefDist` (ft, at release) to BASE and refit. Estimand: D = gamma_ACT(BASE) -
  gamma_ACT(BASE + closestDefDist), in points, bootstrapped with the same draws. This is accounting, not causal mediation: "how much of the
  difference runs through how open the shooter is". Report the share D / gamma_ACT only if the primary is detected.
- **S4 Make/miss (1 test):** logistic `made` on BASE + ACT + OTHER; log-odds and OR for ACT. Purpose: do vendor differences show in real
  outcomes. Planning MDE (p18, unadjusted approximation): OR 1.75 (about 13.6 points of make rate), far above any plausible effect,
  so "not detected" says nothing about equality. Prior RECOVERY_OUTCOME evidence: location covariates do not beat the constant make
  rate out of sample.
- **S5 Pick-and-roll coverage (1 test):** among PNR-labelled shots, `bhrDefType` of the labelled pick, over (272) against all others
  (switch 48, under 46, ice 3, blitz 1). Categories below 50 are not tested separately.
- **S6 Closeout overlay (1 test):** add an indicator for a closeout on the shooter's own touch (T0), same chance, whose marked start frame is before release
  (0 < shot `startFrame` - closeout start <= 200), (332 shots by the p19 count; report the realised count) to the primary model;
  report its coefficient. The label is defender-side and geometric, so it is an overlay, not a family.

Robustness runs (reported with CI, outside the BH family): **R1** BASE without shot type (location only), to show how much of gamma_ACT is
shot type; **R2** shots with exactly one qualifying family (ACT 293, NONE 181, p19); **R3** common support only (cells with at least 10
ACT and 10 NONE shots); **R4** windows of 6 s and 10 s; **R5** T-2 included in the chain.

## Reading for each outcome
- **Detected, gamma > 0:** after holding location and shot type fixed, shots that follow a marked screen or kick are scored higher by
  the vendor than shots with no marked action. State the points with CI. If S3's D accounts for most of it, the gain is openness, as
  the vendor's model rewards it; say so. Do not call it causal or call the actions "creators" without that caveat.
- **Detected, gamma < 0:** marked actions are followed by lower-scored shots than ball-movement shots at the same spot (for example
  pull-ups off a pick against spot-up threes). Report with S1 to show which family drives it.
- **Not detected:** "no detectable difference in vendor shot quality between marked-action and no-action half-court shots beyond
  location and shot type in 10 games; differences outside [CI] are excluded." A pooled null does not rule out opposite-signed families;
  S1 and the MDEs say what each family could show.
- **S1:** a family is named in the paper only if its BH-adjusted test is rejected; others appear as estimates with MDE.
- **S4 not detected with S1 or primary detected:** expected given the MDE; the paper does not say the effect fails to show in outcomes.
- **S3, R1:** they describe where the difference sits (openness, shot type), not whether a coach can produce it.
- **Positivity gate or label-count STOP:** report and do not redesign.

## Known threats
- **Circularity.** `shotQuality` is SkillCorner's model of distance, contest and shot type on the same tracking; the action labels come
  from the same pipeline. Hence BASE excludes contest and defender distance (they would absorb the openness an action creates) and S3
  quantifies it. The vendor's inputs are undocumented, so it may also use features the actions drive (dribbles, touch time); the
  primary cannot rule that out. The vendor may have been fit on these shots (review 3.7).
- **Shot type is a mediator.** An action that produces a pass produces catch-and-shoot; adjusting for shot type removes that. R1.
- **Label ambiguity.** Of 956 labelled shots in the full 1,459, 523 (55%) have two or more families qualifying (433 one, 368 two, 155
  three or more); latest-frame precedence is a convention, not a fact about the play. R2 uses unambiguous shots; R4 varies the window.
- **NONE is not "no action".** It is "no marked event on the last two touches within 8 s": spot-up swings, chances started by a live-ball
  turnover (74 in the full NONE group) and others. The T-2 touch would label 83 of the 422 NONE shots in the full 1,459 (mostly
  pick-and-roll, p16); R5. The reference group is heterogeneous and the primary depends on it.
- **Label measurement.** Events are marked by a vendor model on the same tracking, with coverage that varies by family: shooter and
  nearest defender both detected at release is 1.000 (HAND), 0.968 (ISO), 0.943 (OBS), 0.906 (DRV_KICK), 0.896 (NONE), 0.895 (PNR),
  0.833 (DRV_SELF), 0.831 (POST) (p19). `off_ball_screens.touchId` is null on 462 of 1,103 rows (the cutter never touched the ball).
  Drives link to the wrong chance in 4.4% of rows (29 of 660); the chance check removes them but a drive whose touchId is plausible and
  wrong would stay.
- **Overlap and additivity.** Families differ strongly in shot type; OLS leans on additivity where cells are thin (ACT in cells with at
  least 10 NONE: 0.764). R3 and the positivity gate.
- **Selection.** Half-court, non-second-chance restriction; the `transition` flag may depend on timing the data dictionary does not
  describe; teams and shooters choose actions for context, with no shooter-skill control possible (ICC of make is 0).
- **Power.** MDE about 3.8 points for the primary, 4 to 7 for single families, 12 BH tests; the paper must lead with the interval.
- **Clusters.** 10 games: the percentile bootstrap may be too narrow (RECOVERY_OUTCOME: shot-level CI was narrower than the game CI).
- **Scale.** `shotQuality` is bounded 0 to 100 and heteroskedastic; OLS with a cluster bootstrap is used without transformation.
- **Prior sample reuse.** These 10 games are also the sample behind the review's marginals and RECOVERY_OUTCOME; the outcome by action
  has not been touched.

## Files
- `scripts/action_quality.py` (writes all stdout to `reports/action_quality_output.txt`; no other data, no tracking)
- `reports/action_quality.md` (Resolutions decided before results, sample chain at each step, group sizes, the positivity gate, primary
  with CI and MDE, S1 to S6 with BH, R1 to R5, reading, caveats)
- At most two figures, `figures/action_quality_forest.png` (S1 estimates with 95% CI and the primary, MDE band) and
  `figures/action_quality_through_distance.png` (S3: each family's difference with and without defender distance); no others.
- Scratch: `~/.cache/basketball-action_quality/` (TMPDIR under it; never /tmp)
- Blind verification: `verify/action_quality_blind.py`, `verify/action_quality_blind_raw.txt`, `verify/action_quality_blind_numbers.md`.
  The verifier rebuilds the label from the text above and may read `src/basketball_shot_trace/dataset.py` for table loading, not
  `aq_links.py`.
- Probes behind this scope: `fresh_eyes/probes/aq_links.py`, `p15` to `p19` (`_out.txt` each), commit `6ea3f27`.

## Result (verified), appended 2026-10-09
- Run: `1f70252` (`scripts/action_quality.py`, `reports/action_quality.md`, `reports/action_quality_output.txt`, the two specified
  figures). Blind verification: `a36a0f2` (numbers committed before opening the report), `9ee59a5` (comparison), `fad8f63` (skeptic
  checks). Match: every compared quantity (sample chain, group sizes, positivity, primary, S1 to S6 with BH decisions, R1 to R5) within
  tolerance, 0 mismatches; largest difference 0.01 (primary -1.2346, reported -1.24 by the run and -1.23 by the verifier; cause of the
  0.005 to 0.01 gap on four values not identified). Seed and resample construction were shared, so bootstrap agreement confirms the
  implementation, not an independent sampling of uncertainty.
- Run-time events (disclosed in the report): the first run stopped at R3 because the failure rule counted collinearity among BASE columns;
  the rule was changed to "a group coefficient is not identified" before any R3 number existed, earlier output byte-identical. The
  verifier needed one literal choice the spec did not state (a pass whose own touchId is T0 cannot be T-1); it gives the spec's 1,243.
  S6 realised count 329 (the spec's 332 omitted the 200-frame cap).
- Sample chain: 1,459, 1,378, 1,358, 1,159, **1,060**; ACT 567 (PNR 370, OBS 86, DRV_KICK 61, HAND 50), NONE 181, OTHER 312 (DRV_SELF
  201, ISO 56, POST 55); positivity 0.764.
- **Primary: gamma_ACT -1.24 points, 95% CI [-4.14, +1.65], SE 1.49, MDE 4.18; p 0.42; 0 of 2,000 draws failed. Not detected.**
- Secondaries (BH, 12 tests): only **S1 DRV_SELF (shooter's own drive) -9.14 [-12.13, -6.13]** is rejected (adjusted p 0.006). Other
  families PNR -2.07, OBS -0.63, HAND -1.48, DRV_KICK +1.48, ISO -2.71, POST -3.65 [-8.53, -0.14] (raw p 0.039, adjusted 0.156), none
  rejected. S2 transition +3.01 [+0.25, +5.70] (adjusted 0.156, no); S3 D -0.03 (no); S4 make/miss OR 0.887 [0.62, 1.28] (no); S5 PNR
  over vs other -0.99 (no); S6 closeout overlay -1.64 (no). R1 to R5: -2.20, +0.03, -2.04, -1.01 / -1.24, -0.56, every CI spans 0.
- Skeptic checks (post hoc, blind verifier): DRV_SELF -8.83 with defender distance added, -16.5 within layups and -11.6 within
  two-pointers, leave-one-game-out -10.3 to -8.0; in makes OR 0.605 [0.31, 1.06], not detected (MDE OR 2.4); dropping turnover-start
  NONE shots (5) moves the primary to -0.93; shot-level bootstrap CI for the primary is narrower than the game one ([-3.52, +0.95]) but
  wider for DRV_SELF; leave-one-game-out primary -2.12 to -0.19.
- Reading for the paper: at the same location and shot type, half-court shots after a marked pick-and-roll, off-ball screen, handoff or
  drive-and-kick are not scored detectably differently by the vendor's shot-quality model from half-court shots with no marked action;
  differences outside about -4.1 to +1.7 points are excluded in 10 games. The one family that stands out is the shooter's own drive:
  its shots score about 9 points lower than no-action shots of the same type and location (larger within layups), the gap is not
  explained by defender distance at release, and it is stable across games; whether it shows in makes cannot be told at this sample
  size. Caveats: NONE is a mixed reference group (70 of 181 are catch-and-shoot threes, so the DRV_SELF contrast is against that mix);
  the vendor's model and the labels come from the same tracking; association, not causation.
