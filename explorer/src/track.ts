// Decodes the packed tracking files and answers frameAt(period, frame). Ported from the GameVibe site's basketball explorer
// (site/src/basketball/explorer/track.ts), the author's own code, reused under this repository's MIT licence.
// Changes: a class that holds one game (the original is a module singleton for the page's one game), the game's lineups passed in
// instead of read from a global, and the ball's "seen" flag (mask bit 10, written by scripts/replay_pack.py) on every frame.
// Layout (little-endian): n x Int32 frameIdx, then n x 27 x Int16 rows:
// [0] clock*10, [1] shot clock*10 (-32768 none), [2] lineup index, [3] detected bitmask (bits 0-9 players, bit 10 ball),
// [4..23] ten players (x*10, y*10), [24..26] ball x, y, z *10. Slots 0-4 are lineups[lineup][0] (home), 5-9 are lineups[lineup][1] (away).
export type Side = 'H' | 'A'
export interface PackedPeriod { b64: string; n: number; stride: number; fps: number }
export interface TrackPlayer { id: number; team: Side; x: number; y: number; detected: boolean }
export interface TrackFrame {
  f: number; clock: number; shotClock: number | null; gap: boolean; sub: boolean; players: TrackPlayer[]
  ball: { x: number; y: number; z: number; seen: boolean } | null
}
export interface Break { a: number; b: number; kind: 'dead' | 'sub'; i: number }
interface Decoded { n: number; stride: number; fps: number; idx: Int32Array; rows: Int16Array }

const NONE = -32768, STRIDE = 27
export const GAP_FRAMES = 25
const lerp = (a: number, b: number, t: number): number => a + (b - a) * t

function b64ToBytes(b64: string): Uint8Array {
  const bin = atob(b64), out = new Uint8Array(bin.length)
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i)
  return out
}

export class Tracks {
  private packed = new Map<number, PackedPeriod>()
  private cache = new Map<number, Decoded>()
  constructor(private lineups: number[][][]) {}

  register(period: number, data: PackedPeriod): void { this.packed.set(period, data); this.cache.delete(period) }
  ready(period: number): boolean { return this.packed.has(period) }

  decode(period: number): Decoded | null {
    const hit = this.cache.get(period)
    if (hit) return hit
    const t = this.packed.get(period)
    if (!t) return null
    const bytes = b64ToBytes(t.b64), n = t.n, stride = t.stride || STRIDE, buf = bytes.buffer as ArrayBuffer
    const d: Decoded = { n, stride, fps: t.fps, idx: new Int32Array(buf, 0, n), rows: new Int16Array(buf, n * 4, n * stride) }
    this.cache.set(period, d)
    return d
  }

  range(period: number): [number, number] | null {
    const d = this.decode(period)
    return d && d.n ? [d.idx[0], d.idx[d.n - 1]] : null
  }

  private playersFor(d: Decoded, i: number, j: number, t: number): TrackPlayer[] {
    const r = d.rows, a = i * d.stride, b = j * d.stride
    const nearer = t < 0.5 ? a : b
    const same = r[a + 2] === r[b + 2]
    const lu = this.lineups[r[nearer + 2]]
    const mask = r[nearer + 3]
    const out: TrackPlayer[] = []
    for (let s = 0; s < 10; s++) {
      const x = same ? lerp(r[a + 4 + 2 * s], r[b + 4 + 2 * s], t) / 10 : r[nearer + 4 + 2 * s] / 10
      const y = same ? lerp(r[a + 5 + 2 * s], r[b + 5 + 2 * s], t) / 10 : r[nearer + 5 + 2 * s] / 10
      out.push({ id: s < 5 ? lu[0][s] : lu[1][s - 5], team: s < 5 ? 'H' : 'A', x, y, detected: ((mask >> s) & 1) === 1 })
    }
    return out
  }

  frameAt(period: number, fr: number): TrackFrame | null {
    const d = this.decode(period)
    if (!d || !d.n || typeof fr !== 'number' || isNaN(fr)) return null
    if (fr < d.idx[0] || fr > d.idx[d.n - 1]) return null
    let lo = 0, hi = d.n - 1
    while (lo < hi) { const mid = (lo + hi + 1) >> 1; if (d.idx[mid] <= fr) lo = mid; else hi = mid - 1 }
    let i = lo, j = Math.min(i + 1, d.n - 1)
    const fi = d.idx[i], fj = d.idx[j]
    const exact = fi === fr || i === j
    const sub0 = !exact && d.rows[i * d.stride + 2] !== d.rows[j * d.stride + 2]
    let t = exact ? 0 : (fr - fi) / (fj - fi)
    const gap = !exact && (fj - fi) > GAP_FRAMES
    // in a gap do not slide players across dead time: show the nearer kept frame
    if (gap) { if (t >= 0.5) i = j; j = i; t = 0 }
    const sub = sub0 && !gap
    if (sub) { if (t >= 0.5) i = j; j = i; t = 0 }
    const r = d.rows, a = i * d.stride, b = j * d.stride
    const clock = lerp(r[a], r[b], t) / 10
    const nr = t < 0.5 ? a : b                                     // the shot clock resets by jumps: never interpolated
    const sc = r[nr + 1] === NONE ? null : r[nr + 1] / 10
    const seen = ((r[nr + 3] >> 10) & 1) === 1
    let ball: TrackFrame['ball'] = null
    if (r[a + 24] !== NONE && r[b + 24] !== NONE) ball = { x: lerp(r[a + 24], r[b + 24], t) / 10, y: lerp(r[a + 25], r[b + 25], t) / 10, z: lerp(r[a + 26], r[b + 26], t) / 10, seen }
    else if (r[nr + 24] !== NONE) ball = { x: r[nr + 24] / 10, y: r[nr + 25] / 10, z: r[nr + 26] / 10, seen }
    return { f: fr, clock, shotClock: sc, gap, sub, players: this.playersFor(d, i, j, t), ball }
  }

  private lowerBound(d: Decoded, f0: number): number {
    let lo = 0, hi = d.n
    while (lo < hi) { const m = (lo + hi) >> 1; if (d.idx[m] < f0) lo = m + 1; else hi = m }
    return lo
  }

  /** Kept frames in [f0, f1], ascending. */
  liveFrames(period: number, f0: number, f1: number): number[] {
    const d = this.decode(period), out: number[] = []
    if (!d) return out
    for (let i = this.lowerBound(d, f0); i < d.n && d.idx[i] <= f1; i++) out.push(d.idx[i])
    return out
  }

  /** Cuts between consecutive kept frames in [f0, f1]: 'dead' (more than GAP_FRAMES apart) or 'sub' (the lineup changed). */
  breaks(period: number, f0: number, f1: number): Break[] {
    const d = this.decode(period), out: Break[] = []
    if (!d) return out
    const live = this.liveFrames(period, f0, f1), lo = this.lowerBound(d, f0)
    for (let k = 0; k + 1 < live.length; k++) {
      const i = lo + k
      if (live[k + 1] - live[k] > GAP_FRAMES) out.push({ a: live[k], b: live[k + 1], kind: 'dead', i: k })
      else if (d.rows[i * d.stride + 2] !== d.rows[(i + 1) * d.stride + 2]) out.push({ a: live[k], b: live[k + 1], kind: 'sub', i: k })
    }
    return out
  }

  /** How many of the 10 players the camera saw (detected flag) in the nearer kept frame; null outside the range. */
  cameraSaw(period: number, fr: number): number | null {
    const d = this.decode(period)
    if (!d || !d.n || isNaN(fr) || fr < d.idx[0] || fr > d.idx[d.n - 1]) return null
    let lo = 0, hi = d.n - 1
    while (lo < hi) { const mid = (lo + hi + 1) >> 1; if (d.idx[mid] <= fr) lo = mid; else hi = mid - 1 }
    const j = Math.min(lo + 1, d.n - 1)
    const i = (fr - d.idx[lo]) <= (d.idx[j] - fr) ? lo : j
    const m = d.rows[i * d.stride + 3]
    let n = 0
    for (let s = 0; s < 10; s++) n += (m >> s) & 1
    return n
  }
}
