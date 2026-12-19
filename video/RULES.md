# Video rules: the two-game scouting report, three-minute cut

The competition asks for a voiced video of up to 3 minutes covering what, why, how, and implications plus open-source
potential (2026-11-10 email). This folder builds the silent cut; Steve records the voice and `npm run retime` fits the cut
to it (`RECORDING_KIT.md`).

## Where things come from

- **Script and captions.** `src/timeline.ts` holds the 31 caption lines; they are the spoken text of
  `candidates/scouting/SCRIPT_DRAFT.md` word for word (sensor 4). Line `y5` is Steve's own line, held for 8 s.
- **Timing.** Every scene beat is tied to a line id (`at('h6') + 0.8`), never to a fixed second. Until Steve records, lines are
  timed at 2.5 words a second (`provisional()` in `timeline.ts`). After `npm run retime`, `src/recorded.ts` holds the measured
  times and the whole cut moves with them.
- **The explorer scenes** (court map, Wong's card, his season zones, "Drives to the left" opened to its plays, a replay, the
  defence tab) are headless-browser captures of the real page (`npm run captures`, `checks/capture.mjs`): the explorer is
  built and served with `vite preview` on port 4183 (`explorer/checks/lib.mjs`) and driven by playwright-core at 1440x900, device scale 2. The capture stops if the page does not show
  the fact sheet's numbers (49%, 124/255, 55%, 11/18 and the others in `EXPECT`). The replay is 48 element screenshots of the
  page's own replay, stepped with its forward button. Captures are gitignored; re-run `npm run captures` after any page change.
- **The study scenes** are drawn in code from the committed script outputs (`npm run data`, `checks/make-data.mjs`):
  `reports/two_game_recovery_output.txt`, `reports/fig_scouting_recovery_output.txt`, `reports/t6_pooled_rates_output.txt`,
  `reports/two_game_m_intervals_and_fouled_output.txt` (post hoc intervals on m),
  `outputs/scouting_1328.json` and `outputs/two_game_recovery_m.json`. No study number is typed into a scene. The script stops
  if a line it reads is missing. `public/data/` is gitignored.
- **No image generation.** Every visual is a page capture or drawn by React and SVG.

## Every number is sourced

`npm run check` fails on any numeric token, digits or number words ("eight hundred and twenty-six"), in the rendered text or
the captions that does not map to a number in the fact and value cells of `candidates/scouting/FACT_SHEET.md` or its
disclosure list, allowing display rounding (0.1877 shown as 0.188). Source cells are skipped, since their line numbers would
let almost any small integer through. The only allow-list entries are printed on every run: 4 ("about four shots", m 4.187
and 3.645) and 20 and 100 ("around twenty to a hundred drives", the post hoc intervals on m, 17.5 to 109.7). Axis ticks, clock times and commit ids are kept off screen.
One blind spot, printed on every run: numbers map by value, and most small integers are somewhere in the fact sheet, so a
wrong small integer that happens to be another fact ("twelve of his eighteen") passes. Sensors 4 and 5 (captions equal the
script; the page shows the fact sheet's numbers) and reading the cut cover that case.

## Style

- Dark ground, as the football entry's video: background `#0E1115`, dark panel cards `#14181E` with a `#252C35` edge, light text
  `#EEF1F4` (muted `#9AA5B1`), amber `#F2B01E` for marks drawn over captures. The captured page stays in its own light house
  style (cream `#F5F2ED`, navy `#1A2535`). The three estimates keep README Figure 2's hues, lifted for the dark ground and used for
  nothing else: raw two-game number `#FF7A3D`, league average `#4DA3FF`, blend `#2EE6A6`.
- Fonts: DM Sans (400, 700), Outfit (600, 700), DM Mono (400, 500) from the `@fontsource` packages, SIL Open Font License 1.1,
  loaded before the first frame (`src/fonts.ts`); nothing loads from the network at render time.
- Determinism: each frame is a function of its frame number. No timers, `Date` or randomness in `src/`.
- Cards enter by a 40 px slide and leave as a whole card. No number counts up: bars grow and the number appears when the bar stops.
- Text 26 px or larger at 1080p; captions 42 px.

## Sensors (`npm run check`; every count must read zero)

1. **Layout** (`checks/layout.mjs`): in Remotion's headless Chromium, the line boxes of every visible text node at every 3rd
   frame and at every frame from 0.3 s before to 0.8 s after each caption line starts: text-on-text overlaps, text outside
   1920x1080, text partly clipped, runtime errors. Text under an opaque panel is not counted.
2. **Numbers** (`checks/numbers.mjs`): above.
3. **Duration** (`checks/duration.mjs`): the cut is 180.0 s or shorter, and, until Steve records, the script still fits
   in 180 s read at 2.3 words a second with his line at 20 words (`durationAtPace` in `src/timeline.ts`).
4. **Captions = script**: the captions equal the script draft's spoken text, and `NARRATION_3MIN.md` and `RECORDING_KIT.md` are
   fresh.
5. **Captured page**: the capture manifest shows every expected fact-sheet number.
6. **Re-timing**: on synthetic recordings with known line starts, `checks/retime.mjs` finds every start within 0.1 s despite
   breaths inside lines.

Each has a planted defect that must make it fire (`checks/fixtures/index.ts` and the tests in `checks/run.mjs`): an
overlapping label, a label past the frame edge, a card clipped mid-wipe, a label cut by overflow, a one-frame clip (missed at
every 5th frame, caught by a per-frame window), a thrown error, a fake number, a wrong rounding, a wrong number word and a
wrong compound, a 181 s cut, 20 extra words at 2.3 words a second, a caption edited without the script, a card showing 12/18 for 11/18, a recording with no pauses,
an impossible pace, and a recording that would push the cut past 180 s.

## Commands

```
npm ci              # or npm install
npm run captures    # builds and serves the explorer itself; needs its data (python -I scripts/scouting_export.py) and npm install there
npm run check       # data, then the six sensors and their planted defects
node checks/layout-only.mjs   # sensor 1 alone, every distinct problem listed (for iterating)
node checks/stills.mjs <dir> [seconds ...]   # full-size stills, one per caption line by default
npm run silent3     # out/silent_cut_3min.mp4
npm run review -- out/silent_cut_3min.mp4 out/review   # contact sheets and a phone test
npm run retime -- /path/to/recording.wav                # after Steve records (RECORDING_KIT.md)
npm run voiced3     # out/voiced_3min.mp4
```

Scratch, bundles and render frames go under `~/.cache/wt-cup-basketball`, never `/tmp`.

## Credits

The sensor harness (`checks/probe.mjs`, `layout.mjs`, `duration.mjs`, the fixtures, `run.mjs`, `review.sh`), the
numbers-sensor approach, the narration generator pattern, the card and caption pattern in `src/scenes/Chrome.tsx` and
`remotion.config.ts` are adapted from my football entry's video (`analytics-cup-football/video`, my own code, MIT). The
court drawing, page style and replay in the captures come from my GameVibe explorer, credited in the README.
