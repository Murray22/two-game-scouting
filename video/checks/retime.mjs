// `npm run retime -- <recording> [--labels <labels.txt>]`: re-time the cut to Steve's recorded narration.
//
// 1. Copies the recording to public/audio/narration.<ext> (gitignored; his voice stays out of git unless he adds it).
// 2. Finds where each caption line starts and ends:
//    - with --labels: an Audacity label file (Tracks > Add Label at Playback Position at the start of each line, then
//      File > Export > Export Labels), one label per line of src/timeline.ts, in order. Exact; use it if step 3 complains.
//    - without: ffmpeg's silencedetect finds the pauses; the pauses that best match the script's word counts become the
//      line boundaries (dynamic programming over the pauses, so a breath inside a line is not taken for a boundary).
// 3. Checks the result (every line 0.4 s or longer, 1.0 to 4.5 words a second, the cut 180 s or shorter) and stops with
//    exit 1 if a check fails, changing nothing.
// 4. Writes src/recorded.ts (the measured line times; every scene beat follows them) and regenerates NARRATION_3MIN.md and
//    RECORDING_KIT.md. Then: `npm run check` (sensors) and `npm run voiced3` (out/voiced_3min.mp4).
import {copyFileSync, existsSync, mkdirSync, readFileSync, writeFileSync, readdirSync, rmSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {spawnSync} from 'node:child_process';
import {basename, dirname, extname, join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {LINES, TAIL, MAX_S, wordCount} from '../src/timeline.ts';

const here = dirname(fileURLToPath(import.meta.url));
const VIDEO = resolve(here, '..');
export const NOISE_DB = -35;
export const MIN_PAUSE = 0.25; // seconds of quiet that can end a line

export function duration(file) {
  const r = spawnSync('ffprobe', ['-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', file], {encoding: 'utf8'});
  if (r.status !== 0) throw new Error(`ffprobe failed on ${file}: ${r.stderr}`);
  return Number(r.stdout.trim());
}

/** Quiet stretches [start, end] in seconds, from ffmpeg silencedetect. */
export function silences(file, noiseDb = NOISE_DB, minPause = MIN_PAUSE) {
  const r = spawnSync('ffmpeg', ['-hide_banner', '-nostats', '-i', file, '-af', `silencedetect=noise=${noiseDb}dB:d=${minPause}`, '-f', 'null', '-'], {encoding: 'utf8'});
  if (r.status !== 0) throw new Error(`ffmpeg silencedetect failed: ${r.stderr.slice(-400)}`);
  const out = [];
  let start = null;
  for (const line of r.stderr.split('\n')) {
    const a = /silence_start: (-?[\d.]+)/.exec(line);
    const b = /silence_end: ([\d.]+)/.exec(line);
    if (a) start = Math.max(0, Number(a[1]));
    if (b && start !== null) {
      out.push([start, Number(b[1])]);
      start = null;
    }
  }
  if (start !== null) out.push([start, duration(file)]);
  return out;
}

/**
 * Line times from the pauses. lines: [{id, words}]; quiet: [[s, e]]; total: file length.
 * Speech runs from the end of a leading pause to the start of a trailing one. The N-1 boundaries are chosen among the
 * inner pauses, in order, minimising the squared distance of each boundary from where the word counts put it, minus a
 * small reward for longer pauses (people pause longer between lines than inside them).
 */
export function alignByPauses(lines, quiet, total) {
  let s0 = 0;
  let s1 = total;
  const inner = [];
  for (const [a, b] of quiet) {
    if (a <= 0.05) s0 = Math.max(s0, b);
    else if (b >= total - 0.05) s1 = Math.min(s1, a);
    else inner.push([a, b]);
  }
  const cand = inner.filter(([a, b]) => a > s0 && b < s1);
  const N = lines.length;
  if (cand.length < N - 1) throw new Error(`found ${cand.length} pauses inside the speech but the script has ${N} lines (needs ${N - 1}): pause a little longer between lines, or pass --labels`);
  const words = lines.map((l) => l.words);
  const totalWords = words.reduce((x, y) => x + y, 0);
  const speech = s1 - s0 - cand.reduce((x, [a, b]) => x + (b - a), 0) * 0.5;
  const expected = [];
  let cum = 0;
  for (let k = 0; k < N - 1; k++) {
    cum += words[k];
    expected.push(s0 + (cum / totalWords) * (s1 - s0));
  }
  const scale = speech / N; // a typical line length: errors are measured in lines, not seconds
  const cost = (k, j) => {
    const mid = (cand[j][0] + cand[j][1]) / 2;
    const d = (mid - expected[k]) / scale;
    return d * d - 0.8 * Math.log(1 + (cand[j][1] - cand[j][0]) / MIN_PAUSE);
  };
  const M = cand.length;
  const INF = Number.POSITIVE_INFINITY;
  const best = Array.from({length: N - 1}, () => new Array(M).fill(INF));
  const from = Array.from({length: N - 1}, () => new Array(M).fill(-1));
  for (let j = 0; j < M; j++) best[0][j] = cost(0, j);
  for (let k = 1; k < N - 1; k++) {
    let runMin = INF;
    let runArg = -1;
    for (let j = 0; j < M; j++) {
      if (j - 1 >= 0 && best[k - 1][j - 1] < runMin) {
        runMin = best[k - 1][j - 1];
        runArg = j - 1;
      }
      if (runArg >= 0) {
        best[k][j] = runMin + cost(k, j);
        from[k][j] = runArg;
      }
    }
  }
  let j = -1;
  let v = INF;
  for (let x = 0; x < M; x++) if (best[N - 2][x] < v) [v, j] = [best[N - 2][x], x];
  const picks = new Array(N - 1);
  for (let k = N - 2; k >= 0; k--) {
    picks[k] = j;
    j = from[k][j];
  }
  const out = {};
  lines.forEach((l, i) => {
    const start = i === 0 ? s0 : cand[picks[i - 1]][1];
    const end = i === N - 1 ? s1 : cand[picks[i]][0];
    out[l.id] = [round2(start), round2(end)];
  });
  return out;
}
const round2 = (x) => Math.round(x * 100) / 100;

/** Audacity label export: "start<TAB>end<TAB>label" per line. One label per caption line, in order. */
export function alignByLabels(lines, text, total) {
  const rows = text
    .split('\n')
    .map((r) => r.trim())
    .filter(Boolean)
    .map((r) => r.split('\t'))
    .map(([a, b]) => [Number(a), Number(b)])
    .sort((x, y) => x[0] - y[0]);
  if (rows.length !== lines.length) throw new Error(`the label file has ${rows.length} labels; the script has ${lines.length} lines (one label at the start of each)`);
  const out = {};
  lines.forEach((l, i) => {
    const [a, b] = rows[i];
    const next = i + 1 < rows.length ? rows[i + 1][0] : total;
    out[l.id] = [round2(a), round2(b > a ? b : next - 0.15)];
  });
  return out;
}

/** Problems with a set of line times (empty = fine). */
export function timingProblems(lines, times) {
  const out = [];
  let prev = -1;
  for (const l of lines) {
    const [a, b] = times[l.id] ?? [NaN, NaN];
    if (!(b - a >= 0.4)) out.push(`${l.id}: ${(b - a).toFixed(2)} s is too short`);
    if (a < prev) out.push(`${l.id}: starts before the line before it ends`);
    prev = b;
    if (!l.reserve) {
      const wps = l.words / (b - a);
      if (wps < 1.0 || wps > 4.5) out.push(`${l.id}: ${wps.toFixed(1)} words a second ("${l.text.slice(0, 40)}...") looks like a wrong boundary`);
    }
  }
  const last = Math.max(...lines.map((l) => times[l.id]?.[1] ?? 0));
  if (last + TAIL > MAX_S) out.push(`the cut would run ${(last + TAIL).toFixed(1)} s, over ${MAX_S} s: trim pauses or words`);
  return out;
}

export function renderRecorded(audio, source, times) {
  const body = LINES.map((l) => `    ${l.id}: [${times[l.id][0]}, ${times[l.id][1]}],`).join('\n');
  return `// Written by \`npm run retime\` from Steve's recording. Empty until he records: the cut then uses the provisional timing
// in timeline.ts (2.5 words a second). Do not edit by hand.
export const RECORDED: {audio: string | null; source: string | null; lines: Record<string, [number, number]>} = {
  audio: ${JSON.stringify(audio)},
  source: ${JSON.stringify(source)},
  lines: {
${body}
  },
};
`;
}

function main(argv) {
  const args = argv.slice(2);
  const li = args.indexOf('--labels');
  const labels = li >= 0 ? args.splice(li, 2)[1] : null;
  const rec = args[0];
  if (!rec || !existsSync(rec)) {
    console.error('usage: npm run retime -- <recording.wav|.mp3|.m4a|.flac> [--labels <audacity_labels.txt>]');
    process.exit(2);
  }
  const lines = LINES.map((l) => ({id: l.id, words: l.reserve ? Math.round(l.reserve * 2.5) : wordCount(l.text), reserve: l.reserve, text: l.text}));
  const total = duration(rec);
  const times = labels ? alignByLabels(lines, readFileSync(labels, 'utf8'), total) : alignByPauses(lines, silences(rec), total);
  const problems = timingProblems(lines, times);
  console.log('line   start    end  words  w/s  text');
  for (const l of lines) {
    const [a, b] = times[l.id];
    console.log(`${l.id.padEnd(5)} ${a.toFixed(2).padStart(6)} ${b.toFixed(2).padStart(6)} ${String(l.words).padStart(6)} ${(l.words / (b - a)).toFixed(1).padStart(4)}  ${l.text.slice(0, 60)}`);
  }
  if (problems.length) {
    for (const p of problems) console.error(`STOP: ${p}`);
    console.error('Nothing was changed. Fix the recording or pass --labels (see RECORDING_KIT.md).');
    process.exit(1);
  }
  const audioDir = join(VIDEO, 'public', 'audio');
  mkdirSync(audioDir, {recursive: true});
  for (const f of readdirSync(audioDir)) if (f.startsWith('narration.')) rmSync(join(audioDir, f));
  const ext = extname(rec).toLowerCase() || '.wav';
  copyFileSync(rec, join(audioDir, `narration${ext}`));
  const sha = createHash('sha256').update(readFileSync(rec)).digest('hex').slice(0, 16);
  writeFileSync(join(VIDEO, 'src', 'recorded.ts'), renderRecorded(`audio/narration${ext}`, `${basename(rec)} sha256:${sha} ${labels ? 'labels' : 'pauses'}`, times));
  const r = spawnSync(process.execPath, [join(here, 'make-narration.mjs')], {stdio: 'inherit'});
  if (r.status !== 0) process.exit(r.status ?? 1);
  console.log(`re-timed to ${basename(rec)} (${total.toFixed(1)} s). Next: npm run check, then npm run voiced3`);
}

if (process.argv[1] === fileURLToPath(import.meta.url)) main(process.argv);
