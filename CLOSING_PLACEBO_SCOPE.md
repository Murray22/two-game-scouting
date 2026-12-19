# CLOSING_PLACEBO: is the defender's closing in the final half second more than earlier movement?

Pre-registered 2026-10-09 by the orchestrator, before any code for this test exists. The spec below is frozen. Results
are appended later as a dated "Result" section; a flaw found after the run goes in a "Spec flaw" note before any
alternative is computed, and any alternative is labelled post hoc.

## Why
The draft reports that the nearest defender "often still closed" in the 0.5 s before release (catch-and-shoot median
recovery 3.7 ft, 77% close by 2 ft or more; dribble-created 0.9 ft, 22%). It has no baseline: closing of the same size
could happen in any half second. The fresh-eyes comparison proposed a placebo window. This test gives formal, game-
clustered inference on whether closing in the final window exceeds closing in an earlier window of the same length.

## Disclosure of what has already been seen
This test was designed AFTER fresh-eyes probe p14 described the pattern (0.5 s windows ending L s before release, with
slightly different window arithmetic than below): catch-and-shoot median closing 3.67 ft (share >= 2 ft 0.774) ending at
release vs -1.45 ft (0.054) ending 1.5 s before; dribble-created 0.93 ft (0.216) vs 0.47 ft (0.214). Also seen: 94.3%
of shots have shooter and nearest defender detected at the 0.5 s lead and release frames. Its value is formal inference
and blind verification of a pattern already seen, not discovery. The paper must say so.

## Data
`data/raw/source/data/matches/*/*_dynamic_events.json`, `data/raw/source/data/matches.json`,
`data/raw/tracking/*_tracking_data.jsonl.gz` (10 ACB games, 25 Hz). No other data.

## Shared definitions (reuse, do not re-implement)
- `src/basketball_shot_trace/dataset.py`: `build_jumper_dataset`, `family_of`, `frames_for_game`, `event_bundle`,
  `list_games`.
- `src/basketball_shot_trace/shot_trace.py`: `build_trace`, `player_positions`, `PRE_FRAMES` (50), `FRAMES_PER_SECOND`.
The trace `distance_trace` has 51 samples, index 50 = release frame (`startFrame`), index 50 - k = k frames before.
It uses the nearest player in the chance's `defPlayerIds`, at each frame separately, extrapolated positions included.

## Sample
1. `build_jumper_dataset` (expected 691 jump shots).
2. Keep `family` in {catch-and-shoot, dribble-created} (expected 372 + 316).
3. Keep shots where `distance_trace` is non-null at indices 0, 12, 38 and 50.
Report counts at each step, per family.

## Measures
- Window closing W(k) = distance_trace[50 - k - 12] - distance_trace[50 - k], in feet: the fall in nearest-defender
  distance over a 12-frame (0.48 s) window ending k frames before release. Positive = defender closing.
- Final window: W(0) = d[38] - d[50]. Primary placebo: W(38) = d[0] - d[12] (window ending 1.52 s before release).
- Per shot: D = W(0) - W(38).

## Primary estimands and inference (two co-primaries, one per family)
- For each family f: mean of D over the family's shots, in feet.
- Inference: game-clustered percentile bootstrap: resample the 10 games with replacement, 2,000 draws,
  `numpy.random.default_rng(20261009)`, draw all game indices for both families in one call per draw (the same game
  resample is used for every statistic in a draw), recompute each family's mean D over the pooled shots of the
  resampled games. SE = SD of the bootstrap distribution. MDE = 2.8 x SE.
- Multiplicity: Bonferroni across the two co-primaries. **Detected** for family f: the 97.5% percentile CI (1.25th to
  98.75th) excludes 0. Also report the 95% CI. Otherwise **not detected**, with the MDE.
- Also report: the leave-one-game-out range (min, max) of each family's mean D.

## Secondaries (reported, not gating; Benjamini-Hochberg at q = 0.05 across S1 to S5)
p-values: two-sided bootstrap p from the same draws (2 x the smaller tail share on either side of 0, floored at 1/2000).
- S1 Share form, per family: share(W(0) >= 2 ft) - share(W(38) >= 2 ft).
- S2 Nearer placebo, per family: mean of W(0) - W(25), where W(25) = d[13] - d[25]. Shots needing indices 13 and 25
  non-null; report the count.
- S3 Detected-only, per family: primary D on shots where, at each of frames release-50, release-38, release-12 and
  release (indices 0, 12, 38, 50), the shooter and the nearest defender at that frame (nearest among the chance's
  `defPlayerIds`, as in `build_trace`) both have `isDetected` == 1 in the raw tracking.
- S4 Same defender, per family: fix the defender as the nearest at release (index 50); compute that defender's distance
  to the shooter at indices 0, 12, 38, 50 (null if either is missing at a frame); D_same = W_same(0) - W_same(38).
- S5 Family contrast: mean D (catch-and-shoot) - mean D (dribble-created).
S1 to S4 contribute two tests each (one per family) and S5 one: nine tests in the BH family.

## Reading for each outcome
- Catch-and-shoot detected (D > 0): defenders' closing on catch-and-shoot jumpers is concentrated in the final half
  second relative to 1.5 s earlier. Note that for catch-and-shoot the placebo window usually precedes the catch (median
  release time 0.80 s), so it compares against earlier play, not against "no closeout".
- Dribble-created not detected: dribble-created "closing" is not separable from earlier movement; give the CI as the
  bound. The draft's dribble-created recovery claim is then dropped or restated as a bound.
- Dribble-created detected: there is real closing during the dribble-created shooting motion; restate with the CI.
- S3 or S4 disagreeing in sign or detection with the primary: **alignment-dependent** (measurement or defender switching
  drives it); report as unresolved.

## Known threats
- Only 10 game clusters: the bootstrap CI may be too narrow; the leave-one-game-out range is the check.
- Nearest-defender identity can switch between frames (S4).
- Extrapolated positions and position error of about 1.8 ft (S3).
- The pattern was seen before pre-registration (disclosed above).
- The placebo window is not a null for catch-and-shoot (see Reading).

## Files
- `scripts/closing_placebo.py` (writes all stdout to `reports/closing_placebo_output.txt`)
- `reports/closing_placebo.md` (Resolutions, sample chain, primaries with CIs and MDE, secondaries with BH, reading,
  caveats)
- Scratch: `~/.cache/basketball-closing_placebo/`
- Blind verification: `verify/closing_placebo_blind.py`, `verify/closing_placebo_blind_raw.txt`,
  `verify/closing_placebo_blind_numbers.md`

## Spec flaw (noted 2026-10-09, after the run and blind verification)
The reading table covers S3/S4 disagreeing with the primary but not S2 (the nearer placebo). For dribble-created
shots the pre-registered S2 disagrees with the primary, so the spec gives no reading for that case. The reading below
labels anything it adds beyond the pre-registered primary as post hoc.

## Result (verified), appended 2026-10-09
- Run: `f02f214` (`scripts/closing_placebo.py`, `reports/closing_placebo.md`, `reports/closing_placebo_output.txt`).
  Blind verification: `70dfc99` (numbers committed before opening the report), `4840c19` (comparison), `f694a22`
  (skeptic checks). Match: sample chain, both primaries (n, mean D, SE, MDE, both CIs, leave-one-game-out range,
  verdict), W components, S1, S2, S3, S5 and BH decisions all match to 4 decimals. **S4 matched only after the
  verifier fixed an indexing bug in its own script after reading the report** (first blind values 8.48 / 1.23; corrected
  4.05 / 0.06 = run). The fix is a one-index change and is disclosed in `verify/closing_placebo_blind_numbers.md`, but S4
  is therefore NOT blind-verified. It is a secondary.
- Sample chain: 691 jumpers; 688 in the two families; 684 with the four trace indices non-null (371 catch-and-shoot,
  313 dribble-created).
- **Primary, catch-and-shoot: mean D +4.80 ft, 97.5% CI [+4.54, +5.11], SE 0.128, MDE 0.36; leave-one-game-out
  [+4.69, +4.86]. Detected.** (Final window +3.51 ft vs window ending 1.52 s earlier -1.29 ft; share closing 2 ft or more
  0.774 vs 0.054.)
- **Primary, dribble-created: mean D +0.19 ft, 97.5% CI [-0.15, +0.49], SE 0.144, MDE 0.40; leave-one-game-out
  [+0.13, +0.30]. Not detected.** (Final window +0.93 ft vs earlier +0.74 ft; share 0.214 in both.)
- Secondaries (BH, 9 tests; 6 rejected): S1 share difference C&S +0.72 (reject), dribble 0.00 (no); S2 nearer placebo
  (window ending 1.0 s before) C&S +3.48 (reject), **dribble +0.78 [+0.50, +1.07] (reject)**; S3 detected-only C&S +4.88
  (reject), dribble +0.22 (no); S4 same defender C&S +4.05 (reject), dribble +0.06 (no; not blind-verified); S5 family
  contrast +4.61 (reject).
- Skeptic checks (post hoc, blind verifier): dribble-created D against placebos ending 0.52 / 1.0 / 1.52 s before release:
  +1.17 / +0.78 / +0.19 ft (first two exclude 0); 8-frame windows: dribble D +0.28, 95% CI [+0.07, +0.47] (excludes 0);
  dribble subtypes: pull-up n=273 +0.14, stepback n=30 +1.17 (excludes 0), shake-and-raise n=10 -1.48; who moves:
  catch-and-shoot defender motion is 3.9 of the 4.8 ft, dribble-created defender closes about 1.7 ft while the shooter
  separates about 0.9 ft in both windows; game-clustered CIs are no wider than shot-level ones.
- Reading for the paper:
  - Catch-and-shoot: solid. Defenders close about 4.8 ft more in the last half second than in the half second ending
    1.5 s earlier, mostly by defender movement (3.9 ft) rather than shooter drift, and not from nearest-defender
    switching (4.1 ft with the defender held fixed). The pattern was seen before pre-registration; say so.
  - Dribble-created: **unresolved (window-dependent)**. The pre-registered primary is not detected (at most about 0.5 ft
    more closing than 1.5 s earlier), but the pre-registered nearer placebo (S2) and two post hoc controls detect a
    small excess (about 0.3 to 1.2 ft). The draft's dribble-created "recovery 0.9 ft" must not be presented as closing
    caused by the shooting motion; the honest statement is that any dribble-created late closing is small (about 1 ft
    or less) and its size depends on the comparison window. The stepback signal (n=30) is post hoc and too small to report
    as a finding.
