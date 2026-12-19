// The narration, line by line, and when each line is on screen. The captions show exactly these lines; NARRATION_3MIN.md
// and RECORDING_KIT.md's table are generated from them (`npm run narration`). The text is the draft script
// (candidates/scouting/SCRIPT_DRAFT.md); when Steve edits his script, he edits the lines here too (one place).
//
// Timing: every scene beat is tied to a line (`at('h6')`), never to a clock time, so re-timing the cut to a recording
// only replaces the line times. Before a recording exists the lines are timed at PACE words a second; after
// `npm run retime`, src/recorded.ts holds the measured start and end of each line and wins.
import {RECORDED} from './recorded.ts';

export type Section = 'what' | 'why' | 'how' | 'open';
export interface Line {
  id: string;
  section: Section;
  text: string;
  /** Seconds to hold for a line that is not written yet (Steve's own). */
  reserve?: number;
}

export const SECTION_TITLES: Record<Section, string> = {
  what: 'What I did',
  why: 'Why this problem',
  how: 'How I approached it',
  open: "What it means, and what's open",
};

export const LINES: Line[] = [
  // 1. What I did
  {id: 'w1', section: 'what', text: "This is a scouting report on Dreamland Gran Canaria, from Spain's ACB,"},
  {id: 'w2', section: 'what', text: "built from what a club would have: two games of SkillCorner tracking, and every player's season totals."},
  {id: 'w3', section: 'what', text: "Each dot is a player's usual half-court spot."},
  {id: 'w4', section: 'what', text: "In two games, Isaiah Wong's spot is the right corner."},
  {id: 'w5', section: 'what', text: 'His season shots are mostly elsewhere. Seventy-one in the restricted area, fifteen corner threes.'},
  {id: 'w6', section: 'what', text: 'Click a tracked number: its plays open,'},
  {id: 'w7', section: 'what', text: 'each replayed from the tracking.'},
  // 2. Why this problem
  {id: 'y1', section: 'why', text: 'Two games is a small sample.'},
  {id: 'y2', section: 'why', text: 'Wong drove left on eleven of his eighteen tracked drives. His season says forty-nine percent.'},
  {id: 'y3', section: 'why', text: 'Why show the two games at all? A scout watches plays, and the season is the answer key for how far they speak for him.'},
  {id: 'y4', section: 'why', text: 'How far should a small-sample number be pulled toward the league average?'},
  {id: 'y5', section: 'why', text: "I wanted to build a scouting report that was as transparent about what we don't know as it was about what we do."},
  // 3. How I approached it
  {id: 'h1', section: 'how', text: 'I wrote the test before seeing any result.'},
  {id: 'h2', section: 'how', text: 'Every player in all ten games, six tendencies, scored against his untracked season games. Most played one game.'},
  {id: 'h3', section: 'how', text: 'Three estimates compete: his raw number, the league average, and a blend.'},
  {id: 'h4', section: 'how', text: 'Overall the blend won, across eight hundred and twenty-six pairs,'},
  {id: 'h5', section: 'how', text: 'and a separate run recreated every number.'},
  {id: 'h6', section: 'how', text: 'It varies by tendency. For three-point share, the blend roughly halves the error,'},
  {id: 'h7', section: 'how', text: 'and his own number gets half the weight after about four shots.'},
  {id: 'h8', section: 'how', text: 'For drive direction and endings, a game or two is close to noise.'},
  {id: 'h9', section: 'how', text: 'Half the weight takes around twenty to a hundred drives. Nobody here has over twenty-seven.'},
  {id: 'h10', section: 'how', text: "With eighteen, his card shows fifty-five percent: his sixty-one pulled toward the league's fifty-two."},
  {id: 'h11', section: 'how', text: "One miss was mine. My pick-and-roll count took every pick; SkillCorner's notes say the season file counts only direct ones."},
  {id: 'h12', section: 'how', text: 'I found it after the run. The registered result keeps my count; the page uses direct picks.'},
  // 4. What it means, and what's open
  {id: 'o1', section: 'open', text: 'For a two-game card, show the counts, blend drive tendencies hard, trust shooting mix and pick drives sooner.'},
  {id: 'o2', section: 'open', text: "The labels are SkillCorner's model outputs, the gain sits in players with few actions,"},
  {id: 'o3', section: 'open', text: 'and the defence has no season data.'},
  {id: 'o4', section: 'open', text: "It's all open. A few commands rebuild data, study and page,"},
  {id: 'o5', section: 'open', text: "and another league's season totals would refit the blend."},
  {id: 'o7', section: 'open', text: 'Scouting should say what a player does, and how much evidence backs it.'},
];

export const PACE = 2.5; // words a second (the football cut's measured pace)
export const LEAD = 0.4; // silence before the first line
export const GAP = 0.25; // between lines
export const SECTION_GAP = 0.5; // between sections
export const TAIL = 1.6; // after the last line
export const MAX_S = 180.0; // competition limit

export const wordCount = (s: string) => s.trim().split(/\s+/).length;

/** Provisional times: each line lasts its words / pace (or its reserve), with gaps between lines and sections. */
export function provisional(lines: Line[] = LINES, pace: number = PACE): Record<string, [number, number]> {
  const out: Record<string, [number, number]> = {};
  let t = LEAD;
  lines.forEach((l, i) => {
    if (i > 0) t += lines[i - 1].section === l.section ? GAP : SECTION_GAP;
    const d = l.reserve ?? wordCount(l.text) / pace;
    out[l.id] = [round2(t), round2(t + d)];
    t += d;
  });
  return out;
}
const round2 = (x: number) => Math.round(x * 100) / 100;

/** A slower read than PACE: the margin the script must keep (blind check, 2026-12-05). */
export const SLOW_PACE = 2.3;
export const OWN_LINE_WORDS = 20; // Steve's own line, read at the same pace in this check
/** Cut length if every line, Steve's own included (OWN_LINE_WORDS), is read at `pace`, with the same gaps and tail. */
export function durationAtPace(pace: number, lines: Line[] = LINES): number {
  const asRead = lines.map((l) => (l.reserve ? {...l, reserve: OWN_LINE_WORDS / pace} : l));
  const tt = provisional(asRead, pace);
  return Math.max(...asRead.map((l) => tt[l.id][1])) + TAIL;
}

const recordedComplete = LINES.every((l) => RECORDED.lines[l.id]);
export const TIMED_BY: 'recording' | 'provisional' = recordedComplete ? 'recording' : 'provisional';
export const TIMES: Record<string, [number, number]> = recordedComplete ? RECORDED.lines : provisional();

export const at = (id: string): number => {
  const v = TIMES[id];
  if (!v) throw new Error(`no line ${id}`);
  return v[0];
};
export const endOf = (id: string): number => TIMES[id][1];

const lastEnd = Math.max(...LINES.map((l) => TIMES[l.id][1]));
export const DURATION_S = Math.ceil((lastEnd + TAIL) * 30) / 30;
export const SECTION_START: Record<Section, number> = {
  what: 0,
  why: at('y1') - SECTION_GAP / 2,
  how: at('h1') - SECTION_GAP / 2,
  open: at('o1') - SECTION_GAP / 2,
};
