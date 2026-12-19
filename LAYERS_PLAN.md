# Layers build: what a player does from his spot (plan, ready to run on Steve's go, 2026-11-18)

Adds analysis layers to the scouting page (`explorer/`, after the visual pass d3f64a4). Select a player, then turn on
layers from chips in the legend rail; each chip shows its count; clicking anything drawn opens that possession in a
replay drawn from the tracking. Data: the provided set only (cup rule: no broadcast video, no other matches).

**To start:** Steve says go. Launch L1 (data) with the L1 prompt below; when its review passes, L2 (page); then L3
(visual check + review). One heavy agent at a time on this repo.

## Layers in this build (Steve's ask + coordinator's recommended set)
| Layer | Drawn as | Source |
|---|---|---|
| Shot chart | each attempt at its location: filled = made, hollow = missed, threes marked, assisted ring; passer named in the tooltip | `shots` (location, outcome, three, assisted, passerId) |
| Season shot zones | the player's season attempts and makes per zone (restricted area, paint non-RA, mid-range, corner three, above-break three) shaded on the court, with x/n | season shots aggregates (zone_*_attempts / _mades) |
| Drive arrows | start to end, coloured by how it ended (rim, kick-out, pull-up, interior pass, turnover, other) | `drives` (location, endLoc, endType) |
| Pass and assist arrows | from the passer's location to the receiver's tracked position at the pass endFrame; assists (assistOpp and made) highlighted | `passes` + tracking |
| Pick map | each pick at its location, symbol by coverage faced (over, under, switch, blitz, ice), as handler or screener | `picks` (location, bhrDefType, scrDefType) |
| Possession log | every chance he was on court for: start type, his actions, outcome, points; click to replay | `chances`, `possessions` |
| Replay | the possession played back from tracking, selected player highlighted; "ball position is predicted, not detected" note | tracking, packed as in GameVibe's build_game.py |
Filters: game (both / each), half-court vs transition. Layers draw only the selected player's events; with no player
selected, the team's. Stretch (only on Steve's OK): touches, turnovers, rebounds, closeouts against, shots by the player
he guarded.

## Pre-checked counts (research/p_layers_precheck.py, output committed beside it)
Dreamland, two games: 130 shots (127 located), 78 drives (all with start and end), 523 passes (514 with an endFrame),
66 assist opportunities, 147 picks (all located), 184 chances. Busiest players: 15-19 shots, 13-18 drives, 22-31 picks,
50-55 passes. Breogán and Zaragoza are similar (140-143 located shots, 63-65 drives, 134-156 picks).

## L1 Data (prompt)
Repo /home/steve_murray/projects/analytics-cup-basketball. Read SCOUTING_SCOPE.md, this plan, explorer/README.md,
scripts/scouting.py's definitions block, research/p_layers_precheck_output.txt. Then:
1. `scripts/layers.py` -> `outputs/layers_<teamId>.json` for 1328, 1322, 1331: per player and per layer, every event with
   game, period, clock, possession id, chance id, location(s) in the page's court frame (use the orientation rule
   already verified in scripts/scouting.py; never re-derive it), and the fields in the layer table. Pass receivers placed
   from tracking at the pass endFrame (data/raw/tracking/, the files under source/matches are LFS pointers); record
   receivers not found and why. Season zones from the shots aggregates with x/n.
2. Possession log per player and per team.
3. Replay tracks: port GameVibe's packing from /home/steve_murray/projects/GameVibe/game-lab/basketball-explorer/build/build_game.py
   (8.33 fps, base64 int16, one clip per possession with the 1.5 s tail; keep its G7 possession gate). Credit it in a
   comment and in explorer/README.md. Only the four games these teams played (114086, 188630, 191313, 114234).
4. Export through scripts/scouting_export.py into explorer/public/data/ (gitignored); replay tracks per game, loaded
   lazily by the page.
Gates (tests red first, tests/test_layers.py): counts per layer equal the pre-check exactly (shots 130/127 located,
drives 78, passes 523/514, picks 147 for Dreamland; same for the others from the pre-check output); every event's
location lies on the court; a drive's arrow starts at its location and ends at its endLoc; replay clips cover every
possession and the G7 points check passes; byte-identical reruns; total exported size reported, STOP if over 60 MB.
Handoff numbers pasted from the script's output file. Commit by explicit path, one-line messages, no attribution
lines, never amend, don't push; TMPDIR ~/.cache/basketball-layers/tmp; repo .venv with -I.

## L2 Page (prompt, after L1 is reviewed)
Same repo. Read this plan, L1's handoff and review, explorer/README.md and the current page. Build in explorer/:
- Layer chips in the legend rail (house style, `EX_CHIP_*` look already used), each with its count for the current
  selection and filters; several layers can be on at once; a clear-all chip.
- Drawing per the layer table, colours only from the CVD palette already in :root; arrows with small heads; nothing
  drawn without a count somewhere on screen.
- Possession log panel (in the profile column, under the card, or as a tab there): one row per chance, newest first,
  filterable; clicking a row or any drawn event opens the replay.
- Replay: port GameVibe's ReplayStage (/home/steve_murray/projects/GameVibe/site/src/basketball/explorer/ReplayStage.tsx
  and what it needs), credited; play/pause/scrub; selected player highlighted; the predicted-ball note.
- Checks: vitest for layer filtering and counts; `npm run check` extended: for the featured team, for 3 players, turn on
  each layer and assert the drawn element count equals the JSON count; open 3 replays and assert frames advance; 0
  console errors; no overflow and no label overlap at 1440x900, 1701x947, 1280x720. New screenshots in
  explorer/checks/shots/layers/.

## L3 Visual check and review
A fresh agent: GameVibe visual pass on the new parts (same references as the first pass), then the scripted checks,
then a written review (verify/layers_review.md, ACCEPT / ACCEPT WITH NOTES / REJECT) that recomputes one layer's counts
for two players with its own code.

## Cup note
The README states what is new for the cup (the scouting layers, the two-game study) and what is reused with credit
(GameVibe court drawing, replay packing and stage).
