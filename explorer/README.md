# Two-game scouting report (explorer)

A half-court report for one ACB team, built from two games of SkillCorner tracking and the season-long player totals. Offence tab: each
player is a labelled marker at his most common spot in his team's set half-court possessions. Defence tab: defenders the same way (two
tracked games; season data covers offence only). Click a player for the profile:
season numbers first, the two tracked games beside them, and for the six tendencies of the study (three-point share, drives left, kick-out,
rim and pick drives, pick-and-roll handler rate on direct picks) the tracked number blended toward the league average for every player with at least one
tracked trial (no switch at the study's m_T), with the raw tracked rate and its count beside it. A blended value carries a small mark and a one-line tooltip; no rate appears without its
count; a cell with no tracked trials says "0 tracked". The pick-and-roll handler rate uses the post hoc direct-picks numerator and is labelled so.
Under each of those six blended numbers a quiet one-line verdict says which side the blend leans on, split where his own number gets
half the weight (n = m): below m "Leans on the league: his games carry W%", at or above m "Leans on his games: W%", with W = n / (n + m).
Its tooltip gives the rule, the study's m and m's post hoc 95% bootstrap interval (`reports/two_game_m_intervals_and_fouled_output.txt`, exported into
`manifest.json`). The verdict is a display rule set after the study: it reports the blend's weight, not a gain the study tested.

On top of the court report sit the scouting layers (what a player does from his spot: shots, season zones, drives, passes, picks), a possession
log and a replay of any possession drawn from the tracking; they are described under "Layers" below.

The browser only displays. Every number comes from `outputs/scouting_<team>.json` (`scripts/scouting.py`), the layers file
`outputs/layers_<team>.json` (`scripts/layers.py`) and the study's `outputs/two_game_recovery_m.json`; nothing in `src/` holds a number.

## What the court shows

- **Most common spot.** The marker sits at the peak of a smoothed map of every tracked frame of the player (2 ft cells, Gaussian
  smoothing with sigma 3 ft, on a fixed half-court grid; `scripts/scouting.py`, `definitions.usual_spot_peak`), not at his median x and
  median y: a player who splits time between the corners has a median in the middle of the floor, where he rarely stands. The card says
  how concentrated he is: "x% of his half-court time within 6 ft of it", with the frame count.
- **Hollow markers** are players with fewer than 20 tracked possessions on that side (`SOLID_MIN_POSSESSIONS` in `src/rules.ts`, the one
  place the number lives). Concentration is never a marker style; it is in the card only.
- **Players sharing one spot.** Peaks fall on a 2 ft grid, so several players can share one exactly (on Dreamland's offence, four share
  the left corner). They are drawn as one marker with a count badge; their names fan out around it with leader lines, and clicking it
  opens a small list of those players.
- **Where he spends half his time.** The densest region holding half of the smoothed map (`core_region`, marching squares on the same
  grid, simplified to at most 40 points a polygon) is drawn for the hovered or selected player only.
- **Labels never collide.** Each name tries spots around its marker, nearest first, and keeps clear of every other name, marker, badge and
  (when shown) zone name; a name moved off its marker gets a short leader line (`src/labels.ts`). The browser check measures the drawn
  boxes.
- **Outcome codes** (FGX, PASS, ...) in the isolation counts keep SkillCorner's code and add SkillCorner's own words for it, parsed from the
  data dictionary (`docs/data_dictionary/touches.md`, written to `outcome_codes.json` by the export).

## Layers

Chips at the top of the legend rail (Offence tab). Several can be on at once; **Clear all** turns them off; **Spots** is the player markers from
above, so the layers can be read on a bare court. The two arrow layers (drives, passes) are drawn **one at a time** by default: turning one on turns
the other off, because together they cross the whole court; **Arrows: Overlay** draws both (switching back keeps the one turned on last). Arrows are
thin and semi-transparent with a small head of fixed screen size. Pointing at a key entry (a drive ending, a pass kind, a shot kind, a pick coverage),
at a layer's chip, or at one drawn event keeps that class (or that event) at full strength and fades everything else drawn. The core-region patch
is hidden while any layer is on (it competes with the events) and comes back with Spots alone. Layers draw the picked player's events; with nobody picked, the team's. A chip's number is
what is drawn. The key under it says how many events there are and why any are not drawn, so nothing is dropped silently. A layer with no events
for the selection says **0 tracked**. The **Game** (both / each) and **Play** (all / half-court / transition) filters narrow every event layer and
the possession log; half-court means the chance's `transition` flag is false.

| Layer | Drawn as | Count shown |
|---|---|---|
| Shots | filled = made, hollow = missed, triangle = three; a ring on every provider-assisted shot (the provider's `assisted` flag; the passer is the shot row's `passer`, never taken from a pass). A provider-assisted shot with no pass in the data within 5 s keeps its ring and says "no pass recorded" in its tooltip. | located shots (`meta.counts.shots.located`; the key says how many have no location) |
| Season zones | restricted area, paint outside it, mid-range, corner three, above-break three lightly shaded by the player's season attempts (darker = more; shots are drawn above with a thin white halo), each with its x made of n attempts; attempts in the season file's other zones (deep, backcourt, other) are counted in the key and not shaded. Team view: the sum of the roster players' season rows. Ignores the game and play filters (season totals). | his season attempts |
| Drives | an arrow from the drive's start (dot) to its end, coloured by how it ended (rim, kick-out, pull-up, interior pass, turnover, other) | drives with a start and an end |
| Passes | an arrow from the passer to the receiver's tracked position at the pass's end frame; provider-assisted passes in rust, assist chances (the provider's `assistOpp`, no assist credited) in amber | arrows: non-self passes with a located passer and a tracked receiver (`meta.counts.passes.non_self_arrows`) |
| Picks | a circle where he was the ball handler, a diamond where he was the screener (the team view shows each pick once as a handler's circle), filled by the coverage his or the screener's defender played; a pick's spot is between the two players | located picks |

Rules worth knowing:

- **Chip counts are not recounted.** For the whole team with no filter the chip shows the number in the layers file's `meta.counts`. Narrowed
  by a player or a filter, it is the count of the same events the court draws. `src/layers.test.ts` proves the two agree for all three teams.
- **Self-passes are never drawn or counted.** The provider cuts one possession of the ball by one player in two; those are not passes. The key states
  how many are left out.
- **Pick region text is not shown.** The provider's region label for a pick is mirrored with its location in some possessions, and the location is a spot
  between two players anyway.
- **The season zones' outlines** are the court's own markings drawn on this page (restricted-area arc, key, three-point line with its corner
  segments, the break where the corner line meets the arc); the season file does not publish its boundaries. The edge between above-break three and
  the deep zone the file keeps separately is the fitted 31.5 ft arc of `zones.json`. `src/seasonZones.ts` is the one place that says which zone a
  court point is in; the browser check tests the drawn shapes against the markings written again in the check.
- **x/n texts and the markers** share the court: each text sits inside its own zone, clear of every marker and name (the narrow corner strips take the
  text upright, or lying across the strip when markers leave no room), and names keep clear of the texts.

### Possession log

The **Possession log** tab beside the profile (team log when nobody is picked): one row per chance, newest first (later game, later period, later in
the period). A row says when it was, how it began and ended in SkillCorner's words (`chance_codes.json`, parsed from the data dictionary), the points,
and the picked player's own actions in it (or the team's). Filters: the page's Game and Play, **Scored / No points**, and **Where he acted**. Clicking a
row, or any drawn shot, drive, pass or pick, opens that possession in the replay. A chance can be one of several in a possession (an offensive
rebound starts a new one); the replay plays the whole possession, starting at the chance (or 2 s before the event).

### Replay

A dialog over the page: the possession from the tracking at 8.3 frames a second (every third frame of SkillCorner's 25), played smoothly. Ten players
(this team deep blue, the opponent amber, jersey numbers on the dots), the picked player ringed, the ball and its trail. A filled dot was seen on screen,
a dashed faint one is an estimated position. **The ball position is predicted, not detected** (SkillCorner's estimate, about 1.8 ft error); a solid ball marks a
frame where the camera saw it. Every possession is turned so the attacked basket is on the left (`scouting.normalise` with the possession's `leftHoop`). Controls:
play and pause beside a scrubber over the live frames (ticks for dead balls and the player's events), then one toolbar: one frame back or forward and
the start of the possession, 0.5x / 1x / 2x, and on the right Names and the attacking half or the full court (the half opens only when every player stays in it for the whole clip), Escape to close. The tracking files load only when a replay
opens (`public/data/replay/<game>/`, four games). Players more than 3.2 ft beyond a line (0.31 percent of the player positions in the four games, mostly inbounds throws)
are cut by the stage edge.

## The plays behind a number

Every number a card prints for the two tracked games is a button. Click it and the plays behind it open in the profile column, above the card (it stays at the
top while the card scrolls): a list with one row per play (when it was, the game, what it was), each row opening that possession in the replay. On the court the
matching layer comes on (the game and play filters are set to Both and All, so the court holds exactly the number's events): the plays that make up the number at
full strength, every other event of his of that family faded. **One click more shows the exceptions**: the plays that went the other way (the 7 drives to the right
beside the 11 to the left). A second click on the same number closes the plays.

- A blended value (the small half-filled mark) keeps its mark in the panel and says the plays are the raw tracked ones: "Shown on the card as 55%, blended toward the
  league average. These are the raw tracked plays: 11/18."
- A play with no location in the data is listed and tagged "not drawn: no location in the data"; the panel says how many of the listed plays are drawn.
- **Season numbers have no plays.** Clicking one says "season total: no tracked plays" in place (the season file is a count per player, up to 34 games, and only two
  games are tracked here).
- The data: `scripts/evidence.py` writes `evidence_<team>.json` (exported beside the layers file): the provider's catch-and-shoot flag per shot (the layers file's
  shot `type` is the complex shot type, which does not agree with it), the possessions each player was on court for, the isolations, the picks the team defended
  (with both coverages and both defenders), the closeouts (the defender's path) and the matchup rows. The script rebuilds every count it stands behind from those
  events and stops if one differs from `scouting_<team>.json` (`gates.reproduces_scouting`); the closeout table's frame is measured against the tracked defender.

| Number on the card | Opens | Exceptions | On the court |
|---|---|---|---|
| Three-point share; catch-and-shoot; off-the-dribble | his threes (his catch-and-shoot or off-the-dribble shots) | his twos (the other kind) | Shots layer |
| Drives to the left; ends in a kick-out; ends at the rim; off a pick; each other ending | the drives that fit | the other drives (for the left share, the drives to the right) | Drives layer |
| Pick-and-roll handler rate, direct picks | his direct picks as ball handler | the possessions he was on court for with no direct pick (see below) | Picks layer |
| Tracked picks against a coverage | his picks as ball handler against it | his picks against another coverage | Picks layer |
| Isolations, and each outcome | the isolations (with that outcome) | the other isolations | arrows from where it began to where it ended |
| Tracked offensive or defensive possessions | the possessions | none | not placed: a whole possession has no one spot; each opens in the replay |
| Pick coverages used (as the ball handler's defender, as the screener's) | the picks defended (with that coverage) | his picks against another coverage | the picks as circles (ball handler's defender) and diamonds (screener's), by coverage |
| Who he guarded | the possessions he guarded that player, opening a moment before he took the attacker | his other defensive possessions | not placed |
| Switch pairs | the pairs (one opposing player in one possession) guarded by two or more of the team's defenders, opening a moment before the second defender takes over | the pairs guarded by him alone, opening before he takes the attacker | not placed |
| Closeouts, and the three medians | the closeouts, each row printing its own distance for the median | none | an arrow along the defender's path |

Catch-and-shoot is SkillCorner's flag (release within 1.5 s of the catch, or a catch-and-shoot shot type); the season column's `cns_*` counts use the same flag. It includes layups, dunks and off-the-move shots finished off a catch, so the panel says how many of the flagged shots are typed as something else. Off-the-dribble is every shot not flagged.

**The pick-and-roll rate's n is possessions, its x is picks.** A handler can have two direct picks in one possession (it happens for 9 of the three teams' handlers),
so n minus x is not the number of possessions without one. The panel opens the x picks and lists the possessions without a direct pick as its exceptions (n minus the
possessions the picks fall in), and says so in its note.

Not linked, and why: the team panel's numbers (team coverage mix, team switch pairs, roster possessions) belong to no one player's card; the frame counts in "Most
common spot" are tracking frames, not plays.

## What is new for the cup, and what is reused

New for the cup: the two-game scouting study and its page (most common spots, profile cards with the blend), the layers and filters above, the possession
log, `scripts/layers.py` and its data, the zone shapes and their placement rules, the plays behind every number (`scripts/evidence.py`, `src/evidence.ts`). Reused with credit: the GameVibe court drawing (`src/court.ts`, `Court.tsx`),
the replay packing (`scripts/replay_pack.py`) and the replay's decoder, playback and stage (`src/track.ts`, `src/replay.ts`, `src/useReplay.ts`,
`src/ReplayStage.tsx`, `src/ReplayDialog.tsx`, below), and the house style tokens.

## Zones: straight lines fitted to SkillCorner's labels

SkillCorner labels every event location with a region. The page draws those regions with the court's own lines (three-point line with
its 21.65 ft corner segments, key, 4.10 ft restricted area, half-court line) plus a few straight dividers and one arc, each fitted to
SkillCorner's 30,552 labelled locations (all 10 games) by coordinate ascent on agreement (`scripts/zone_geometry.py`, where the constants
live; `tests/test_zone_geometry.py` refits them). Hoop centre x = -40.75 ft; angles are measured at the hoop from the line towards half
court.

| Divider | Fitted |
|---|---|
| middle two / wing two | radial line at 22.8 deg |
| middle three / wing three | radial line at 22.9 deg |
| wing two / corner two | radial line at 77.2 deg |
| wing three / corner three | straight across the court at x = -35.9 ft (where the arc meets the corner segment, -36.07 ft) |
| three-point band / deep (`far`) | arc around the hoop at r = 31.5 ft, concentric with the three-point arc |

Agreement with the labels: **99.0%** of all labelled locations (30,253 of 30,552), against 98.8% (3,018 of 3,056) for the
5-nearest-neighbour grid's leave-one-out check that `scripts/scouting.py` uses to count frames per zone. Deep against three-point band
alone: **99.5%** (15,980 of 16,057 locations labelled `far` or a three). Deep is the one curved divider: the best straight line for it
(x = -10.2 ft) agrees on 94.9% overall and 91.8% for deep against three, so it is drawn as a thin court-style arc (Steve's choice,
2026-11-18). The 0.5 ft label grid is still what counts each player's frames per zone; the geometry is how the zones are drawn.

## Run

From the repository root, with the repository's virtual environment (after `scripts/scouting.py` has written `outputs/`):

```
python -I scripts/scouting_export.py     # copies the data into explorer/public/data/ (gitignored); about 45 seconds
cd explorer
npm install
npm run dev                              # http://127.0.0.1:5173/   (or: npm run build, then npm run preview)
```

The featured team (Dreamland Gran Canaria) is the one the pre-registered rule chose; the switcher opens the other two. The address bar
holds the team, tab and player (`?team=1328&tab=off&p=15347`).

## Checks

```
npm test          # vitest: data loading, the blend formula (every n > 0 blended with the raw rate beside it), the trust verdict (split at n = m), "0 tracked", every rate has a count,
                  # label placement without collisions (synthetic and every exported team), stacks, the hollow rule, zone names;
                  # layers: filtering by game and play, chip counts equal to meta.counts for all three teams, self-passes never drawn or counted,
                  # the nine provider-assisted shots with "no pass recorded", the 0-tracked state, season zone sums and shapes, the possession log;
                  # replay: every possession of game 114086 builds a clip, five a side on the court, playback advances frames and holds at dead balls
npm run check     # three scripts. Playwright (playwright-core) against `vite preview`: click every player on both tabs (stacks through their list),
                  # compare every printed number with the JSON (DOM text and drawn marker positions at the most common spot, never a
                  # screenshot), hollow markers by the possession rule, no name or zone label overlapping another label, a marker or a
                  # badge, or leaving the court (drawn bounding boxes), 0 console errors, no horizontal scroll at 1440x900, 1701x947 and
                  # 1280x720; then planted failures (a wrong count, an overlapping label) that must be caught.
                  # Then checks/layers_check.mjs: for the whole team and three players (busiest shooter, a player with 0 tracked drives, busiest
                  # passer) every layer chip, every drawn element (data-layer in the DOM), rings, "no pass recorded" tooltips, assist arrows, zone x/n
                  # and zone shapes against the JSON and the court markings; every game and play filter; the other two teams' whole-team counts against
                  # meta.counts; three replays (log row, a drawn shot, a drawn pass) that load, advance frames, ring the player and carry the
                  # predicted-ball note; no overlap of names, zone texts and markers, no overflow, nothing under 12 px at the three window sizes;
                  # the key's numbers (shot kinds, drive endings, pass kinds) against the JSON; one arrow layer at a time, Overlay, back to one; no core-region
                  # patch while a layer is on; pointing at a legend entry, a layer chip and one drawn arrow highlights exactly that class (that arrow) and fades
                  # every other drawn event (data-faded and computed opacity, counts from the JSON), and the same test on an un-hovered court must fail;
                  # planted failures (a shot loses its location in the served data; a zone text on a name) that must be caught
                  # checks/evidence_check.mjs (the third): for the featured team, every player on both tabs, every number that links to its plays is read out of the page,
                  # clicked and held to what opens: the list rows equal the displayed x, the exceptions (one click more) equal n - x (the total the card names for a count
                  # printed without an n), the events on the court are exactly the located rows at full strength with the rest of his events of that family faded, no printed
                  # count lacks a link, every season number answers "season total: no tracked plays", a replay opens from every kind of number, the open panel causes no
                  # overflow or text under 12 px at the three window sizes; then planted failures (the served evidence data loses a catch-and-shoot flag, a closeout, or gains
                  # a defended pick) that must be named. `npm test` also holds every number of all three teams to its plays (src/evidence.test.ts) and, by play id, to an independent rebuild from the raw event tables (src/evidence.ids.test.ts running tests/evidence_oracle.py: fits, exceptions, their disjointness, and the possession, frame and lead each row's replay opens), with the same planted failures. `pytest` repeats the id comparison for the evidence and layers files (tests/test_evidence_ids.py) and holds the shipped defended-pick, isolation and closeout locations to the tracked players per table (tests/test_evidence.py).
npm run shots     # checks/shots/ (gitignored): both tabs, profiles and a stack's list at 1440x900, 1701x947 and 1280x720, and the layers in
                  # checks/shots/layers/ (shots and season zones, drives, passes, both overlaid, a legend entry and one arrow under the pointer, the pick map,
                  # the possession log with a replay open), the plays behind a number in checks/shots/evidence/ (a number clicked, its exceptions, a replay from the list, a defender number, closeouts, a season number) and before/after pairs in checks/shots/layers/compare/ (the before shots kept in its before/); with the live
                  # reference shots in checks/shots/compare/ (ref_basketball_*.png, ref_soccer_*.png), side-by-side images beside them
npm run check:types  # tsc
```

## Style

The page takes the GameVibe explorer house style: cream page, white cards with a 10% black border, navy text, the five CVD-safe categorical
colours (team and defence markers, patches) as CSS custom properties on `:root`, DM Sans / Outfit / DM Mono, a 12 px type floor with
secondary text at navy/70, the kit's chips, navy-with-white-gap focus ring and 44 px coarse-pointer targets. The check reads every text
node's size and fails under 12 px.

## Reused code

`src/court.ts` and the court drawing in `src/Court.tsx` are adapted from the GameVibe site's basketball explorer
(`site/src/basketball/explorer/court.ts` and `CourtLines.tsx`), which is the author's own code, reused here under this repository's MIT
licence, as the football entry reuses `Pitch.tsx`. Changes: half court only, plain CSS instead of Tailwind classes, the FIBA markings unchanged. The style tokens, chip, focus ring and
coarse-pointer rules are copied from `site/tailwind.config.js`, `site/src/styles/cvdPalette.ts`, `explorerTypography.ts` and `explorerKit.css`.
The zone dividers are fitted to SkillCorner's own region labels (`zones.json`, written by the export step from `scripts/zone_geometry.py`).
The replay packing and its gates (`scripts/replay_pack.py`: 8.33 fps base64 int16 frames, one clip per possession with a 1.5 s tail, the score, orientation, five-a-side and possession-points checks) are ported from the GameVibe basketball explorer's `game-lab/basketball-explorer/build/build_game.py`, the author's own code, credited in that file's header. The layers data (`scripts/layers.py`, `layers_<team>.json` and `replay/<game>/` beside the other exported files) is new for the cup.
The replay's decoder, playback and stage are ported from the same explorer (`site/src/basketball/explorer/track.ts`, `replay.ts`, `useReplay.ts`,
`ReplayStage.tsx`, `CourtLines.tsx` and the controls of `ReplayCard.tsx`), the author's own code, reused under this repository's MIT licence, with credit comments
in each ported file. Changes: a class holding one game instead of a module singleton, plain CSS instead of Tailwind, no event objects (a possession opens at a
frame), every possession turned to attack the left basket, the ball's seen flag, the selected player's ring in place of the event participants'.
The page layout (header card, segmented controls, legend rail with boxed keys, card heading type) follows the live basketball and soccer
explorers on gamevibeanalytics.com. The rest of the app is new.

Tracking and event data: SkillCorner Open Data.
