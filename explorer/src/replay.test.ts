import { existsSync, readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'
import { HALF } from './court'
import { buildClip, chooseView, entryIdx, idxOf, inAttackingHalf, normalise, placeLabels, project, scaleFor, stageSize, stepPlayback, tickPositions, FPS, PAD, type ReplayGame } from './replay'
import { Tracks, type PackedPeriod } from './track'

const DATA = resolve(__dirname, '../public/data/replay/114086')
const have = existsSync(resolve(DATA, 'game.json'))
const read = <T,>(f: string): T => JSON.parse(readFileSync(resolve(DATA, f), 'utf8'))

describe('replay geometry', () => {
  it('normalise puts the attacked basket on the left: a left-hoop possession is unchanged, the other is turned half a revolution', () => {
    expect(normalise(-40, 3, true)).toEqual([-40, 3])
    expect(normalise(40, 3, false)).toEqual([-40, -3])
  })
  it('the attacking half is the left one and the full court is symmetric', () => {
    const half = chooseView(800, true, null), full = chooseView(800, false, null)
    expect(half).toMatchObject({ half: true, x0: -HALF - PAD })
    expect(half.x1).toBeLessThan(full.x1)
    expect(full).toMatchObject({ half: false, x0: -HALF - PAD, x1: HALF + PAD })
    expect(chooseView(300, false, null).half).toBe(true)          // a narrow container opens on the half
    expect(chooseView(800, true, 'full').half).toBe(false)         // the viewer's choice wins
  })
  it('project maps the view\'s left edge to 0 and centre court to the middle of the stage', () => {
    const v = chooseView(800, false, null)
    expect(project(v, 800, v.x0, 0)[0]).toBe(0)
    expect(project(v, 920, 0, 0)[0]).toBeCloseTo(460, 5)
    const { w, h } = stageSize(v, 1000, 300)
    expect(h).toBeLessThanOrEqual(300)
    expect(project(v, w, 0, 0)[1]).toBeCloseTo(h / 2, 0)
    expect(scaleFor(v, w)).toBeCloseTo(w / (v.x1 - v.x0), 9)
  })
  it('a replay opens on the attacking half only when everyone is in it; a backcourt frame opens on the full court', () => {
    expect(inAttackingHalf([{ x: -30 }, { x: 3 }, { x: 5 }])).toBe(true)
    expect(inAttackingHalf([{ x: 20 }, { x: 30 }])).toBe(false)
    expect(inAttackingHalf([{ x: -30 }, { x: 12 }])).toBe(false)
    expect(chooseView(800, true, null).x1).toBeGreaterThan(5)       // the half view shows what the rule lets through
  })
  it('labels never overlap each other', () => {
    const dots = [0, 1, 2].map((i) => ({ x: 100 + i * 6, y: 100, r: 9, label: 'Name', id: i, inv: true, stub: false }))
    const out = placeLabels(dots, true, 400, 200, () => 'Surname', () => 50)
    expect(out.length).toBe(3)
    for (let i = 0; i < 3; i++) for (let j = i + 1; j < 3; j++) expect(Math.abs(out[i].cx - out[j].cx) >= 50 || Math.abs(out[i].cy - out[j].cy) >= 15).toBe(true)
  })
})

describe('playback', () => {
  const clip = { poss: { f0: 100, f1: 400, period: 1 }, f0: 100, f1: 400, live: [100, 103, 106, 109, 300, 303], gaps: [{ a: 109, b: 300, kind: 'dead' as const, i: 3 }] } as unknown as Parameters<typeof stepPlayback>[2]
  it('frames advance at FPS x speed, stop at a dead ball for its hold, then resume at the far side', () => {
    let st = { cur: 100, hold: null as ReturnType<typeof stepPlayback>['hold'], last: 0, speed: 1 }
    let r = stepPlayback(st, 1000, clip)                          // first tick only starts the clock
    expect(r.cur).toBe(100)
    st = { ...st, last: r.last }
    r = stepPlayback(st, 1000 + 200, clip)                       // 0.2 s at 25 fps = 5 frames
    expect(r.cur).toBeCloseTo(105, 6)
    st = { ...st, cur: r.cur, last: r.last }
    r = stepPlayback(st, 1000 + 200 + 1000, clip)                // far more than needed: stops at the cut
    expect(r.cur).toBe(109)
    expect(r.hold?.kind).toBe('dead')
    const after = stepPlayback({ cur: r.cur, hold: r.hold, last: r.last, speed: 1 }, r.hold!.until + 1, clip)
    expect(after.cur).toBe(300)
    expect(after.hold).toBeNull()
    expect(FPS).toBe(25)
  })
  it('index helpers', () => {
    expect(idxOf(clip.live, 107)).toBe(2)
    expect(entryIdx(clip, 109, 50)).toBe(0)                       // never before the possession's start
    expect(entryIdx(clip, 303, 0)).toBe(5)
    const t = tickPositions(clip, [{ id: 'a', frame: 106 }, { id: 'b', frame: 9999 }])
    expect(t.events).toEqual([{ id: 'a', p: 2 / 5 }])
    expect(t.dead.length).toBe(1)
  })
})

describe.skipIf(!have)('the exported replay of game 114086', () => {
  const game = have ? read<ReplayGame>('game.json') : (null as never)
  const tracks = have ? new Tracks(game.lineups) : (null as never)
  if (have) for (const p of game.periods) tracks.register(p, read<PackedPeriod>(`track_p${p}.json`))

  it('every possession of the game builds a clip with live frames inside it', () => {
    for (const poss of game.possessions) {
      const c = buildClip(tracks, poss)
      expect(c, poss.id).not.toBeNull()
      expect(c!.live.length, poss.id).toBeGreaterThanOrEqual(8)
      expect(c!.live[0]).toBeGreaterThanOrEqual(poss.f0)
      expect(c!.live[c!.live.length - 1]).toBeLessThanOrEqual(poss.f1)
    }
  })
  it('a frame holds ten players, five a side, on the court, with the ball predicted unless the mask says it was seen', () => {
    const poss = game.possessions[1]
    const c = buildClip(tracks, poss)!
    let seenAny = 0, estAny = 0
    for (const f of c.live) {
      const fr = tracks.frameAt(poss.period, f)!
      expect(fr.players.length).toBe(10)
      expect(fr.players.filter((p) => p.team === 'H').length).toBe(5)
      for (const p of fr.players) { expect(Math.abs(p.x)).toBeLessThan(60); expect(Math.abs(p.y)).toBeLessThan(35) }
      if (fr.ball) { if (fr.ball.seen) seenAny++; else estAny++ }
    }
    expect(seenAny + estAny).toBeGreaterThan(0)
    expect(estAny).toBeGreaterThan(0)                              // the ball is mostly predicted
  })
  it('playing a clip from its start moves the frame, the clock and at least one player', () => {
    const poss = game.possessions[1]
    const c = buildClip(tracks, poss)!
    const first = tracks.frameAt(poss.period, c.live[0])!
    let st = { cur: c.live[0], hold: null as ReturnType<typeof stepPlayback>['hold'], last: 0, speed: 1 }
    let ts = 1000
    let r = stepPlayback(st, ts, c)
    st = { ...st, last: r.last }
    for (let k = 0; k < 40; k++) { ts += 40; r = stepPlayback(st, ts, c); st = { cur: r.cur, hold: r.hold, last: r.last, speed: 1 } }
    expect(st.cur).toBeGreaterThan(c.live[0])
    const later = tracks.frameAt(poss.period, st.cur)!
    expect(later.clock).toBeLessThan(first.clock)                  // the game clock runs down
    expect(later.players.some((p, i) => Math.hypot(p.x - first.players[i].x, p.y - first.players[i].y) > 0.5)).toBe(true)
  })
  it('the selected team\'s scorers stand at the attacked basket after normalising (G2: the possession\'s leftHoop is right)', () => {
    const poss = game.possessions.find((p) => p.outcome === 'FGM' && p.team === 'H')!
    const c = buildClip(tracks, poss)!
    const fr = tracks.frameAt(poss.period, c.live[Math.floor(c.live.length / 2)])!
    const xs = fr.players.filter((p) => p.team === poss.team).map((p) => normalise(p.x, p.y, poss.leftHoop)[0])
    expect(xs.reduce((a, b) => a + b, 0) / xs.length).toBeLessThan(0)    // the offence is on the left half on average
  })
})
