// `npm run check`: the sensors on the real composition, then a planted defect for each that must make it fire.
// Exit code is non-zero if any real count is above zero or any planted defect goes unnoticed.
// Sensors 1 to 3 and the harness are adapted from the football entry's video (analytics-cup-football/video/checks/run.mjs,
// the author's own code, MIT); sensors 4 to 6 are new here.
import {join, dirname} from 'node:path';
import {fileURLToPath} from 'node:url';
import {readFileSync, writeFileSync, mkdirSync} from 'node:fs';
import {homedir} from 'node:os';
import {useScratch, bundleEntry, serveDir, listCompositions, launch, probeComposition} from './probe.mjs';
import {evaluateLayout} from './layout.mjs';
import {evaluateNumbers, readFacts, ROUNDED_INTEGERS, tokens} from './numbers.mjs';
import {evaluateDuration} from './duration.mjs';
import {renderNarrationMd, renderKitMd, narrationText, NARRATION_PATH, KIT_PATH, SCRIPT_PATH, scriptSpoken, captionSpoken, firstDiff} from './make-narration.mjs';
import {textProblems, EXPECT} from './capture.mjs';
import {alignByPauses, silences, timingProblems} from './retime.mjs';
import {LINES, TIMES, TIMED_BY, wordCount, durationAtPace, SLOW_PACE, OWN_LINE_WORDS, MAX_S} from '../src/timeline.ts';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
useScratch();
const t0 = Date.now();
const problems = [];
const say = (s = '') => console.log(s);
const note = (ok, msg) => {
  say(`  ${ok ? 'ok  ' : 'FAIL'} ${msg}`);
  if (!ok) problems.push(msg);
};

say('Bundling the composition and the sensor fixtures ...');
const mainDir = await bundleEntry(join(root, 'src', 'index.ts'), 'main');
const fixDir = await bundleEntry(join(root, 'checks', 'fixtures', 'index.ts'), 'fixtures');
const main = await serveDir(mainDir);
const fix = await serveDir(fixDir);
const mainComps = await listCompositions(main.url);
const fixComps = await listCompositions(fix.url);
const browser = await launch();
const domTexts = (probe, where) => {
  const seen = new Set();
  for (const f of probe.frames) for (const b of f.boxes) seen.add(b.text);
  return [...seen].map((text) => ({where, text}));
};

try {
  // ---------------------------------------------------------------- sensor 1: layout
  const STEP = 3;
  say(`\nSENSOR 1  layout (every ${STEP}rd frame, and EVERY frame from 0.3 s before to 0.8 s after each caption line starts: text-on-text overlaps, text outside 1920x1080, text partly clipped, runtime errors)`);
  const windows = LINES.map((l) => [Math.floor((TIMES[l.id][0] - 0.3) * 30), Math.ceil((TIMES[l.id][0] + 0.8) * 30)]);
  const probe3 = await probeComposition(browser, main.url, 'Main3', STEP, windows);
  const L = evaluateLayout(probe3);
  say(`  Main3: ${L.frames} frames sampled (${windows.length} windows); overlaps ${L.overlaps}, outside ${L.outside}, clipped ${L.clipped}, runtime errors ${L.errors}  =>  ${L.total}`);
  for (const d of L.pairs) say(`    ${d.what.slice(0, 150)} (first frame ${d.first}, ${(d.first / 30).toFixed(1)} s; ${d.frames} sampled frames)`);
  for (const d of L.detail.errors) say(`    error: ${JSON.stringify(d)}`);
  note(L.total === 0, `layout reads zero (${L.total})`);
  const fx = {};
  for (const id of ['Clean', 'Overlap', 'Outside', 'Boom', 'Covered', 'FakeNumber', 'ClippedCard', 'ClippedOverflow', 'WholeCard']) fx[id] = await probeComposition(browser, fix.url, id, 5);
  const briefStep5 = await probeComposition(browser, fix.url, 'BriefClip', 5, []);
  const briefWindow = await probeComposition(browser, fix.url, 'BriefClip', 5, [[5, 10]]);
  const lay = Object.fromEntries(Object.entries(fx).map(([k, v]) => [k, evaluateLayout(v)]));
  say('  tests (planted defects):');
  note(lay.Overlap.overlaps > 0, `planted overlapping label is caught (${lay.Overlap.overlaps} overlaps)`);
  note(lay.Outside.outside > 0, `planted label past the frame edge is caught (${lay.Outside.outside})`);
  note(lay.Boom.errors > 0, `planted runtime error is caught (${lay.Boom.errors})`);
  note(lay.ClippedCard.clipped > 0, `planted card clipped mid-wipe is caught (${lay.ClippedCard.clipped})`);
  note(lay.ClippedOverflow.clipped > 0, `planted label cut by an overflow-hidden container is caught (${lay.ClippedOverflow.clipped})`);
  note(evaluateLayout(briefStep5).clipped === 0 && evaluateLayout(briefWindow).clipped > 0, `a one-frame clip is missed at every 5th frame (${evaluateLayout(briefStep5).clipped}) and caught by a per-frame window (${evaluateLayout(briefWindow).clipped})`);
  note(lay.WholeCard.total === 0, `a whole card fading out is not flagged (${lay.WholeCard.total})`);
  note(lay.Clean.total === 0, `clean fixture reads zero (${lay.Clean.total})`);
  note(lay.Covered.total === 0, `text hidden under an opaque panel is not counted (${lay.Covered.total})`);

  // ---------------------------------------------------------------- sensor 2: numbers
  say('\nSENSOR 2  numbers (every numeric token, digits or number words, in the rendered text and the captions maps to candidates/scouting/FACT_SHEET.md)');
  const facts = readFacts();
  say('  allow-list (numbers shown rounded to a whole number):');
  for (const r of ROUNDED_INTEGERS) say(`    ${r.shown}: ${r.claim}`);
  const sources = [...domTexts(probe3, 'rendered text'), ...narrationText().map((text) => ({where: 'caption', text}))];
  const N = evaluateNumbers({sources, factsMd: facts});
  say(`  Main3: ${N.checked} numeric tokens in ${sources.length} text strings checked against ${N.claimCount} fact-sheet numbers  =>  ${N.bad.length}`);
  for (const b of N.bad.slice(0, 12)) say(`    unmapped ${b.token} in [${b.where}] "${b.in}"`);
  note(N.total === 0, `numbers read zero (${N.total})`);
  const shown = new Map();
  for (const s of sources) for (const tk of tokens(s.text)) shown.set(tk.raw, (shown.get(tk.raw) ?? 0) + 1);
  say(`  distinct numbers on screen or in captions (${shown.size}): ${[...shown.keys()].join(', ')}`);
  say('  tests (planted defects):');
  const e1 = evaluateNumbers({sources: [{where: 'test', text: 'The blend misses by 4.37 points'}], factsMd: facts});
  note(e1.total === 1, `planted fake number 4.37 in text is caught (${e1.total})`);
  const e2 = evaluateNumbers({sources: domTexts(fx.FakeNumber, 'fixture'), factsMd: facts});
  note(e2.total === 1, `planted fake number rendered in a composition is caught (${e2.total})`);
  const e3 = evaluateNumbers({sources: domTexts(fx.Clean, 'fixture'), factsMd: facts});
  note(e3.total === 0 && e3.checked >= 2, `clean fixture numbers (15.3, 39.1) map (${e3.total} unmapped of ${e3.checked})`);
  const e4 = evaluateNumbers({sources: [{where: 'test', text: 'eight hundred and twenty-seven pairs'}], factsMd: facts});
  note(e4.total === 1, `planted compound number word "eight hundred and twenty-seven" is caught (${e4.total})`);
  const e5 = evaluateNumbers({sources: [{where: 'test', text: 'Wong drove left on thirteen of his eighteen'}], factsMd: facts});
  note(e5.total === 1, `planted number word "thirteen" is caught, "eighteen" passes (${e5.total})`);
  // Known blind spot, printed every run: a wrong integer that happens to be another fact-sheet number passes (it maps by value).
  const blind = evaluateNumbers({sources: [{where: 'test', text: 'Wong drove left on twelve of his eighteen'}], factsMd: facts});
  say(`  note: a wrong integer that is itself a fact-sheet number is not caught by value ("twelve of his eighteen": ${blind.total} flagged); sensors 4 and 5 and the review cover those`);
  const e6 = evaluateNumbers({sources: [{where: 'test', text: 'the blend misses by 0.0069'}], factsMd: facts});
  note(e6.total === 1, `a number that is a wrong rounding (0.0069 for 0.006847) is caught (${e6.total})`);

  // ---------------------------------------------------------------- sensor 3: duration
  say('\nSENSOR 3  duration (the cut is 180.0 s or shorter)');
  const D = evaluateDuration(mainComps);
  for (const r of D.rows) say(`  ${r.id}: ${r.seconds.toFixed(2)} s (limit ${r.max.toFixed(1)})`);
  note(D.total === 0, `duration reads zero (${D.total} over)`);
  say('  tests (planted defect):');
  const DF = evaluateDuration(fixComps.filter((c) => c.id === 'TooLong').map((c) => ({...c, id: 'Main3'})));
  note(DF.total === 1, `a 181 s cut is caught (${DF.total} over)`);
  say(`  margin: read at ${SLOW_PACE} words a second (Steve's line as ${OWN_LINE_WORDS} words), the script must still fit in ${MAX_S} s`);
  const slow = durationAtPace(SLOW_PACE);
  say(`  at ${SLOW_PACE} words a second: ${slow.toFixed(1)} s${TIMED_BY === 'recording' ? ' (recorded: the measured times above rule; shown for reference)' : ''}`);
  if (TIMED_BY !== 'recording') note(slow <= MAX_S, `the script fits at ${SLOW_PACE} words a second (${slow.toFixed(1)} s)`);
  const padded = LINES.map((l) => (l.id === 'o4' ? {...l, text: `${l.text} ${'word '.repeat(20).trim()}`} : l));
  note(durationAtPace(SLOW_PACE, padded) > MAX_S, `twenty more words would fail the ${SLOW_PACE} words a second margin (${durationAtPace(SLOW_PACE, padded).toFixed(1)} s)`);

  // ---------------------------------------------------------------- sensor 4: captions = script, generated files fresh
  say('\nSENSOR 4  captions = the spoken text of candidates/scouting/SCRIPT_DRAFT.md; NARRATION_3MIN.md and RECORDING_KIT.md fresh');
  const script = scriptSpoken(readFileSync(SCRIPT_PATH, 'utf8'));
  const caps = captionSpoken();
  const diff = firstDiff(script, caps);
  if (diff) say(`    first difference at ${diff.at}: script "${diff.script}" / captions "${diff.captions}"`);
  note(diff === null, `captions match the script word for word (${wordCount(caps)} words)`);
  note(renderNarrationMd() === readFileSync(NARRATION_PATH, 'utf8'), 'NARRATION_3MIN.md matches src/timeline.ts');
  note(renderKitMd() === readFileSync(KIT_PATH, 'utf8'), 'RECORDING_KIT.md matches src/timeline.ts');
  say('  tests (planted defects):');
  const edited = LINES.map((l) => (l.id === 'h4' ? {...l, text: l.text.replace('won', 'clearly won')} : l));
  note(firstDiff(script, captionSpoken(edited)) !== null, 'a caption edited without the script is caught');
  note(renderKitMd().replace('one command', 'two commands') !== readFileSync(KIT_PATH, 'utf8'), 'a stale RECORDING_KIT.md would be caught');

  // ---------------------------------------------------------------- sensor 5: the captured page shows the fact sheet's numbers
  say('\nSENSOR 5  captured page: the numbers the video points at, read from the page at capture time (public/captures/manifest.json)');
  const man = JSON.parse(readFileSync(join(root, 'public', 'captures', 'manifest.json'), 'utf8'));
  let n5 = 0;
  for (const [cap, want] of Object.entries(EXPECT)) {
    const p = textProblems(man.captures[cap].texts, want);
    n5 += p.length;
    for (const x of p) say(`    ${cap}: ${x}`);
    say(`  ${cap}: ${Object.values(want).flat().join(', ')}`);
  }
  note(n5 === 0, `every expected number is on the captured page (${n5} missing)`);
  say('  tests (planted defect):');
  const planted = {...man.captures.wong_card.texts, 'tracked-T2': man.captures.wong_card.texts['tracked-T2'].replace('11/18', '12/18')};
  note(textProblems(planted, EXPECT.wong_card).length === 1, 'a card showing 12/18 for 11/18 is caught');

  // ---------------------------------------------------------------- sensor 6: re-timing to a recording
  say('\nSENSOR 6  re-timing (checks/retime.mjs) on synthetic recordings with known line starts');
  const R = synthRecordingTest();
  note(R.maxErr <= 0.1, `line starts found within 0.1 s on a recording with breaths inside lines (worst ${R.maxErr.toFixed(3)} s over ${LINES.length} lines)`);
  note(R.okProblems === 0, `its timing passes the plausibility checks (${R.okProblems} problems)`);
  say('  tests (planted defects):');
  note(R.tooFewThrows, 'a recording with no pauses between lines stops with an error');
  const bad = {...R.times, h4: [R.times.h4[0], R.times.h4[0] + 0.5]};
  note(timingProblems(R.lines, bad).length > 0, 'a boundary that leaves a line at an impossible pace is flagged');
  const long = Object.fromEntries(Object.entries(R.times).map(([k, [a, b]]) => [k, [a * 1.1, b * 1.1]]));
  note(timingProblems(R.lines, long).some((p) => p.includes('over 180')), 'a recording that would push the cut past 180 s is flagged');
} finally {
  await browser.close();
  main.server.close();
  fix.server.close();
}

/** Writes WAVs of tone bursts (speech) and silence with known line starts, then runs the aligner on them. */
function synthRecordingTest() {
  const dir = join(homedir(), '.cache', 'wt-cup-basketball', 'retime-test');
  mkdirSync(dir, {recursive: true});
  const lines = LINES.map((l) => ({id: l.id, words: l.reserve ? 20 : wordCount(l.text), reserve: l.reserve, text: l.text}));
  const make = (betweenGap, file) => {
    const rate = 16000;
    const parts = [];
    const truth = {};
    let t = 0.6;
    parts.push([0.6, false]);
    lines.forEach((l, i) => {
      const len = l.words / 2.6;
      truth[l.id] = t;
      // speech with a 0.12 s dip about every second (too short to count as a pause) and, in every third line, a 0.3 s
      // breath mid-line; the dips are inside the line's time, so the pace is 2.6 words a second including them
      let done = 0;
      while (done < len) {
        const chunk = Math.min(0.9, len - done);
        parts.push([chunk, true]);
        done += chunk;
        if (done < len - 0.5) {
          const g = i % 3 === 0 && Math.abs(done - len / 2) < 0.5 ? 0.3 : 0.12;
          parts.push([g, false]);
          done += g;
        }
      }
      t += done;
      if (i < lines.length - 1) {
        parts.push([betweenGap, false]);
        t += betweenGap;
      }
    });
    parts.push([1.0, false]);
    const n = Math.round(parts.reduce((x, [d]) => x + d, 0) * rate);
    const buf = Buffer.alloc(44 + n * 2);
    buf.write('RIFF', 0);
    buf.writeUInt32LE(36 + n * 2, 4);
    buf.write('WAVEfmt ', 8);
    buf.writeUInt32LE(16, 16);
    buf.writeUInt16LE(1, 20);
    buf.writeUInt16LE(1, 22);
    buf.writeUInt32LE(rate, 24);
    buf.writeUInt32LE(rate * 2, 28);
    buf.writeUInt16LE(2, 32);
    buf.writeUInt16LE(16, 34);
    buf.write('data', 36);
    buf.writeUInt32LE(n * 2, 40);
    let k = 0;
    for (const [d, on] of parts) {
      const m = Math.round(d * rate);
      for (let j = 0; j < m && k < n; j++, k++) {
        const v = on ? 0.3 * Math.sin((2 * Math.PI * 180 * k) / rate) * (0.6 + 0.4 * Math.sin((2 * Math.PI * 4 * k) / rate)) : 0;
        buf.writeInt16LE(Math.round(v * 32767), 44 + k * 2);
      }
    }
    writeFileSync(file, buf);
    return {truth, total: n / rate};
  };
  const good = join(dir, 'paused.wav');
  const {truth, total} = make(0.55, good);
  const times = alignByPauses(lines, silences(good), total);
  let maxErr = 0;
  for (const l of lines) maxErr = Math.max(maxErr, Math.abs(times[l.id][0] - truth[l.id]));
  const flat = join(dir, 'no_pauses.wav');
  const f = make(0.1, flat);
  let tooFewThrows = false;
  try {
    alignByPauses(lines, silences(flat), f.total);
  } catch {
    tooFewThrows = true;
  }
  return {maxErr, times, lines, okProblems: timingProblems(lines, times).length, tooFewThrows};
}

say(`\n${problems.length === 0 ? 'ALL CHECKS PASS' : `FAILED: ${problems.length}`} (${((Date.now() - t0) / 1000).toFixed(0)} s)`);
process.exit(problems.length === 0 ? 0 : 1);
