# Review of stage L1 (layers data), commits 4a82095 and 96f1155

Reviewer: fresh agent, not the builder. Own code: `verify/layers_review.py` (does not import `scripts/layers.py`, `replay_pack.py` or `scouting.py`);
every number below is in `verify/layers_review_output.txt` (the script's output, plus the shell runs of checks 6 and 7).
Method: raw events, `game_data`, aliases and aggregates under `data/raw/source/data/`, raw tracking under `data/raw/tracking/`, compared with
`outputs/layers_<team>.json` and `outputs/replay/`. The orientation rule is the one documented in `scouting.py`'s definitions (tracking kept when the
possession's `leftHoop`, else rotated 180 degrees); it was re-checked against the shots first.

## Verdict: REJECT (narrow)

The counts, the gates the builder wrote, the replay and the `scouting.py` byte-identity are right. But two layers carry silent position errors and the
assist link is wrong in two cases, and no test in the suite can see any of them (all 145 tests pass on the defective data). The fix is small; items 1 to 3
need a re-run of `layers.py` and a short re-review before L2 reads `layers_<team>.json`. Items 4 to 6 are instructions for L2.

## Ranked findings

**1. P1: pick locations have the wrong y sign in half the possessions (provider quirk the builder did not detect).**
In possessions with `leftHoop` True the pick `location` is the mirror image in y of where the tracked ballhandler and screener stand; with `leftHoop` False it is right.
Distance from the pick's location to the tracked handler/screener midpoint at the pick frame, in the page frame:

| team | leftHoop True: as shipped / y negated | leftHoop False: as shipped / y negated | picks wrong in the json |
|---|---|---|---|
| Dreamland | 12.6 ft / 2.8 ft (66 of 80 over 6 ft vs 0) | 3.2 / 13.8 | 66 of 147 |
| Breogan | 11.7 / 3.0 (68 of 79 vs 0) | 3.3 / 12.8 | 68 of 156 |
| Zaragoza | 14.8 / 3.0 (65 of 72 vs 0) | 3.1 / 14.4 | 65 of 134 |

The provider's `region` label agrees with its own (mirrored) location in every row (79 of 79 True, 61 of 61 False), so the labels are mirrored too. Shots, drives and passes
match tracking to 0.00 ft in both groups (127, 140, 140 shots; 206 drive starts and ends; 1,390 passes), so the frame rule is not at fault. Same defect in the tables L1 does not
build: handoffs (True 19.9 ft vs 0.1 negated) and off_ball_screens (21.7 vs 4.4); isolations, posts, closeouts, turnovers and rebounds are fine (0.0 ft).
Effect: the pick map would draw about 45 percent of every team's picks on the wrong side of the floor, and the left/right of a pick contradicts the replay beside it.
Fix: in `layers.py` set a pick's page-frame location to `(x, -y)` when its possession's `leftHoop` is True (and say so in `DEFINITIONS`). Gate with its test: on real data, the median
distance from pick location to the tracked handler/screener midpoint is under 6 ft within each `leftHoop` group (it becomes 2.8 to 3.3 ft), plus a synthetic case with a mirrored pick that must fail.

**2. P1: 7 pass receivers are placed on the wrong end of the court (builder bug).**
`place_receiver` rotates with the possession's `leftHoop`. For 12 passes the passing team is not the possession's offence team (Dreamland 7, Breogan 3, Zaragoza 2: a jump ball, a
pass after a change of possession, an inbound across the boundary), so the possession's direction is the other team's. Their `passerLoc` equals the tracked passer rotated the *other* way to 0.0 ft in all 12,
and over all 1,390 passes with a tracked passer the event `passerLoc` matches the tracking to 3 ft or better in every case when the passing team's own direction is used (12 misses with the possession's). Of the 12, 7 have a `recv`;
all 7 are mirrored through the centre (for example `pass-188630-4-447`: passer [32.0, -3.1], recv [-32.0, 3.1], a 64 ft arrow; `pass-114234-2-167` and `-2-117`: 85 ft arrows). They are Dreamland 4, Breogan 2, Zaragoza 1.
The builder's gate cannot see this: it compares the tracked receiver *at the endFrame* with the event's `receiverLoc`, which the data dictionary defines as the receiver's position *at release*
(the median 1.6 to 2.2 ft is how far a receiver moves during a pass; at the release frame the median is 0.00 ft, n 490). Fix: `left = possession.leftHoop if pass.offTeamId == possession.offTeamId else not possession.leftHoop`;
change the gate to compare the tracked receiver at `startFrame` with `receiverLoc` (max under 3 ft, none over), which the 7 would have failed.

**3. P1/P2: the assist link is wrong in 2 shots and incomplete in 7 (and "assist" over-counts).**
Over the 236 shots with `assistOpp` or `assisted` in the three teams I compared the builder's rule A (assistOpp pass, same possession, receiver == shooter, latest before the shot) with
B (assistOpp pass whose passer == the shot's `passerId`) and C (any pass, passer == shot `passerId` and receiver == shooter):
- A and C agree on 228 shots, A and B on 233. **They differ on 10 shots, A against C on 8, A against B on 3** (`shot-114234-2-38` is in both; the list is in the output file).
- `shot-114234-2-38` (Zaragoza, made): A links `pass-114234-2-123`, a self-pass by the shooter 23482 (passer == receiver, 8 frames, ball moved 1.3 ft). The real assist is `pass-114234-2-122`, 59206 to 23482, ending 0.8 s before the shot; the shot row names passer 59206 and the touches table puts `AST` on the shooter's own touch around the self-pass.
  Rule A is wrong here: the assist is credited to the shooter, the passer 59206 loses it, and the arrow has length zero. Rule C is right; B finds nothing because 122 has `assistOpp` False.
- `shot-191313-2-61` (Zaragoza, missed): A links self-pass `pass-191313-2-201`. Here the shot row itself names the shooter (59204) as passer, so C also lands on the self-pass; the real passer is 31739 (`pass-191313-2-200`, 2 s before). Neither of the builder's two rules is right; "latest non-self pass received by the shooter" is.
- 7 provider-assisted made shots are not linked at all (Dreamland 2, Breogan 1, Zaragoza 4: `shot-114086-2-58`, `-3-73`, `shot-114234-4-125`, `-2-52`, `-3-93`, `-3-101`, `-4-140`): `assisted` True but `assistOpp` False because the shooter held the ball 2.5 to 3.8 s (the flag needs under 3 s). The passer's touch carries `AST` in all 7, rule C finds the pass in all 7. The builder only links shots with `assistOpp`.
- `shot-114234-2-53` and `shot-114234-3-84` (assisted True, a put-back after a rebound): rule A and C correctly leave them unlinked; rule B wrongly links an earlier pass that set up a *missed* shot 24.9 and 95.5 s before. So B is the wrong rule for them, and for any rule a time cap is needed.
- Rule E (latest pass with receiver == shooter and passer != shooter, at most 125 frames (5 s) before the shot; if the shot names another passer, only that passer's passes) agrees with the builder on 227 of 236 shots and changes the other 9: the 2 self-pass links, and links the 7 above. It links nothing for the two put-backs.
- Label: the builder's `assist` is "linked and made" = Dreamland 24, Breogan 32, Zaragoza 39. The provider's `assisted` flag on those same made shots is 18, 31, 34; the provider's assisted made shots are 22, 34, 43. So 6, 1 and 5 of the builder's "assists" are not assists by the provider's flag (a made shot within 3 s of a reception, but with more than one dribble), and 4, 3 and 9 provider assists have no arrow. The plan's definition ("assistOpp and made") is what was built, but the page must not call that an assist.
- Self-pass count `selfPass` is right (27: Dreamland 9, Breogan 6, Zaragoza 12). The link must not land on one.
Fix: link with rule E, set `assist` from the provider's `assisted` (made) and keep a separate flag for "scored off a pass" if wanted; test the 2-38 and 191313-2-61 cases, the 7 unlinked cases, and the two put-backs. Counts stay at the pre-check's 66, 74, 80 assist opportunities.

**4. P2: the 27 passes with passer == receiver should not be drawn or counted as passes.**
In the provider data they are not passes: all 27 are `complete` True, none a turnover, 24 have distance 0.0 and `passerLoc` == `receiverLoc`, 3 have no location. 6 are flagged `inbounds`, 3 have `inbounds` null, 18 are ordinary. Median duration 22 frames (other passes 8). In 23 of 27 the same player's touch ends at the release and in 26 a touch of his starts at the reception: one possession of the ball by one player has been cut in two (a bobble, a tap, a dribble pick-up, an inbounder regaining the ball).
The ball moves a median 2.6 ft between start and end (21 with a ball position), and the page arrow (event `passerLoc` to the tracked receiver at the end frame) is 0.0 to 12.7 ft for 19 of 21, 57.7 ft for `pass-191313-3-306` (128 frames) and 64.3 ft for `pass-188630-4-447` (item 2's rotation, not a self-pass effect). Only 2 sit on an assist link, the two in item 3.
Answer: yes, skip them. Draw no arrow, leave them out of the pass chip's count (Dreamland 514, Breogan 400, Zaragoza 476 non-self; the JSON keeps them with `selfPass`), and say so in the chip's tooltip.

**5. P3: dead-air receivers.** The 34 `frame_not_in_tracking` receivers (Dreamland 8, Breogan 18, Zaragoza 8) are not all dead ball: the game clock is running at 22 of the 34 end frames and 10 are inbounds. The nearest tracked frame is 2 to 70 frames away (median 26), so the receiver could be placed from it (optional; it would raise placed receivers by 34). The reason counts match the builder's exactly for all three teams: no_end_frame 9, 7, 7 (all incomplete, no receiver); no_receiver_id 16, 14, 9 (all turnovers: `receiverId` null, `toReceiverId` is the intercepting *defender* per the data dictionary, so correctly not used); frame_not_in_tracking 8, 18, 8; `receiver_not_in_frame` none.

**6. P3: two provider events fall outside their possession's clip.** 2 of 3,091 events in the 12 possession tables lie outside their clip, both `off_ball_screens` rows (`off_ball_screen-188630-3-87` frame 81615 for a possession at 89877; `off_ball_screen-114234-4-110`), about 8,000 frames away. L1 does not use the table; if the off-ball-screen layer is ever built it needs a frame check.

## What was checked and held

| Check | Result |
|---|---|
| 1. Orientation, all located shots | rule median 0.00 ft, max 2.29 / 2.88 / 1.33 ft (Dreamland 127, Breogan 140, Zaragoza 140), 0 over 3 ft; alternatives put 59 to 133 shots over 3 ft (no rotation 68, 68, 69; always rotate 59, 72, 71; mirror 118, 129, 133) |
| 1. Two players, Dreamland 15347 (19 shots, top) and 35402 (55 passes, top) | every layer count equal (shots 19/11, drives 18/10, passes 42/55, picks 22/13, screens 1/6), id sets equal, located counts equal, 113 and 100 possession-log chances equal with per-chance event lists identical, season zones x/n equal; 5 random events per layer per player equal raw (locations, outcome, three, clock, endType class, cover); shot location equals the tracked shooter at release in the page frame to 0.00 ft; all 878 Dreamland events' loc/end equal the raw event fields |
| Dreamland team | id sets for shots 130, drives 78, passes 523, picks 147, chances 184 equal raw; points from events 75 and 69 equal the published finals |
| 2. 20 random passes, receiver from tracking at the endFrame | 20 of 20 equal the json to 0.01 ft; all 490 placed Dreamland receivers equal (367 Breogan, 464 Zaragoza) and all are on the passer's own side of the tracking |
| 5. Replay, 3 random clips (`possession-188630-2-57`, `possession-191313-2-57`, `possession-114086-3-76`) | frame indices inside [f0, f1], step 3 frames, clock inside the possession's, period correct; 84, 202, 217 frames all five a side with 10 coordinates; decoded positions equal raw tracking to 0.050 ft (0.1 ft packing); offence players all present; shooter rotated with `leftHoop` lands within 0.2 ft of the shot |
| 5. All clips | 613 clips = 613 possessions in the four games; f0/f1 equal my recomputation (last event + 38 frames) for all 613; fewest packed frames in a clip 13 (gate 8); 106,793 packed frames, none not five a side or missing a coordinate; lineups equal the raw players in the 3 decoded clips |
| 5. G7 independent, game 188630 | 143 possessions, points from made shots and free throws equal `ptsScored` in 143, no orphan event; score 91-69 equals the published; clip `pts` equal my offence-side points |
| 6. Tests | `test_layers.py` 61 passed; whole suite 145 passed (205.9 s); three gates broken in a scratch copy, each red (G7, on-court, receiver rotation; the last also on real data) |
| 7. `scouting.py` | `git diff 8a1ac1f HEAD -- scripts/scouting.py src` empty; regenerated from a pre-L1 worktree and from HEAD: byte-identical for 1322, 1328, 1331, and equal to `outputs/` |
| Size | `explorer/public/data` equals `outputs/` for the layers files (cmp); 10.1 MiB, far under 60 MB |

## Instructions for L2 (after the fixes in items 1 to 3 land and a short re-review)

1. Read `layers_<team>.json` only from a build whose review covers items 1 to 3; check `git log` for the L1 fix commit before starting.
2. Pass chip count: events with `selfPass` False; draw an arrow only when `loc` and `recv` are both non-null and `selfPass` is False. Count per player and filter, and write the excluded number in the tooltip ("27 self-passes and 34 without a tracked receiver hidden" with the real counts for the selection). The "drawn equals JSON" check must use the same filter.
3. Shot chart: the "assisted" ring comes from `assisted` (the provider's flag) and the passer's name from `passer`, never from the linked pass. The assist highlight on the pass layer uses `assist` and `shot` as fixed in item 3, and the chip says "assists" only for provider-assisted made shots; say "scored off a pass" for any other label. Do not describe `assistOpp` alone as an assist.
4. Picks: draw `loc` as exported after the fix; do not show the provider's `region` text for picks (it is mirrored with the location in leftHoop-True possessions); symbol by `handlerCover` / `screenerCover`, handler versus screener from `players[id].picks` and `.screens` (a pick is on the map for both).
5. Located counts: 3 Dreamland, 3 Breogan, 2 Zaragoza shots have no location (counted, not drawn) and 5, 18, 4 passes have no `loc`; the chip must show the count and the tooltip the "not located" number so nothing is silently dropped. Chances with no packed frames (Zaragoza 2) still open their possession clip.
6. Replay: rotate with `leftHoop` of the clip as `scouting.normalise` does; the clip's `leftHoop` is the possession's, which is right for a player of either team in that possession's frames (the whole frame is rotated, so the 12 mixed-team passes replay correctly; only the pass `recv` from the json is affected by item 2). Show the "ball predicted, not detected" note, and use bit 10 of the mask if the ball is drawn differently when seen.
7. Half-court filter: `transition` False on the event's chance (also carried on the chance rows). Possession log rows: `chances` newest first from `players[id].chances`; a row with `frames` 0 opens the possession clip.

## Found, not fixed (by this review)

Nothing was edited in `scripts/`, `tests/` or the exported data; `verify/layers_review.py` and the two output files are the only additions. The off-ball-screen frame errors (item 6) and the choice between recovering the 34 dead-air receivers (item 5) are left to the builder and Steve.

---

# Re-review after the fixes (commits 503f897 and e404297)

Own code: `verify/layers_review.py --re-review` (output `verify/layers_rereview_output.txt`); it does not import the builder's code. The original sections of the review above stand as the record of the first pass.

## Verdict: ACCEPT WITH NOTES

All three P1 findings and the self-pass finding are fixed and verified against raw data; 1,450 comparisons, 0 mismatches. L2 may start.

| Check | Result |
|---|---|
| 1. Picks | json `loc` equals my rule ((x, -y) when the possession's leftHoop is True) for all 437 picks of the three teams. Distance to the tracked handler/screener midpoint, per team and direction (6 groups): median 2.78 to 3.30 ft (all 437: 3.02), 97 to 100 percent within 6 ft; the mirrored frame gives 11.7 to 14.8 ft. |
| 1. Handoffs, off-ball screens (not in the json) | by the same rule: midpoint median 2.18 ft (n 122) and 2.20 ft (n 320), mirrored 19.6 and 19.3 ft; worst group median 2.41 ft. |
| 2. Mixed-team passes | all 1,417 passes: json `recv` equals my own-team-direction placement (or both unplaced) in 1,417; the 7 mirrored receivers are now on the passer's side (for example `pass-188630-4-447` recv [31.99, -3.12], `pass-114234-2-167` [39.47, -4.15]); tracked receiver at release vs `receiverLoc`: 0 of 1,317 over 3 ft. Placed receivers unchanged: 490, 367, 464. |
| 3. Assists | my rule (latest completed non-self pass received by the shooter, same team and possession, 0 to 125 frames before the shot; the named passer only if it is not the shooter; one pass one shot) gives 0 disagreements with the json in all three teams (68, 75, 84 linked; 227 in all, before 220). The two earlier wrong links are fixed (`shot-114234-2-38` -> `pass-114234-2-122`, `shot-191313-2-61` -> `pass-191313-2-200`); no link lands on a self-pass; the `assist` flag is on a pass only when its shot is provider-assisted and made (Dreamland 20 of 22, Breogan 32 of 34, Zaragoza 38 of 43 provider-assisted made shots have an arrow; `scoredOffPass` 26, 33, 43). |
| 3. The 9 unlinked shots | Dreamland 2, Breogan 2, Zaragoza 5 (all assisted, none assistOpp): none has any non-self pass to the shooter within 5 s (the nearest, for `shot-114234-2-53`, is 39.7 s earlier). Two have a pass by the named passer 0.9 s and 1.3 s before the shot that the provider logged as incomplete with no receiver (`pass-114086-4-500`, `pass-114234-4-403`): probably lobs or tip-ins logged as turnovers, not linkable under any rule that needs a receiver. Two are put-backs after the named passer's own rebound; the other five have no pass at all. |
| 4. Self-passes | events keep all 523, 406, 488 passes; `selfPass` flags equal raw (9, 6, 12); `players[id].passes` exclude them (514, 400, 476) and `players[id].self_passes` holds them; `meta.counts.passes` non_self 514, 400, 476, non_self_arrows 483, 361, 452 (equal to my count of non-self passes with both `loc` and `recv`); no self-pass carries a link. |
| 5. Tests | `test_layers.py` 80 passed, whole suite 164 passed. Scratch copy: correction removed with the gate intact, red (build stops, pick test errors); gate disabled, red (2 synthetic tests); both broken, still red (5 real-data tests, so the independent pick test does not rely on the gate). |
| 6. scouting.py | unchanged since 8a1ac1f; regenerated outputs byte-identical to the pre-L1 regeneration and to `outputs/`. |

## Is the relaxed gate for picks, handoffs and off-ball screens sound?

Yes, as a frame test; with one note on its margin. The reason for relaxing is right: the event location is not a player. It lies on the segment between the two tracked players (median 0.01 ft from the segment, 100 percent within 2 ft, for all three tables), but only half of picks are within 3 ft of their midpoint (35 to 65 percent by group), so a 95-percent-within-3-ft gate is infeasible there. The 4 ft margin over the mirrored frame is easy (mirrored groups are 9.7 to 28.6 ft, picks 11.7 ft or more). Sensitivity on my own data: the gate (median at most 3.5 ft) passes the shipped frame (3.01 ft) and fails y negated (13.4), x negated (30.9), and even a 3 ft shift (4.07) and a 6 ft shift (6.45). The note: the headroom to 3.5 ft is small. The worst team-and-direction group median is 3.30 ft for picks, and the worst per-game-per-direction median is 3.41 ft, so a fifth game could trip the gate by chance. The segment distance is a tighter, steadier test of the same thing (median 0.01 ft, nothing over 2 ft) and could replace or sit beside the midpoint median; not blocking.

## Notes and instructions L2 still needs

1. Chip counts come from `meta.counts`, not from `events` lengths: passes use `non_self` (514, 400, 476) and arrows `non_self_arrows` (483, 361, 452), or the same filter on events (`selfPass` False; both `loc` and `recv`). The earlier instruction to state the excluded numbers in the tooltip stands.
2. The assist chip is the `assist` flag; "scored off a pass" is `scoredOffPass`; the shot's ring is the shot's `assisted`. 5 Zaragoza, 2 Breogan and 2 Dreamland provider-assisted made shots have no pass arrow (put-backs, lobs logged as turnovers, no pass); say "no pass recorded" in the shot tooltip, not nothing. One shot (`shot-191313-2-61`, missed) names the shooter as his own passer; its link is by the rule, with `passerAgrees` false and a `shot_names_shooter` note.
3. Picks are exported in the page frame; do not show the provider's pick `region` (not exported). Handoffs and off-ball screens are not in the json; if they are built later, apply the same `(x, -y)` rule and its gate.
4. The earlier instructions 5 to 7 (located counts and "not located" tooltips, replay rotation by the clip's `leftHoop` and the predicted-ball note, the half-court filter and possession log) are unchanged.
5. Optional, not blocking: place the 34 dead-air receivers from the nearest tracked frame (2 to 70 frames away), and widen the pick-gate margin as above.
