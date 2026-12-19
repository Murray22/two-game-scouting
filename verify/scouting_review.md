# Scouting data layer: adversarial review (builder commit 8cd756a; also reviewed d4c575d T6_direct and 76dd5c2 export)

Verdict: **ACCEPT WITH NOTES.** 273 field comparisons match, 1 differs (a diagnostic, not a served number). Own code:
`verify/scouting_review.py` (does not import `scripts/scouting.py`); raw output `verify/scouting_review_output.txt`.
Tracking frames are read from `data/raw/tracking/` (the `matches/*/..._tracking_data.jsonl.gz` files in the source tree are
LFS pointers). `outputs/` is gitignored, so the JSONs under review are local files regenerated from the code.

## Results per check

| Check | Result |
|---|---|
| 1. Three players per team (the three with most offensive possessions, 9 players) | 168 MATCH, 0 MISMATCH: offensive possessions, tracked T1-T6 x/n, drives n and by endType, picks as handler by bhrDefType, season T1-T6 x/n (own total-row/alias rule), and T6_direct x/n plus season T6_direct == T6 (18 of the 168) |
| 2. Orientation, 50 random shots | 50 of 50 within 3 ft under the builder's rule (median 0.000, max 1.35 ft); 22 of the 50 have leftHoop False. Alternatives fail: no rotation 28/50, always rotate 22/50, mirror 7/50. All 1,433 located shots: median 0.000, max 2.88 ft, none over 3 ft; 1,424 of 1,433 event x are negative (BRIEFING's figure; the other 9 were not examined) |
| 3. Usual spot, 2 offensive + 2 defenders per team (12 players) | frames, detected frames, median x/y, p25_x, p75_y and every zone count match; plus all-player frame totals per team and role (6). 0 mismatches. Frame logic is the builder's own definition, so this verifies the code, not the definition |
| 4. Zones | 3 hand-picked positions sensible (below); training points 30,552 and 14 regions match; my leave-one-out differs from the builder's by 7 points (finding 4) |
| 5. Determinism and tests | tests at 8cd756a: 26 passed (82 s); at HEAD 76dd5c2: 28 passed (69 s). Regenerating at HEAD gives outputs byte-identical to `outputs/` for all 3 teams (47 s). Regenerating at 8cd756a differs from the current outputs only by the added T6_direct keys. Broken gates in a scratch copy, each went red: orientation gate returns instead of exiting (test_orientation_gate_fails_on_bad_alignment); bare-float check disabled (test_g3_walker_fires_on_bare_float); G1 comparison disabled (test_g1_reports_tracked_above_season); `normalise` without the rotation (real-data run stops with "orientation gate failed", median 1.0 ft, 68 of 140 shots off by over 3 ft) |
| 6. Rates without n / season on defence | 0 bare floats, 0 x-without-n, 0 `season` keys in the defence subtree (2 mentions, both in `scope_note`). Findings 5 and 6 below |
| 7. T6 counts all picks | confirmed and flagged (finding 1) |

Zone labels: (-40.5, 0) under the basket gives `ra`; (-44, +22) gives `left corner three` (and (-44, -22) `right corner three`);
(-15, 0), about 2 ft past the arc, gives `middle three`; (-28, 0) `key`; (+30, 0) `backcourt`. The basket is at (-40.75, 0)
(fitted from `shot.distance`, residual 0.000). Region is a pure function of location (0 of 30,375 coordinates carry two labels).

## Findings, ranked

1. **T6 (JSON) counts all picks; the page needs direct picks.** Over the 9 players above: 212 picks as handler against 134
   with `direct == True` (DeWayne Russell 73 versus 52, Trae Bell-Haynes 50 versus 28). The d4c575d `T6_direct` field is correct (9 of 9 players match my
   count, same possession denominator). Residual: `T6_direct` season side is a copy of `T6` season by assumption (supported
   by the pooled 0.0971 versus 0.1017 in the spec-flaw note, not checked per player here), and the page must read `T6_direct`,
   never `T6`, for any displayed or shrunk handler rate. `T6` should be labelled "all picks" wherever it is shown.
2. **The ball-handlers' usual spot falls in `far`.** `far` is 5,490 training points spanning x -26.8 to 0.1 (everything past
   the arc up to half court). DeWayne Russell's median is (-13.83, 3.03) and 37% of his frames are `far`; Bell-Haynes 30%.
   `scripts/scouting_export.py` leaves `far` and `backcourt` unlabelled (`NOT_LABELLED`), so the page shows the main
   handlers' markers with no zone name unless it names `far` ("deep, top of the key"). Page decision, not a data error.
3. **`possession_sanity.within_tolerance` is False for all three teams, both sides** (offence gaps 22/795, 19/725, 18/800;
   defence 34/800, 36/745, 28/795, i.e. 2.3% to 4.8% against a 2% tolerance). It is reported, not gated, and explained by
   the lineup listing everyone on court at any point of a possession. Honest, but a "sanity" gate that is red on every
   output should say in the JSON that it is expected (it does in `definitions.possessions`); the page must not claim
   "5 players x possessions".
4. **Leave-one-out figure not reproduced exactly:** builder 3018/3056 (98.8%), mine 3025/3056 (99.0%); excluding all
   identical-coordinate points also gives 3025, excluding the whole game gives 756/764 (98.95%). Both are about 99%;
   the 7-point gap is most likely tie handling at the fifth neighbour (177 duplicate coordinates). It also measures how well
   boundaries are recovered, not tracking accuracy. Immaterial, but the "reproduces" claim holds to within 0.2 points only.
5. **`actions.isolations.by_outcome` can exceed `n`** (Keandre Cook: n 2, outcomes FGX, FGX3, TO = 3), since `bhrOutcomes`
   is a list per isolation. These are label counts, not isolation counts: no rate may divide them by n. Same shape for
   other `by_*` counters whose source column is a list; the page should not turn them into shares without saying so.
6. **71 tracked T-cells have n == 0** (x/0 is stored as `{x: 0, n: 0}`, correctly). The page needs a "0 tracked" state,
   never a percentage.
7. **Frame collisions are negligible but not all benign:** 65 frames in the 4 games (36 shown for Breogan) where chances
   overlap; in 8 the later chance has a different offence team, and its frames go to the earlier chance's role and rotation.
   Under 0.1% of frames; reported by the builder as `gates.frame_collisions`.
8. Hygiene: `outputs/` is gitignored while `explorer/public/data` copies are committed (76dd5c2): the copies are what a
   clean clone would see, so a clone-run check must regenerate and compare them (G2 covers `outputs/` only). I did not review
   `scouting_export.py` beyond reading it; it copies the JSONs byte for byte and stops if T6_direct is missing.

Nothing in `scripts/scouting.py`, `tests/test_scouting.py` or `outputs/` was modified by this review. Scratch copies live
under `~/.cache/basketball-scouting-review/`.
