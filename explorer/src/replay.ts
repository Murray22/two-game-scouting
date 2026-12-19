// The pure parts of the replay: which part of the court is shown, where a foot lands on the screen, a possession's live frames and cuts, one
// step of playback, and where the name labels go. No DOM, no drawing. Ported from the GameVibe site's basketball explorer
// (site/src/basketball/explorer/replay.ts), the author's own code, reused under this repository's MIT licence.
// Changes: made-basket banners and the event objects are dropped (the page opens a possession at a frame), every possession is normalised so
// the attacked basket is on the left (scouting.normalise: the possession's leftHoop), and the clip comes from this build's replay export.
import { HALF, WIDTH } from './court'
import type { Break, Side, Tracks } from './track'

export const FPS = 25
export const HOLD_MS = 800
export const SUB_HOLD_MS = 600
/** The court's margin on every side, feet. The original's 1.6 cut off inbounders and players who step out behind the baseline; at 3.2, 0.31 percent of the
 *  player positions in the four games' kept frames (3,330 of 1,067,930, measured from the packed tracks) still fall outside the stage and are cut by its edge. */
export const PAD = 3.2
/** The attacking half's right edge (normalised feet): a little past the half-court line, so a player stepping over it stays on screen. */
export const ATTACK_HALF_EDGE = 8

export interface RPossession {
  id: string; f0: number; f1: number; period: number; leftHoop: boolean; team: Side; offTeamId: number
  clock0: number; clock1: number; outcome: string; pts: number; start: string
}
export interface ReplayGame {
  game: number; date: string; fps: number; tailFrames: number; periods: number[]; ballNote: string; credit: string
  home: { id: number; name: string; score: number }; away: { id: number; name: string; score: number }
  homeAttacksLeft: Record<string, boolean>
  lineups: number[][][]
  players: Record<string, { cid: number; jersey: string; name: string; team: Side }>
  possessions: RPossession[]
}

/** scouting.normalise: the possession's attacked basket goes to negative x. */
export const normalise = (x: number, y: number, leftHoop: boolean): [number, number] => (leftHoop ? [x, y] : [-x, -y])

export interface View { x0: number; x1: number; half: boolean }
/** Full court or the attacking half (the left one: every possession is normalised). `zoom` is the viewer's choice; null = automatic (half on a narrow container or when play stays in one half). */
export function chooseView(width: number, oneHalf: boolean, zoom: 'half' | 'full' | null): View {
  const half = zoom === null ? (width < 440 || oneHalf) : zoom === 'half'
  return half ? { x0: -HALF - PAD, x1: ATTACK_HALF_EDGE, half: true } : { x0: -HALF - PAD, x1: HALF + PAD, half: false }
}
export const scaleFor = (view: View, w: number): number => w / (view.x1 - view.x0)
export function stageSize(view: View, avail: number, maxH: number = Infinity): { w: number; h: number } {
  const vw = view.x1 - view.x0, vh = WIDTH + 2 * PAD
  const w = Math.max(120, Math.min(avail, maxH * vw / vh))
  return { w, h: Math.round(w * vh / vw) }
}
/** Normalised tracking feet to screen px for a stage `w` px wide. */
export function project(view: View, w: number, x: number, y: number): [number, number] {
  const s = scaleFor(view, w)
  return [(x - view.x0) * s, (WIDTH / 2 + PAD + y) * s]
}

export interface Clip { poss: RPossession; f0: number; f1: number; live: number[]; gaps: Break[] }
/** The live frames and cuts of a possession's clip, or null when the period has no tracking for it. */
export function buildClip(tracks: Tracks, poss: RPossession): Clip | null {
  const rg = tracks.range(poss.period)
  if (!rg) return null
  const f0 = Math.max(poss.f0, rg[0]), f1 = Math.min(poss.f1, rg[1])
  return { poss, f0, f1, live: tracks.liveFrames(poss.period, f0, f1), gaps: tracks.breaks(poss.period, f0, f1) }
}
/** Index of the last live frame at or before f. */
export function idxOf(live: number[], f: number): number {
  if (!live.length) return 0
  let lo = 0, hi = live.length - 1
  if (f <= live[0]) return 0
  while (lo < hi) { const m = (lo + hi + 1) >> 1; if (live[m] <= f) lo = m; else hi = m - 1 }
  return lo
}
/** The live-frame index a clip opens on: `lead` frames (25 = 1 s) before the frame asked for, never before the possession's start. */
export const entryIdx = (clip: Clip, frame: number, lead: number): number => idxOf(clip.live, Math.max(clip.poss.f0, frame - lead))

export interface Hold { a: number; b: number; kind: 'dead' | 'sub'; until: number }
export interface PlayState { cur: number; hold: Hold | null; last: number; speed: number }
export interface StepResult { cur: number; hold: Hold | null; last: number; ended: boolean }

/** One animation tick at time `ts` (ms). Playback runs at FPS x speed, stops at each cut for a moment (a substitution or a dead ball) and ends on the last live frame. */
export function stepPlayback(p: PlayState, ts: number, clip: Clip): StepResult {
  const { live, gaps } = clip
  let { cur, hold, last } = p
  if (hold) {
    if (ts >= hold.until) { cur = hold.b; hold = null; last = ts }          // time spent holding is not playing time
    return { cur, hold, last, ended: false }
  }
  if (last) {
    const end = live[live.length - 1]
    let nc = Math.min(end, cur + (ts - last) / 1000 * FPS * p.speed)
    for (const g of gaps) {
      if (cur <= g.a && nc > g.a) { nc = g.a; hold = { a: g.a, b: g.b, kind: g.kind, until: ts + (g.kind === 'sub' ? SUB_HOLD_MS : HOLD_MS) }; break }
    }
    cur = nc
    if (!hold && cur >= end) return { cur, hold, last: ts, ended: true }
  }
  return { cur, hold, last: ts, ended: false }
}

/** Tick marks along the scrubber: where each dead ball and each marked event falls, as a 0..1 position over the live frames. */
export function tickPositions(clip: Clip, marks: { id: string; frame: number }[]): { dead: number[]; events: { id: string; p: number }[] } {
  const den = Math.max(1, clip.live.length - 1)
  return {
    dead: clip.gaps.filter((g) => g.kind === 'dead').map((g) => (g.i + 0.5) / den),
    events: marks.filter((m) => m.frame >= clip.live[0] && m.frame <= clip.live[clip.live.length - 1]).map((m) => ({ id: m.id, p: idxOf(clip.live, m.frame) / den })),
  }
}

export interface Dot { x: number; y: number; r: number; label: string; id: number; inv: boolean; stub: boolean }
export interface PlacedLabel { id: number; text: string; cx: number; cy: number }
/** Surname labels: every dot with Names on, otherwise the highlighted player. Nudged apart so none overlap. `measure` returns a label's width in px. */
export function placeLabels(dots: Dot[], names: boolean, w: number, h: number, nameOf: (id: number) => string, measure: (t: string) => number): PlacedLabel[] {
  const want = dots.filter((d) => names || d.inv).sort((a, b) => ((b.inv ? 1 : 0) - (a.inv ? 1 : 0)) || (a.y - b.y))
  const placed: { x0: number; x1: number; y0: number; y1: number }[] = [], out: PlacedLabel[] = []
  want.forEach((d) => {
    const nm = nameOf(d.id), wd = measure(nm) + 4, ht = 15
    const offs = [[0, -d.r - 9], [0, d.r + 9], [d.r + wd / 2 + 3, 0], [-d.r - wd / 2 - 3, 0], [0, -d.r - 25], [0, d.r + 25], [d.r + wd / 2 + 3, -16], [-d.r - wd / 2 - 3, 16]]
    let pick: { cx: number; cy: number; box: { x0: number; x1: number; y0: number; y1: number } } | null = null
    for (let i = 0; i < offs.length && !pick; i++) {
      const cx = d.x + offs[i][0], cy = d.y + offs[i][1]
      const box = { x0: cx - wd / 2, x1: cx + wd / 2, y0: cy - ht / 2, y1: cy + ht / 2 }
      if (box.x0 < 0 || box.x1 > w || box.y0 < 0 || box.y1 > h) continue
      const hit = placed.some((o) => !(box.x1 < o.x0 || box.x0 > o.x1 || box.y1 < o.y0 || box.y0 > o.y1)) ||
        dots.some((o) => o !== d && Math.abs(o.x - cx) < wd / 2 + o.r && Math.abs(o.y - cy) < ht / 2 + o.r)
      if (!hit) pick = { cx, cy, box }
    }
    if (!pick) {
      const cx2 = Math.min(w - wd / 2, Math.max(wd / 2, d.x)), cy2 = Math.min(h - 8, Math.max(8, d.y - d.r - 9))
      pick = { cx: cx2, cy: cy2, box: { x0: cx2 - wd / 2, x1: cx2 + wd / 2, y0: cy2 - ht / 2, y1: cy2 + ht / 2 } }
    }
    placed.push(pick.box)
    out.push({ id: d.id, text: nm, cx: pick.cx, cy: pick.cy })
  })
  return out
}

export const shotClockText = (sc: number | null, clock: number): string => (sc === null ? '' : (sc <= 0.05 && clock < 24 ? 'shot clock off' : `shot clock ${sc.toFixed(1)}`))
export const cameraText = (saw: number): string => `players on screen: ${saw} of 10` + (saw < 10 ? ` (${10 - saw} estimated)` : '')
/** Whether every player in this (normalised) frame is in the attacking half, so the replay opens zoomed to it (tested over the whole clip). The original opens on whichever half play
 *  stays in; here the attacking half is always the left one, so a frame with everyone in the backcourt opens on the full court instead. */
export const inAttackingHalf = (players: { x: number }[]): boolean => players.every((p) => p.x <= ATTACK_HALF_EDGE - 2)
