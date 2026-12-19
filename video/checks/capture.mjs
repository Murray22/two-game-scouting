// `npm run captures`: headless-browser captures of the real scouting page (explorer/) for the video, into
// public/captures/ (gitignored): six page states and a replay played frame by frame. Uses the explorer's own build and
// preview helpers (explorer/checks/lib.mjs), so what is captured is what `npm run dev` serves.
//
// Every state is chosen by the same fixed rules as explorer/checks/screenshots.mjs (the featured team's player with the
// most tracked drives; his "Drives to the left"; the second play in its list), not by hand. Before a state is saved, the
// numbers the video points at are read from the page and held to EXPECT (values from candidates/scouting/FACT_SHEET.md);
// any difference stops the capture (exit 1), so the pictures can never drift from the fact sheet.
// The manifest records, per capture, the page boxes the video zooms to and the text read from the page.
import {mkdirSync, writeFileSync, rmSync, existsSync} from 'node:fs';
import {dirname, join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {homedir} from 'node:os';

const here = dirname(fileURLToPath(import.meta.url));
const VIDEO = resolve(here, '..');
const REPO = resolve(VIDEO, '..');
const OUT = join(VIDEO, 'public', 'captures');
const {startPreview, launch, readData} = await import(join(REPO, 'explorer', 'checks', 'lib.mjs'));

// Scratch under ~/.cache, never /tmp (house rule).
const scratch = process.env.TMPDIR && !process.env.TMPDIR.startsWith('/tmp') ? process.env.TMPDIR : join(homedir(), '.cache', 'wt-cup-basketball', 'tmp');
mkdirSync(scratch, {recursive: true});
process.env.TMPDIR = scratch;

export const VIEW = {width: 1440, height: 900, scale: 2};
export const REPLAY_FRAMES = 48;

/** What the page must show where the video points (FACT_SHEET.md section 1, Isaiah Wong rows). */
export const EXPECT = {
  wong_card: {
    'card-name': ['Isaiah Wong'],
    'season-T2': ['49%', '124/255'], // FACT_SHEET: drives to the left, season 49% (124/255)
    'tracked-T2': ['55%', 'raw 61%', '11/18'], // two games 11/18, card 55% blended, raw 61% beside it
    'season-T1': ['33%', '105/319'], // three-point share, season 33% (105/319)
    'tracked-T1': ['16%', 'raw 11%', '2/19'], // three-point share: 19 shots is above m (4.2); since 2026-12-11 blended 16% with the raw 11% beside it
    'tracked-T5': ['40%', 'raw 39%', '7/18'], // drive off a pick: 18 drives is above m (3.6); blended 40%, raw 39% beside it
    'verdict-T2': ['Leans on the league: his games carry 31%'], // verdict: n 18 < m 39.15, w = 18 / (18 + 39.15) = 31%
    'verdict-T1': ['Leans on his games: 82%'], // n 19 >= m 4.19, w = 19 / (19 + 4.19) = 82%
  },
  wong_zones: {
    'zone-stat-restricted_area': ['52/71'], // season zones: restricted area 52/71
    'zone-stat-corner_3': ['5/15'], // corner three 5/15
  },
  wong_t2_plays: {
    'evidence-title': ['Drives to the left'],
    'evidence-shown': ['11/18'],
    'evidence-blend': ['55%', '11/18'],
  },
};

/** Problems: every expected string must appear in the text read from that element. Exported for the sensor's test. */
export function textProblems(found, expect) {
  const out = [];
  for (const [id, wants] of Object.entries(expect)) {
    const got = found[id];
    if (got === undefined) {
      out.push(`${id}: not on the page`);
      continue;
    }
    for (const w of wants) if (!got.includes(w)) out.push(`${id}: expected "${w}" in "${got}"`);
  }
  return out;
}

async function main() {
  const manifest = readData('manifest.json');
  const team = manifest.featured;
  const LD = readData(`layers_${team}.json`);
  const topBy = (f) => Object.keys(LD.players).sort((a, b) => f(LD.players[b]) - f(LD.players[a]) || a.localeCompare(b))[0];
  const driver = topBy((p) => p.drives.length); // the same rule as explorer/checks/screenshots.mjs

  if (existsSync(OUT)) rmSync(OUT, {recursive: true});
  mkdirSync(join(OUT, 'replay'), {recursive: true});
  const server = await startPreview(4183);
  const browser = await launch();
  const out = {view: VIEW, team, player: driver, captures: {}, replay: null};
  const problems = [];
  try {
    const ctx = await browser.newContext({viewport: {width: VIEW.width, height: VIEW.height}, deviceScaleFactor: VIEW.scale});
    const page = await ctx.newPage();
    const errors = [];
    page.on('pageerror', (e) => errors.push(e.message));
    page.on('console', (m) => m.type() === 'error' && errors.push(m.text()));

    const boxOf = (sel) =>
      page.evaluate((s) => {
        const e = document.querySelector(s);
        if (!e) return null;
        const r = e.getBoundingClientRect();
        return {x: r.left, y: r.top, w: r.width, h: r.height};
      }, sel);
    const textOf = (sel) => page.evaluate((s) => document.querySelector(s)?.textContent?.replace(/\s+/g, ' ').trim(), sel);
    const settle = async () => {
      await page.evaluate(() => document.fonts.ready);
      await page.waitForTimeout(500);
    };
    const open = async (q) => {
      await page.goto(`${server.url}?team=${team}&${q}`);
      await page.waitForSelector('[data-testid="court"]');
      await settle();
    };
    const save = async (name, boxes, texts) => {
      const b = {};
      for (const [k, sel] of Object.entries(boxes)) b[k] = await boxOf(sel);
      const tx = {};
      for (const id of texts) tx[id] = await textOf(`[data-testid="${id}"]`);
      if (EXPECT[name]) {
        const p = textProblems(tx, EXPECT[name]);
        for (const x of p) problems.push(`${name}: ${x}`);
      }
      await page.screenshot({path: join(OUT, `${name}.png`)});
      out.captures[name] = {file: `captures/${name}.png`, boxes: b, texts: tx};
      console.log(`captured ${name}`);
    };
    const marker = `[data-members*="${driver}"]`;

    // 1. the offence tab, nobody picked
    await open('tab=off');
    await save('page_off', {court: '[data-testid="court"]', marker, label: `[data-testid="label-${driver}"]`, header: '[data-testid="banner"]'}, ['team-name']);
    // 2. his card
    await open(`tab=off&p=${driver}`);
    await save(
      'wong_card',
      {court: '[data-testid="court"]', marker, card: '[data-testid="card"]', rowT2: '[data-testid="row-T2"]', verdictT2: '[data-testid="verdict-T2"]', seasonT2: '[data-testid="season-T2"]', trackedT2: '[data-testid="tracked-T2"]', linkT2: '[data-ref="metric:T2"]', rowT1: '[data-testid="row-T1"]'},
      ['card-name', 'season-T2', 'tracked-T2', 'season-T1', 'tracked-T1', 'tracked-T5', 'verdict-T2', 'verdict-T1'],
    );
    // 3. his shots and season zones
    await open(`tab=off&p=${driver}&layers=shots,zones`);
    await save(
      'wong_zones',
      {court: '[data-testid="court"]', marker, ra: '[data-testid="zone-stat-restricted_area"]', corner: '[data-testid="zone-stat-corner_3"]'},
      ['zone-stat-restricted_area', 'zone-stat-corner_3'],
    );
    // 4. "Drives to the left" clicked: its plays on the court and in the list
    await open(`tab=off&p=${driver}`);
    await page.click('[data-testid="card"] button.num[data-ref="metric:T2"]');
    await page.waitForSelector('[data-testid="evidence"][data-ref="metric:T2"]');
    await settle();
    await save('wong_t2_plays', {court: '[data-testid="court"]', panel: '[data-testid="evidence"]', row1: '[data-testid="evidence-row"]:nth-of-type(2)'}, ['evidence-title', 'evidence-shown', 'evidence-blend', 'evidence-count']);
    // 5. the second play in the list opens in the replay; played frame by frame
    await page.locator('[data-testid="evidence-row"]').nth(1).click();
    await page.waitForSelector('[data-testid="replay-svg"][data-load="ready"]');
    await page.waitForTimeout(150);
    if ((await page.getAttribute('[data-testid="replay-play"]', 'aria-label')) === 'Pause') await page.click('[data-testid="replay-play"]');
    await settle();
    await save('replay_open', {dialog: '[data-testid="replay-dialog"]', svg: '[data-testid="replay-svg"]'}, ['replay-head', 'replay-ball-note']);
    const svg = page.locator('[data-testid="replay-svg"]');
    const status = [];
    for (let i = 0; i < REPLAY_FRAMES; i++) {
      await svg.screenshot({path: join(OUT, 'replay', `f${String(i).padStart(3, '0')}.png`)});
      status.push(await textOf('[data-testid="replay-status"]'));
      await page.click('[data-testid="replay-fwd"]');
      await page.waitForTimeout(60);
    }
    const distinct = new Set(status).size;
    if (distinct < REPLAY_FRAMES / 4) problems.push(`replay: only ${distinct} distinct clock readouts over ${REPLAY_FRAMES} frames (frames not advancing?)`);
    out.replay = {dir: 'captures/replay', frames: REPLAY_FRAMES, fps: Number((25 / 3).toFixed(4)), svg: await boxOf('[data-testid="replay-svg"]'), firstStatus: status[0], lastStatus: status.at(-1), head: await textOf('[data-testid="replay-head"]')};
    await page.click('[data-testid="replay-close"]');
    // 6. the defence tab
    await open('tab=def');
    await save('page_def', {court: '[data-testid="court"]'}, ['team-name']);
    if (errors.length) problems.push(...errors.map((e) => `console: ${e}`));
  } finally {
    await browser.close();
    server.stop();
  }
  writeFileSync(join(OUT, 'manifest.json'), JSON.stringify(out, null, 1));
  if (problems.length) {
    for (const p of problems) console.error(`STOP: ${p}`);
    process.exit(1);
  }
  console.log(`wrote ${OUT}/manifest.json: ${Object.keys(out.captures).length} page captures, ${REPLAY_FRAMES} replay frames, every expected number found`);
}

if (process.argv[1] === fileURLToPath(import.meta.url)) await main();
