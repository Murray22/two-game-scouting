// Sensor 2: numbers. Every numeric token in the rendered text, the captions and the narration must map to a value in
// candidates/scouting/FACT_SHEET.md (its table rows' fact and value cells, and the disclosure list), allowing display
// rounding (0.1877 shown as 0.188). Number words are read too, compounds included ("eight hundred and twenty-six" = 826,
// "seventy-one" = 71). A bare "one" is a pronoun and is ignored. Adapted from the football entry's numbers sensor
// (analytics-cup-football/video/checks/numbers.mjs, the author's own code, MIT); the claims source and the word parser are new.
import {readFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {dirname, join} from 'node:path';

const here = dirname(fileURLToPath(import.meta.url));
export const FACTS_PATH = join(here, '..', '..', 'candidates', 'scouting', 'FACT_SHEET.md');

// The explicit, minimal allow-list of numbers that are not in the fact sheet as shown. Printed on every run.
export const ALLOW_STRINGS = [];
export const ROUNDED_INTEGERS = [
  {shown: 4, claim: '"about four shots" (and drives): m 4.187 for three-point share, 3.645 for pick drives (FACT_SHEET: 4.2 shots, 3.6 drives)'},
  {shown: 20, claim: '"around twenty to a hundred drives": the post hoc 95% intervals on m for drive direction and endings run 17.5 to 109.7 (FACT_SHEET: 17.5, 20.1, 23.1 to 100.0, 100.2, 109.7)'},
  {shown: 100, claim: '"around twenty to a hundred drives": as above'},
];

const UNITS = {zero: 0, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10, eleven: 11, twelve: 12, thirteen: 13, fourteen: 14, fifteen: 15, sixteen: 16, seventeen: 17, eighteen: 18, nineteen: 19};
const TENS = {twenty: 20, thirty: 30, forty: 40, fifty: 50, sixty: 60, seventy: 70, eighty: 80, ninety: 90};
const ALL = ['one', ...Object.keys(UNITS), ...Object.keys(TENS), 'hundred', 'thousand'];
// a run of number words joined by spaces, hyphens or "and"
const WORD_RUN = new RegExp(`\\b(?:${ALL.join('|')})(?:(?:[\\s-]+|\\s+and\\s+)(?:${ALL.join('|')}))*\\b`, 'gi');
const NUM_RE = /\d[\d,]*(?:\.\d+)?/g;

/** Value of a run of number words ("eight hundred and twenty-six" -> 826), or null for a bare "one". */
export function wordValue(run) {
  const parts = run.toLowerCase().split(/[\s-]+/).filter((w) => w && w !== 'and');
  if (parts.length === 1 && parts[0] === 'one') return null;
  let total = 0;
  let cur = 0;
  for (const w of parts) {
    if (w === 'one') cur += 1;
    else if (w in UNITS) cur += UNITS[w];
    else if (w in TENS) cur += TENS[w];
    else if (w === 'hundred') cur = (cur || 1) * 100;
    else if (w === 'thousand') {
      total += (cur || 1) * 1000;
      cur = 0;
    }
  }
  return total + cur;
}

const decimalsOf = (tok) => (tok.includes('.') ? tok.split('.')[1].length : 0);
const toNumber = (tok) => Number(tok.replace(/,/g, ''));

/** Numeric tokens of a string: {raw, value, decimals, kind}. Allow-listed strings are removed first. */
export function tokens(text) {
  let t = text;
  for (const a of ALLOW_STRINGS) t = t.split(a.text).join(' ');
  const out = [];
  for (const m of t.matchAll(NUM_RE)) {
    const raw = m[0].replace(/,$/, '');
    out.push({raw, value: toNumber(raw), decimals: decimalsOf(raw), kind: 'digits'});
  }
  for (const m of t.matchAll(WORD_RUN)) {
    const v = wordValue(m[0]);
    if (v !== null) out.push({raw: m[0], value: v, decimals: 0, kind: 'word'});
  }
  return out;
}

/** The fact sheet's numbers: the first two cells (fact, value) of every table row with 4+ cells, and the disclosure list.
 *  Source cells hold line numbers and commit ids, which would let almost any small integer through, so they never count. */
export function claimValues(md) {
  const out = [];
  let inDisclosures = false;
  for (const line of md.split('\n')) {
    if (line.startsWith('## ')) inDisclosures = line.startsWith('## Disclosures');
    if (line.startsWith('|')) {
      const cells = line.split('|').slice(1, -1);
      if (cells.length < 4 || /^\s*-+\s*$/.test(cells[0])) continue;
      for (const t of tokens(`${cells[0]} ${cells[1]}`.replace(/`[^`]*`/g, ' '))) out.push({value: t.value, decimals: t.decimals});
    } else if (inDisclosures && /^\s*[-*] |^ {2}\S/.test(line)) {
      for (const t of tokens(line.replace(/`[^`]*`/g, ' ').replace(/\([^)]*:\d[^)]*\)/g, ' '))) out.push({value: t.value, decimals: t.decimals});
    }
  }
  return out;
}

function roundHalfUp(value, d) {
  const f = 10 ** d;
  return Math.floor(value * f + 0.5 + 1e-9) / f;
}

export function maps(token, claims) {
  const v = token.value;
  if (token.decimals === 0) {
    if (claims.some((c) => c.value === v)) return true;
    return ROUNDED_INTEGERS.some((r) => r.shown === v);
  }
  return claims.some((c) => Math.abs(roundHalfUp(c.value, token.decimals) - v) < 1e-9);
}

/** inputs: {sources: {where, text}[], factsMd} -> violations */
export function evaluateNumbers({sources, factsMd}) {
  const claims = claimValues(factsMd);
  const bad = [];
  let checked = 0;
  for (const {where, text} of sources) {
    for (const tok of tokens(text)) {
      checked++;
      if (!maps(tok, claims)) bad.push({where, token: tok.raw, in: text.slice(0, 90)});
    }
  }
  return {checked, total: bad.length, bad, claimCount: claims.length};
}

export const readFacts = () => readFileSync(FACTS_PATH, 'utf8');
