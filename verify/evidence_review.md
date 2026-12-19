# Review of "every number opens its plays", commits 43428fd (evidence data) and 47827fc (page, checks, README, handoff)

Reviewer: fresh agent, not the builder. Stakes: full. My own code does not import `scripts/evidence.py`, `layers.py`, `scouting.py` or `replay_pack.py`. It reads
the raw `*_dynamic_events.json`, `player_id_aliases.csv` and the raw tracking. To get what the page opens, I dumped `evidenceFor` and `targetForRow` for every
`offenceLinks` and `defenderLinks` entry (all players, both tabs, three teams) through a throwaway vitest file in a worktree, then compared that dump with my
rebuild. Everything ran in `git worktree add ~/.cache/wt-bb-evidence-review 47827fc`, with `outputs/` and `explorer/public/data` copied in and `data/` linked
read-only. The main checkout was never touched.

## Verdict: ACCEPT WITH NOTES

What ships is right. All 1,378 linked card numbers open exactly the plays my raw rebuild finds, compared by id for both items and exceptions. Every location the
new file adds sits where the tracking puts it. Each row opens its replay at its own event frame with the card's player ringed. The suites are green.

The gates are weaker than the handoff implies, though. Every one of them compares counts. Six of nine bugs I planted kept every count right and passed all three
suites: a catch-and-shoot flag swapped within one shooter, defended picks mirrored, isolations mirrored, "who he guarded" exceptions that include counted
possessions, closeout rows opening at the wrong frame, and every replay opening 5 s late. A seventh, possession lists shifted by one, was caught only by accident,
through the T6 exception count. Nothing is wrong today, so this is not a reject. But the README claim "every tracked number opens its plays" is only true until
the next data change. Items 1 to 3 below should land before the claim goes into the cup README.

## 1. Independent recompute (ids, not counts)

The definitions I used, written from the card wording and the data dictionary:

| Number | Items | Exceptions |
|---|---|---|
| T1 / catch / dribble | the team's shots by `canon(shooterId)`: `three` / `catchAndShoot` / `not catchAndShoot` | the rest of his shots |
| T2 | his drives (`canon(ballhandlerId)`) with direction `left` | direction `right` |
| T3, T4, T5, end:X | `endType == kickout` / `shotNearBasket` / `category == pick` / `endType == X` | his other drives |
| cover:X | his picks as ball handler with `bhrDefType` (None = unlabelled) == X | his other picks as handler |
| T6_direct | his direct picks as handler | his offensive possessions holding none of them |
| offposs / defposs | possessions with him in `offPlayerIds` / `defPlayerIds` | none |
| iso[:o] | his isolations [with o in `bhrOutcomes`] | his other isolations |
| dball[:c] / dscr[:c] | the opponent's picks against the team with him as `ballhandlerDefId` / `screenerDefId` [coverage c] | his other picks defended in that role |
| match:opp | the (possession, attacker) groups of the team's defensive possessions where he is among the defenders and the attacker is opp | his defensive possessions without such a group |
| switch | his groups with 2 or more distinct defenders | his groups with 1 |
| closeouts[:stat] | the team's closeouts with him as `ballhandlerDefId` [distance not null] | none |

Results:
- 1,378 card numbers compared (metric 195, shot 82, end 140, cover 64, iso 94, offposs 42, defposs 42, dball 104, dscr 107, match 318, switch 42, closeouts
  148), covering every player of Breogan, Dreamland and Zaragoza on both tabs.
- 13,816 item ids and 24,950 exception ids: 0 numbers differ, as sets or in count. The displayed x equals my item count for all 1,378. Where the card prints an
  n, my items plus exceptions equal it.
- No play is both an item and an exception in any of the 1,378 numbers.
- This covers the brief's examples for at least two players on two teams: three-point share, catch-and-shoot, drives left, drives off a pick, picks defended by
  coverage, who he guarded, switch pairs and closeouts all match, for every player rather than a sample.

## 2. Definitions

- **Catch-and-shoot is the provider flag.** The claim holds: the layers `type == catchAndShoot` and the flag differ on 44, 28 and 32 shots (Breogan, Zaragoza,
  Dreamland). They do not really "disagree": the type is a strict subset of the flag (0 shots typed catch-and-shoot without the flag). The extra flagged shots
  are catch-and-finish plays: Breogan has layup 20, offMove 16, dunk 5. So the card's "Catch-and-shoot attempts" includes layups and dunks off a catch (note 5).
- **Blended values.** The panel's "raw tracked plays: x/n" is `p.tracked[T]`, which is exactly the blend's input (`model.ts` metricRow:
  `blend(t.x, t.n, m, L)`). My items and exceptions equal that x and n for all 195 metric numbers.
- **T6, picks over possessions.** The panel wording is honest and correct. Breogan 58474: "52 direct picks in 39 possessions; the rate divides picks by his 85
  possessions, so the exceptions are the 46 possessions with none, not 33." My rebuild gives the same 52 and 46. Other examples: 59104 has 28 in 23 of 82,
  so 59 exceptions; Zaragoza 31739 has 28 in 23 of 102, so 79.
- **Season numbers** open no plays. In the browser check, all 363 season numbers on the featured team answered "season total: no tracked plays" in place.
- **Switch pairs** are "matched pairs with two or more defenders", as the card says. That includes groups of 3 to 5 defenders (Breogan 64, Dreamland 37,
  Zaragoza 66). The row text "X was guarded by him, then Y, then Z" describes them correctly. It is scouting.py's definition, not this build's.

## 3. Exceptions

Exceptions equal n - x for every number that has an n, except T6, where they are n minus the possessions the picks fall in. My recompute checks this for all
1,378 numbers by id, not just the two the brief asked for. The two I read row by row:
- Dreamland's busiest T2 handler: the exceptions are exactly his drives to the right. Drives with no direction are in neither list.
- One "who he guarded" number: the exceptions are his defensive possessions minus the ones he guarded that attacker, with no overlap.

## 4. Replay targeting

- **Frames.** Across all 38,766 rows (items and exceptions), each row's target is the raw event's own possession and frame:
  - shots and drives: `startFrame`
  - picks: `frame`
  - isolations: `startFrame`
  - closeouts: `startFrame`
  - possession rows: the possession's `startFrame`
  - pair rows: the first matchup's `startFrame`

  0 mismatches. Event rows use lead 50 (`EVENT_LEAD = 50`, the same as `layers.ts` `EVENT_LEAD_FRAMES`). Possession and pair rows use lead 0. `entryIdx`
  clamps to the possession start.
- **Ring.** `target.player` is the card's player for every row (0 mismatches). It is highlighted by `Number(player)` against the tracking ids. None of the 18
  alias rows touch the four games, so canonical ids equal tracking ids here. Defender rows open the opponent's possession, and all 613 possessions have clips.
- **The closeout claim "measured against tracking, matches exactly" holds, and goes further than the gate.** I compared the tracked `ballhandlerDefId` (rotated
  with `leftHoop` by the event team's direction) for all three teams:

  | Field | Frame | Median | Max |
  |---|---|---|---|
  | start | `startFrame` | 0.00 ft | 0.01 ft |
  | end | `endFrame` | 0.00 ft | 0.01 ft |
  | touch | `touchFrame` | 0.00 ft | 0.01 ft |

  `loc` is the ball handler at `touchFrame`, also 0.00 ft. The gate checks only start and end. Counts compared: Breogan 64/63/63, Zaragoza 56, Dreamland 46.
- **The other new locations are also right.**
  - Isolations: shipped `loc` to the tracked handler at `startFrame` is 0.00 ft median, 0.01 ft max (21, 18, 20 rows).
  - Defended picks: shipped `loc` to the tracked handler/screener midpoint has a median of 2.87 to 3.30 ft in each team and `leftHoop` group, against 11.7 to
    18.4 ft for the y-negated location. 3 of 429 are over 6 ft (26.5 and 29.0 ft): the same provider outliers L1 saw.

## 5. Gates: mutation test (planted in the worktree, one at a time, restored and checked with `cmp` after each)

| # | Bug planted | evidence.py / pytest | vitest | npm run check (evidence_check, full) |
|---|---|---|---|---|
| M1 | `dpicks_ball` off by one (index + 1) | **red** (gate stops the script; 3 tests fail) | n/a | n/a |
| M1b | each `off_poss` id replaced by the team's next own possession (count kept) | green | red only through the T6 exception test | red only on 2 T6 exception counts |
| M2 | defended picks oriented with the defending team (y mirrored on all 429) | green | green | **green: survived** |
| M2b | isolations mirrored like picks | green | green | **green: survived** |
| M5 | one catch-and-shoot id per game swapped for an unflagged shot of the same shooter | green | green | **green: survived** |
| M3a | `cover:X` exceptions = the first n - x of his picks (counted picks included) | n/a | green | red (25: "no play is both a fit and an exception", court overlap) |
| M3b | `match:opp` exceptions = the first n - x of his defensive possessions (counted ones included) | n/a | green | **green: survived** |
| M4 | closeout rows open at `endFrame` | n/a | green | **green: survived** |
| M4c | every row opens 125 frames (5 s) late | n/a | green | **green: survived** |

Why the six survive: `reproduce` compares counts, coverage mixes and medians with `scouting_<team>.json`, and the vitest and browser checks compare
`items.length` with the printed x. A wrong play with the right count passes all of them. Only drawn families have a disjointness check (on the court).
Possession, pair and pick lists have no id-level check against the raw data, and no test looks at a row's replay frame.

## Findings, ranked

**1. P2: no gate can see a wrong play with the right count (M5, M1b, M3b survive).** Fix: add a pytest that rebuilds every linked number's item and exception
ids from the raw events, using a separate definition table like section 1 rather than `evidence.py`. Compare it, as sets, with what the page opens: run
`evidenceFor` through a vitest dump, or port its selection into the test. Plant a same-count swap that must fail. Also add to `checkLink` (vitest) that items
and exceptions are disjoint and that their union is the number's whole universe, so M3b fails without the court.

**2. P2: the orientation of the new tables' shipped locations is not gated (M2, M2b survive).** The data is right today (section 4). But `evidence.py` applies
`page_loc` itself, and the per-table gate in `layers.py` checks the raw table rule, not this consumer's call. This is the lesson 3 and 19 pattern in a new
consumer. Fix: in `evidence.py`, run the same tracked-position gate on the shipped `defence.picks[].loc` (distance to the handler/screener midpoint, per
`leftHoop` group, with the geometry rule of lesson 17) and on `isolations[].loc` and `end`. Add a test where a mirrored copy must fail.

**3. P2: replay targeting is untested (M4, M4c survive).** Fix: add a vitest that every row's `targetForRow(...).frame` equals the raw event frame for its
kind (the evidence file already carries `frame` for each) and that `lead` is `EVENT_LEAD_FRAMES` for event rows. Import the constant from `layers.ts` instead
of the duplicate `EVENT_LEAD = 50` in `evidence.ts`.

**4. P3: pair rows ("who he guarded", switch pairs) open where the attacker's first matchup starts, with no lead and no tick.**
- That point is a median of 5.2 s into the possession (p90 9.8 s, over 5 s for 3,195 of 6,247 rows), while the subtitle says "the whole possession plays".
- For a switch row, the moment worth seeing is the second defender's first frame.
- Also, `openId` is the possession id for these rows, so the open pair row is never highlighted in the list: its id is `poss|off`.

Fix: open switch rows 2 s before the second defender's first matchup frame, with a tick there. Open "guarded" rows at the possession start, or say "from when
he picked him up". Match `openId` on the row id.

**5. P3: wording.** "Catch-and-shoot attempts" counts the provider flag, which includes catch-and-finish layups and dunks (section 2). Say so in the card note
or the README table ("catch-and-shoot, provider flag: includes finishes at the rim off a catch"). I did not check that the season column's
`catch_and_shoot_attempt_mix` uses the same flag; the builder should confirm it in one line.

**6. Note: the handoff overstates its own gates.** It reports "1378 card numbers ... 0 mismatches" and "planted ... 3 of 3 caught". Those are count checks, and
every planted case changes a count. Item 1's test is what would back "every number opens its plays" for ids.

## Runs (in the worktree)

| Suite | Result |
|---|---|
| pytest (whole suite) | 192 passed, 269.8 s |
| vitest | 102 passed |
| npm run check: dom_check | OK, 2,263 values |
| npm run check: layers_check | OK, 30,036 values |
| npm run check: evidence_check | passed: 514 numbers, 12,432 rows, 3,086 court events, 11 replays, 363 season notes, 0 layout problems, 0 console errors, planted 3 of 3 |

`npm run check` took 5 min 5 s in total. No run overlapped another.
