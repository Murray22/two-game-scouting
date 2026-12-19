// `npm run data`: the study numbers the video draws, parsed from the committed script outputs into public/data/study.json
// (gitignored). Nothing here computes a result: every value is read from
//   reports/two_game_recovery_output.txt          (registered run)
//   reports/two_game_recovery_posthoc_output.txt  (post hoc, direct picks)
//   reports/fig_scouting_recovery_output.txt      (typical miss and % of the better baseline, arithmetic on the two above)
//   reports/t6_pooled_rates_output.txt            (the spec flaw's pooled rates, after the run)
//   reports/blind_check_counts_output.txt         (tracked games per player, post hoc count)
//   reports/two_game_m_intervals_and_fouled_output.txt (post hoc 95% bootstrap intervals on m, and the most tracked drives)
//   outputs/scouting_1328.json, outputs/two_game_recovery_m.json (Wong's card: the blend the page shows)
// and the script stops (exit 1) if a line it needs is missing. Run before every bundle (npm run check / silent3 do it).
import {readFileSync, writeFileSync, mkdirSync, existsSync} from 'node:fs';
import {dirname, join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const VIDEO = resolve(here, '..');
const REPO = resolve(VIDEO, '..');
const read = (p) => readFileSync(join(REPO, p), 'utf8');

export function need(text, re, what) {
  const m = re.exec(text);
  if (!m) throw new Error(`STOP: ${what} not found (${re})`);
  return m;
}

export function parseStudy({primary, fig, pooled, counts, scouting, mjson, intervals}) {
  const metrics = {};
  for (const id of ['T1', 'T2', 'T3', 'T4', 'T5', 'T6', 'T6d']) {
    const m = need(
      fig,
      new RegExp(`^${id}: typical miss raw ([\\d.]+) \\[[^\\]]+\\], league ([\\d.]+) \\[[^\\]]+\\], blended ([\\d.]+) \\[[^\\]]+\\]; blended MSE = ([\\d.]+)% of the better baseline \\((raw|league)\\); m_T ([\\d.]+) (\\w+); kept (\\d+)$`, 'm'),
      `${id} row of fig_scouting_recovery_output.txt`,
    );
    metrics[id] = {raw: m[1], league: m[2], blend: m[3], pctOfBest: m[4], best: m[5], m: m[6], unit: m[7], kept: m[8]};
  }
  const d = need(primary, /^D = (-[\d.]+); 95% percentile CI \[(-[\d.]+), (-[\d.]+)\]; bootstrap SE [\d.]+; MDE \(2\.8 x SE\) = ([\d.]+)$/m, 'primary D');
  const verdict = need(primary, /^verdict: (DETECTED|NOT DETECTED)/m, 'verdict')[1];
  const pairs = need(primary, /kept pairs in total (\d+); metrics with >= 20 kept pairs 6/, 'kept pairs')[1];
  const players = need(primary, /players in the bootstrap: (\d+);/, 'bootstrap players')[1];
  const games = need(primary, /^tracked games: (\d+)/m, 'tracked games')[1];
  const team = need(primary, /^Breogan \(1322\).*: (\d+)\nZaragoza \(1331\).*: (\d+)\nDreamland \(1328\).*: (\d+)\nwinner: Dreamland$/m, 'team choice');
  const season = need(pooled, /= ([\d.]+) per possession\n/, 'pooled season rate')[1];
  const trackedAll = need(pooled, /^tracked, all picks: ([\d.]+) per possession/m, 'pooled tracked rate')[1];
  const poolPlayers = need(pooled, /^pool: (\d+) players/m, 'pooled players')[1];
  const trackedDirect = need(pooled, /^tracked, direct picks: ([\d.]+) per possession/m, 'pooled direct rate')[1];
  // post hoc: the bootstrap interval on each m (section A), and the most tracked trials anyone has for that tendency
  const ci = {};
  for (const id of ['T1', 'T2', 'T3', 'T4', 'T5', 'T6']) {
    const c = need(intervals, new RegExp(`^${id} [^:\\n]+: m ([\\d.]+), 95% interval \\[([\\d.]+), ([\\d.]+)\\].*max tracked n (\\d+)`, 'm'), `${id} m interval in two_game_m_intervals_and_fouled_output.txt`);
    if (Math.abs(Number(c[1]) - Number(metrics[id].m)) > 0.051) throw new Error(`STOP: ${id} interval m ${c[1]} is not the study's m ${metrics[id].m}`);
    ci[id] = {m: c[1], lo: c[2], hi: c[3], maxN: c[4]};
  }
  const split = need(counts, /^rostered players (\d+); by games: 1 game\(s\) (\d+), 2 game\(s\) (\d+)$/m, 'tracked games per player');

  // Wong's "Drives to the left": the card's blend, (x + m L) / (n + m), from the same files the page reads
  const doc = JSON.parse(scouting);
  const mj = JSON.parse(mjson);
  const wong = Object.values(doc.offense.players).find((p) => p.name === 'Isaiah Wong');
  if (!wong) throw new Error('STOP: Isaiah Wong not in scouting_1328.json');
  const t2 = wong.tracked.T2 ?? wong.tracked.metrics?.T2;
  const s2 = wong.season.T2 ?? wong.season.metrics?.T2;
  if (!t2 || !s2) throw new Error('STOP: T2 counts for Wong not found');
  const m2 = mj.m.T2;
  const L2 = mj.L.T2;
  const blend = (t2.x + m2 * L2) / (t2.n + m2);
  return {
    metrics,
    ci,
    D: {value: d[1], lo: d[2], hi: d[3], mde: d[4], verdict, pairs, players, games},
    team: {breogan: team[1], zaragoza: team[2], dreamland: team[3]},
    flaw: {season, trackedAll, trackedDirect, players: poolPlayers},
    games: {rostered: split[1], one: split[2], two: split[3]},
    wong: {tracked: [t2.x, t2.n], season: [s2.x, s2.n], m: m2, L: L2, rawPct: Math.round((100 * t2.x) / t2.n), seasonPct: Math.round((100 * s2.x) / s2.n), leaguePct: Math.round(100 * L2), blendPct: Math.round(100 * blend)},
  };
}

function main() {
  const study = parseStudy({
    primary: read('reports/two_game_recovery_output.txt'),
    fig: read('reports/fig_scouting_recovery_output.txt'),
    pooled: read('reports/t6_pooled_rates_output.txt'),
    counts: read('reports/blind_check_counts_output.txt'),
    scouting: read('outputs/scouting_1328.json'),
    mjson: read('outputs/two_game_recovery_m.json'),
    intervals: read('reports/two_game_m_intervals_and_fouled_output.txt'),
  });
  const out = join(VIDEO, 'public', 'data');
  mkdirSync(out, {recursive: true});
  writeFileSync(join(out, 'study.json'), JSON.stringify(study, null, 1));
  const cap = join(VIDEO, 'public', 'captures', 'manifest.json');
  if (!existsSync(cap)) throw new Error('STOP: public/captures/manifest.json missing: run `npm run captures` first');
  writeFileSync(join(out, 'captures.json'), readFileSync(cap));
  console.log(`wrote public/data/study.json (D ${study.D.value}, ${study.D.pairs} pairs; Wong ${study.wong.tracked.join('/')} -> card ${study.wong.blendPct}%) and public/data/captures.json`);
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  try {
    main();
  } catch (e) {
    console.error(String(e.message ?? e));
    process.exit(1);
  }
}
