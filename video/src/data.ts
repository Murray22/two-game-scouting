// Typed views of the data the video draws (written into public/data by `npm run data`; never committed).
import studyJson from '../public/data/study.json';
import capturesJson from '../public/data/captures.json';

export interface Box {
  x: number;
  y: number;
  w: number;
  h: number;
}
export interface MetricRow {
  raw: string;
  league: string;
  blend: string;
  pctOfBest: string;
  best: 'raw' | 'league';
  m: string;
  unit: string;
  kept: string;
}
export interface MInterval {
  m: string;
  lo: string;
  hi: string;
  maxN: string;
}
export interface Study {
  metrics: Record<'T1' | 'T2' | 'T3' | 'T4' | 'T5' | 'T6' | 'T6d', MetricRow>;
  /** POST HOC 95% bootstrap intervals on m (reports/two_game_m_intervals_and_fouled_output.txt). */
  ci: Record<'T1' | 'T2' | 'T3' | 'T4' | 'T5' | 'T6', MInterval>;
  D: {value: string; lo: string; hi: string; mde: string; verdict: string; pairs: string; players: string; games: string};
  team: {breogan: string; zaragoza: string; dreamland: string};
  flaw: {season: string; trackedAll: string; trackedDirect: string; players: string};
  games: {rostered: string; one: string; two: string};
  wong: {tracked: [number, number]; season: [number, number]; m: number; L: number; rawPct: number; seasonPct: number; leaguePct: number; blendPct: number};
}
export interface Capture {
  file: string;
  boxes: Record<string, Box | null>;
  texts: Record<string, string>;
}
export interface Captures {
  view: {width: number; height: number; scale: number};
  team: number;
  player: string;
  captures: Record<'page_off' | 'wong_card' | 'wong_zones' | 'wong_t2_plays' | 'replay_open' | 'page_def', Capture>;
  replay: {dir: string; frames: number; fps: number; svg: Box; head: string};
}

export const study = studyJson as unknown as Study;
export const caps = capturesJson as unknown as Captures;

/** A box the capture recorded; the cut fails loudly if one is missing, rather than pointing at nothing. */
export const boxOf = (cap: keyof Captures['captures'], key: string): Box => {
  const b = caps.captures[cap].boxes[key];
  if (!b) throw new Error(`capture ${cap} has no box ${key}`);
  return b;
};
/** Display rounding of a number string to d decimals, half up (for the chart labels). */
export const fixed = (s: string, d: number): string => (Math.round(Number(s) * 10 ** d + 1e-9) / 10 ** d).toFixed(d);
