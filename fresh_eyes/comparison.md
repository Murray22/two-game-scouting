# Comparison: blind review versus the existing draft

Date: 2026-10-09. The draft is `README.md` (commit d1d1fc3, dated 2026-09-16), `STATUS.md`, `docs/results_table.md`,
`figures/`, `src/basketball_shot_trace/`, `scripts/`, `tests/`. Review = `fresh_eyes/review.md`. Rules = `fresh_eyes/rules/`.
Numbers marked "p14" come from `fresh_eyes/probes/p14_draft_checks.py` (a probe; it reads the draft's own
`build_jumper_dataset` and writes nothing into the repo); "probe NN" are the earlier probes. Quotes are verbatim.

## 1. The question the draft asks

`README.md`: "# Before the Release: how much of a jump shot's contest arrives during the shooting motion". Operationally,
for 691 jump shots, the change in nearest-defender distance between a fixed lead (mostly 0.5 s) before release and the
release frame (`R = d_onset - d_release`), split into catch-and-shoot (372) and dribble-created (316).

- On the review's **answerable** list: yes. It is a shot-level, geometry-only question (review 3.4); n = 691 jump shots,
  and p14 confirms 691 / 372 / 316 / 3.
- Top three? It is **close to Q2** (defender closing in the last second before release) and uses Q1's idea (contest is
  measured at release only). It drops the part of Q2 that makes it matter: any outcome. The review's disclosure
  applies: Q2 overlapped the draft because `pyproject.toml` leaked its topic.
- It does not answer the suggested theme ("What makes one shot better than another?", rules page). `README.md` says so:
  "There is no outcome claim". Neither the vendor `shotQuality` (1,433 shots) nor make/miss appears anywhere in `src/`,
  `scripts/`, `tests/` or the README (grep). That is the largest relevance gap.

## 2. Claims versus data limits

| # | Draft claim (verbatim, `README.md` unless noted) | Limiting fact |
|---|---|---|
| 1 | "For jump shots, onset distance explains about two thirds of release-frame contest" | r = 0.83 at one chosen lead (p14). The same correlation is 0.993 at 0.08 s, 0.871 at 0.4 s, 0.673 at 0.8 s, 0.389 at 2.0 s (p14 check 2). "Two thirds" is where the lead was set, not a property of the shooting motion. |
| 2 | "In ten ACB games, the nearest defender often still closed across that interval." | No baseline. Closing of 2 ft or more over a 0.5 s window ending 1.5 s before release happens in 21.4% of dribble-created shots, against 21.6% in the final 0.5 s (p14 check 3). For dribble-created shots the "closing" is background movement. For catch-and-shoot it is real (77.4% in the last 0.5 s against 5.4% at 1.5 s). |
| 3 | "Dribble-created jumpers move from 5.2 to 4.1, for recovery 0.9 feet; 22% close by 2 feet or more." | Median R 0.93 ft is smaller than the root-sum-square `predError` of the four positions behind it (median 1.85 ft, a 90% bound). For 68.6% of dribble-created shots |R| is inside that bound (p14 check 5; `predError` per probe 02). Population medians survive, per-shot R does not. Also `docs/results_table.md` gives the same median onset as 5.1; the raw value is 5.15. |
| 4 | "Primary onset is 0.5 seconds before provider release." under a title about "the shooting motion"; "The fixed 0.5 s lead is within 0.1 s of ball-height onset in 18 of 30 sampled jumpers, earlier in 7, later in 4, and not computable in 1." | By the draft's own check, 40% of the sample misses onset by more than 0.1 s, and "onset" is a lead, not an event. The ball signal behind the check is weak: ball `isDetected` is 0 on every frame in all 10 games and ball `predError` averages 1.76 to 1.94 ft (probes 02, 03), while `src/basketball_shot_trace/shot_trace.py` treats a 0.05 ft step as signal ("`tolerance = 0.05`"). For C&S the lead precedes the touch in 3.8% of shots at 0.5 s and 36.9% at 0.8 s (p14 check 1), so the 0.8 s row is mostly a pass-in-flight measure. |
| 5 | "Release-frame nearest-defender distance matches provider `closestDefDist` (r 0.91; median absolute difference 0.0 ft)." | Presented as validation, but `closestDefDist` is the same tracking's nearest-opponent distance at `startFrame` (probe 07: exact in 1,347 of 1,433 shots). It shows the code reproduces the vendor's geometry, not that the geometry is right. |
| 6 | "python scripts/build.py # every number above + both figures into outputs/, ~30 s" | False. `r 0.91`, "0.905", "323 of 691", "250 of 326", "Spearman 0.69", "0.96", "18 of 30", and the 30-shot raw check appear in no script (grep of `scripts/ src/ tests/`). Only the headline table, categories and figures are generated. |
| 7 | Figure 1 caption: "The catch-and-shoot case is 13.1 feet at frame 120543, 0.5 seconds before release frame 120555, then 4.0 feet at release. The pull-up is 3.6 feet at frame 34268 and 3.6 at release frame 34280." | The draft's own trace gives 11.24 ft (not 13.1) at frame 120543 and 4.45 ft (not 3.6) at frame 34268 (p14 check 6). 13.1 is near the window peak of 13.28 at a different frame. The figure's dotted line at -0.5 s shows the data values, not the caption. |
| 8 | "the provider's label disagreeing with the 6 ft cut rather than a defender losing ground" | Asserted, not shown. The probes say distance and `contestLevel` have Spearman 0.50 and overlapping ranges (probe 08), so disagreement is expected; separating it from position error (1.8 ft scale) needs a test. |
| 9 | "the release label reads contested two times in three regardless of how the shot was created" | Game-block bootstrap (10 games): C&S 0.611 to 0.728, dribble 0.591 to 0.703 (p14 check 4). The two families are not distinguishable, but "regardless" is also not shown beyond two families and a hand-picked 6 ft cut. `contested` includes `blocked`, which is defined by the result (7 jumpers; 3 in the headline cell; p14 check 7, probe 13). |
| 10 | "A season-scale sample would test whether a player's or defender's category mix is stable within a season" | No season-scale tracking exists in this competition's data. The aggregates carry no defender distance and no trajectory (probe 06; rules page lists "shots, picks and drives" aggregates plus 10 games of tracking). The proposed test cannot be run on provided data. |
| 11 | "Point it at a different competition's SkillCorner export and it produces the same table." | Only ACB basketball exists in the data. Football exports have no `shotType`/`catchAndShoot`. Untested, so it overstates open-source reuse. |
| 12 | "The catch is correlated 0.905 with onset for catch-and-shoot shots, and space is lost between them, so it is not a separate section of this note." (Limits) | I cannot reproduce 0.905. The within-catch-and-shoot correlation of onset and release distance is 0.846 (p14). The sentence is also unintelligible to a reader. |

Verified true and worth saying: "No shooter or defender in ten games reaches the 20-jumper split-half threshold" (max 16
jumpers for one shooter, 0 shooters at 20, p14 check 8); the headline medians and shares (3.67 / 0.93 ft, 77.4% / 21.5%,
r 0.83) reproduce.

## 3. Method check

- **Held-out versus in-sample:** no model and no prediction, so nothing is overfitted, but "explains" is regression
  language with no held-out component. No outcome means no leakage risk from `assisted` or `blocked` as predictors; the
  `blocked` problem enters only through the `contested` label (row 9).
- **Naive baseline:** missing. The three that matter and were cheap (p14): the autocorrelation curve over lead (row 1);
  placebo windows ending earlier (row 2); a noise floor from `predError` (row 3).
- **Measurement confounds:** extrapolation is not addressed in the README. My check supports the draft: 94.3% of shots have
  all four endpoint positions detected and the median R is almost unchanged on that clean subset (C&S 3.72 versus 3.67,
  dribble 1.00 versus 0.93; p14 check 5). The draft should report this; it is its strongest robustness fact. Not measured
  by anyone: how often the nearest defender is a different player at onset and at release, so "recovery" may be a
  switch of nearest defender; and how much of R is shooter motion rather than defender motion.
- **Selection:** the families are the provider's `catchAndShoot` flag (release within 1.5 s of touch, or the shot type) and
  a list of dribble shot types. Splitting on a variable defined by the length of the interval being measured makes the
  family contrast partly definitional (C&S median release time 0.80 s; dribble 4.00 s, p14 check 1). Conditioning on
  onset >= 6 ft selects shots with distance to lose.
- **Multiple comparisons:** modest. All three leads are reported, and Wilson intervals are shown. A game-block bootstrap gives
  intervals close to Wilson's (C&S R >= 2 ft: 0.739 to 0.809 versus 72.9 to 81.4%; p14 check 4). No problem found here.
- **Tests:** `tests/test_smoke.py` asserts the headline numbers match the README. That guards against drift, not against
  the README being wrong in kind. The gate for rows 4, 5, 6 and 12 does not exist.

## 4. Missed opportunities

1. The vendor `shotQuality` (1,433 shots, roughly calibrated, probe 08) as an outcome: does R add anything beyond release
   distance, location and shot type, leave-one-game-out? On jump shots (n about 688) the smallest detectable |r| is about
   0.11 by the probe 10 formula, so it is testable. A bound is a result.
2. Review Q3 (which actions create shot quality): picks, drives, off-ball screens, closeouts are used only for a
   closeout join. Nothing is said about them.
3. Review Q1 (how much of contest is measurement): the data facts it needs are measured here and unused. Detection falls to
   27.5% beyond 48 ft of the ball, 12.2% of release frames have an extrapolated shooter or defender, ball z is never
   flagged detected (probes 02, 04, 07).
4. Season aggregates (38,029 shot attempts with contest-level buckets, probe 06) are never used to show the 10 games are
   representative of contest or shot-type mix.
5. The draft states the right limits (no player profiles) but never states the smallest effect the data could detect, which
   is what the review recommends as the honest frame.
6. The coach-facing reading is buried: for catch-and-shoot shots most of the defender's closing happens in the last second
   and a half before release (median 2.5 ft in the window ending 0.5 s before release, 0.0 ft in the window ending at 1.0 s;
   p14 check 3). That is a closeout finding a coach can use, and it is the one claim the data supports strongly.

## 5. Rules compliance (`fresh_eyes/rules/analytics_cup_2_0_official_page.txt`)

| Requirement | Status | Evidence |
|---|---|---|
| YouTube video, at most 1 minute, voiced by entrant | **FAIL (not made yet)** | `STATUS.md`: "Record a one-minute video." |
| Public GitHub repo | **FAIL (not made yet)** | `git remote -v` is empty; `STATUS.md`: "create GitHub remotes and push". |
| Open-source licence, `LICENSE.md` | PASS | MIT, "Copyright (c) 2026 Steve Murray". |
| README at most 1000 words | PASS, thin margin | 978 words as the file stands (919 without the code block); `STATUS.md` plans a rewritten opening. |
| At most two figures or tables in total in the README | UNCLEAR | Two figures embedded. The two results tables live in `docs/results_table.md`, linked as "Full numbers" and "Full table"; the README also quotes table cells. A strict reader counts them. |
| Reproduction instructions, works out of the box | UNCLEAR | `STATUS.md`: "Do not submit... until the README cap, output/figure identity check, and clean-room proof pass." Also `scripts/acquire_data.py` uses `hashlib.file_digest` (Python 3.11 and later) while `pyproject.toml` says `requires-python = ">=3.10"`; Python 3.10 fails at the first checksum. And row 6 above. |
| Reproducible without proprietary software | PASS | pandas, numpy, matplotlib. |
| Only the provided SkillCorner data | PASS | No external source in code; data fetched from the official repo. |
| Data not committed | PASS | `.gitignore` has `data/` and `outputs/`. |
| New work made for the Cup | PASS | First commit 2026-09-16, after the 9 Sep opening. |
| Deadline 18 Dec 2026; in-person attendance; one region | UNKNOWN | Not in the repo. STATUS lists registration items only as "push" and "video". |
| `STATUS.md` hygiene | Note | Open items: "Fable: rewrite the README opening", "Integrate the gallery and data product from Agy's staging folder". The second is scope creep against a 1000-word, 2-figure README. |

## 6. How judges will likely score it (my estimate, 1 to 5; unfinished items count against it)

| Criterion (20% each) | Estimate | Why |
|---|---|---|
| Relevance | 2.5 | Contest is a real coaching idea. But no link to shot quality, no outcome, and the closeouts table already reports touch-to-end distance (the draft says so). |
| Methodology | 2.5 | Geometry is clean and the reproduced headline numbers are right, with honest limits. No baseline or placebo, "onset" is a lead, caption error, unreproducible claims. |
| Originality | 3.5 | Reading contest as a trajectory is a fresh angle for this data. |
| Communication | 2 | Jargon (`d_onset`, `R`), a garbled Limits sentence, a future-work paragraph that cannot be done on the data, and the sharpest finding (C&S closeouts) not the lead. |
| Open-source potential | 2.5 | Small, tested package with a one-command build, but narrow, claims reuse it cannot show, a Python version bug, not yet public. |

## 7. The top three changes, by expected gain

1. **New analysis: tie it to shot quality.** Add the outcome layer the theme asks for: does R (and the C&S/dribble split) add
   to release distance, location and shot type for vendor `shotQuality` and make, leave-one-game-out, against the naive
   baseline, with the smallest detectable effect stated. Report a bound if it is null. Raises Relevance, Methodology and
   Originality. Risk: likely a small or null effect (review Q2 prior); the bound is still a result.
2. **New analysis: baselines and measurement controls, then restate the headline.** Add the placebo windows, the
   autocorrelation curve, the clean-subset and noise-floor checks, the nearest-defender switch rate, and a shooter-motion
   versus defender-motion split (p14 already gives the first four). Restate: catch-and-shoot closing is real and
   concentrated in the last 1.0 to 1.5 s; the dribble-created "closing" is not separable from movement noise. Raises
   Methodology and Communication, and protects the claim from the cheapest attack.
3. **Rewrite (plus small code fixes).** Lead with the C&S closeout result in coach terms; define "onset" as a fixed
   lead (or validate the ball-height onset with a gate); delete the claims in rows 10, 11 and 12 and the future-work paragraph; fix Figure 1's
   caption; make "every number above" true by moving each check into `scripts/` or removing it; fix `file_digest` or set
   Python 3.11; keep under 1000 words with at most two figures or tables; then finish the video, the public repo and the
   clean-room run. Raises Communication and Open-source, and clears the two FAIL rows.
