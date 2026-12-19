import { existsSync, readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'
import {
  LAYER_KEYS, NO_FILTER, assistNote, chipCount, clockText, layerView, logRows, matchesFilters, metaCount, periodText, shotNote, targetForChance, targetForEvent,
  oneArrowLayer, toggleLayer, zoneView, type EventLayer, type Filters, type LayerKey, type LayersDoc,
} from './layers'

const DATA = resolve(__dirname, '../public/data')
const haveData = existsSync(resolve(DATA, 'manifest.json')) && existsSync(resolve(DATA, 'layers_1328.json'))
const read = (f: string) => JSON.parse(readFileSync(resolve(DATA, f), 'utf8'))

// ---------------------------------------------------------------- a small synthetic team (every rule has a case here)
function tiny(): LayersDoc {
  const base = { chance: 'c1', poss: 'p1', period: 1, clock: 500, transition: false }
  return {
    meta: {
      team_id: 1, team_name: 'Test', games: [10, 20], replay: { '10': 'replay/10/game.json', '20': 'replay/20/game.json' },
      counts: {
        shots: { events: 4, located: 3 }, drives: { events: 1, located: 1, with_end: 1 },
        passes: { events: 4, non_self: 3, non_self_located: 3, non_self_arrows: 2, self_passes: 1 }, picks: { events: 2, located: 2 }, chances: { events: 2 },
        shots_provider_assisted: { made: 2, linked_to_a_pass: 1, without_a_pass_in_5s: 1 },
      },
    },
    events: {
      shots: [
        { ...base, id: 's1', game: 10, frame: 100, player: 7, loc: [-30, 2], made: true, three: false, assisted: true, assistOpp: true, passer: 8 },
        { ...base, id: 's2', game: 10, frame: 200, player: 7, loc: [-20, 5], made: true, three: true, assisted: true, assistOpp: false, passer: 8 },   // assisted, no pass recorded
        { ...base, id: 's3', game: 20, frame: 300, player: 8, loc: null, made: false, three: false, assisted: false, assistOpp: false, passer: null }, // no location
        { ...base, id: 's4', game: 20, frame: 400, player: 8, loc: [-35, 0], made: false, three: false, assisted: false, assistOpp: true, passer: 7, transition: true },
      ],
      drives: [{ ...base, id: 'd1', game: 10, frame: 150, player: 7, loc: [-10, 0], end: [-30, 1], endClass: 'rim', endType: 'shotNearBasket' }],
      passes: [
        { ...base, id: 'a1', game: 10, frame: 90, player: 8, loc: [-10, 0], recv: [-28, 3], selfPass: false, assist: true, assistOpp: true, shot: 's1', receiver: 7 },
        { ...base, id: 'a2', game: 10, frame: 190, player: 8, loc: [-10, 0], recv: null, selfPass: false, assist: false, assistOpp: false, shot: null, receiver: null },
        { ...base, id: 'a3', game: 20, frame: 290, player: 7, loc: [-12, 0], recv: [-20, 3], selfPass: false, assist: false, assistOpp: false, shot: null, receiver: 8, transition: true },
        { ...base, id: 'a4', game: 20, frame: 291, player: 7, loc: [-12, 0], recv: [-12, 0], selfPass: true, assist: false, assistOpp: false, shot: null, receiver: 7 },
      ],
      picks: [
        { ...base, id: 'k1', game: 10, frame: 120, player: 7, handler: 7, screener: 8, loc: [-20, 4], handlerCover: 'over', screenerCover: 'show' },
        { ...base, id: 'k2', game: 20, frame: 320, player: 8, handler: 8, screener: 9, loc: [-22, -4], handlerCover: 'ice', screenerCover: 'soft' },
      ],
    },
    players: {
      '7': { name: 'Seven', shots: [0, 1], drives: [0], passes: [2], self_passes: [3], picks: [0], screens: [], chances: [{ c: 'c1', shots: [0, 1], drives: [0], passes: [2], picks: [0], screens: [] }], season_zones: null },
      '8': { name: 'Eight', shots: [2, 3], drives: [], passes: [0, 1], self_passes: [], picks: [1], screens: [0], chances: [], season_zones: null },
      '9': { name: 'Nine', shots: [], drives: [], passes: [], self_passes: [], picks: [], screens: [1], chances: [], season_zones: null },
    },
    chances: [
      { id: 'c1', game: 10, period: 1, clock0: 500, clock1: 480, f0: 90, f1: 400, frames: 40, poss: 'p1', start: 'FGM', outcome: 'FGM', pts: 2, transition: false, usable: true, on: [7, 8] },
      { id: 'c2', game: 20, period: 2, clock0: 300, clock1: 280, f0: 900, f1: 1200, frames: 0, poss: 'p2', start: 'TO', outcome: 'TO', pts: 0, transition: true, usable: true, on: [7, 8] },
    ],
    receivers_not_placed: [{ id: 'a2', game: 10, reason: 'no_end_frame' }],
  } as unknown as LayersDoc
}
const F = (game: number | null, play: Filters['play']): Filters => ({ game, play })

describe('filters', () => {
  const t = tiny()
  it('game and half-court / transition', () => {
    const s = t.events.shots
    expect(s.filter((e) => matchesFilters(e, NO_FILTER)).length).toBe(4)
    expect(s.filter((e) => matchesFilters(e, F(10, 'all'))).map((e) => e.id)).toEqual(['s1', 's2'])
    expect(s.filter((e) => matchesFilters(e, F(null, 'half'))).map((e) => e.id)).toEqual(['s1', 's2', 's3'])
    expect(s.filter((e) => matchesFilters(e, F(null, 'trans'))).map((e) => e.id)).toEqual(['s4'])
    expect(s.filter((e) => matchesFilters(e, F(20, 'half'))).map((e) => e.id)).toEqual(['s3'])
  })
})

describe('layer views', () => {
  const t = tiny()
  it('a layer draws only the selected player; with none selected, the team', () => {
    expect(layerView(t, 'shots', '7', NO_FILTER).items.map((i) => i.ev.id)).toEqual(['s1', 's2'])
    expect(layerView(t, 'shots', null, NO_FILTER).items.map((i) => i.ev.id)).toEqual(['s1', 's2', 's4'])     // s3 has no location
  })
  it('a shot with no location is counted in the total, not drawn, and the reason is stated', () => {
    const v = layerView(t, 'shots', null, NO_FILTER)
    expect(v.total).toBe(4)
    expect(v.drawn).toBe(3)
    expect(v.hidden).toEqual([{ key: 'no_location', n: 1 }])
  })
  it('self-passes are never drawn and never counted; a pass with no tracked receiver is counted but not drawn, with its reason', () => {
    const v = layerView(t, 'passes', null, NO_FILTER)
    expect(v.items.map((i) => i.ev.id)).toEqual(['a1', 'a3'])
    expect(v.total).toBe(3)                       // non-self passes
    expect(v.drawn).toBe(2)
    expect(v.hidden).toEqual([{ key: 'no_end_frame', n: 1 }])
    expect(v.selfPasses).toBe(1)
    expect(layerView(t, 'passes', '7', NO_FILTER).selfPasses).toBe(1)
    expect(layerView(t, 'passes', '7', NO_FILTER).items.map((i) => i.ev.id)).toEqual(['a3'])
  })
  it('picks: a player has them as handler and as screener, one symbol each; the team view draws each pick once', () => {
    expect(layerView(t, 'picks', '8', NO_FILTER).items.map((i) => [i.ev.id, i.role])).toEqual([['k2', 'handler'], ['k1', 'screener']])
    expect(layerView(t, 'picks', null, NO_FILTER).items.map((i) => [i.ev.id, i.role])).toEqual([['k1', 'handler'], ['k2', 'handler']])
  })
  it('filters apply to the counts', () => {
    expect(layerView(t, 'shots', null, F(10, 'all')).drawn).toBe(2)
    expect(layerView(t, 'shots', null, F(null, 'trans')).drawn).toBe(1)
    expect(layerView(t, 'passes', null, F(null, 'trans')).drawn).toBe(1)
  })
  it('the 0-tracked state: a layer with no events says so, and its count is 0, not blank', () => {
    const v = layerView(t, 'drives', '8', NO_FILTER)
    expect(v.items).toEqual([])
    expect(v.total).toBe(0)
    expect(chipCount(t, 'drives', '8', NO_FILTER)).toEqual({ n: 0, tracked: false })
    expect(chipCount(t, 'drives', '7', NO_FILTER)).toEqual({ n: 1, tracked: true })
    expect(chipCount(t, 'shots', '9', NO_FILTER)).toEqual({ n: 0, tracked: false })
  })
})

describe('chip counts come from meta.counts when nothing narrows the view', () => {
  const t = tiny()
  it('the unfiltered team counts are the JSON meta numbers', () => {
    expect(metaCount(t, 'shots')).toBe(3)
    expect(metaCount(t, 'drives')).toBe(1)
    expect(metaCount(t, 'passes')).toBe(2)
    expect(metaCount(t, 'picks')).toBe(2)
    // the page never recounts them: change the meta number and the chip follows it, not the events
    const edited = tiny(); edited.meta.counts.passes!.non_self_arrows = 99
    expect(chipCount(edited, 'passes', null, NO_FILTER).n).toBe(99)
    expect(chipCount(edited, 'passes', null, F(10, 'all')).n).toBe(1)           // narrowed: counted from the events
  })
})

describe('shot notes: assisted ring, the passer, and "no pass recorded"', () => {
  const t = tiny()
  const names = { '8': 'Eight Player', '7': 'Seven Player' }
  it('an assisted shot with a linked pass names the passer from the shot row', () => {
    const n = shotNote(t, t.events.shots[0], names)
    expect(n.assisted).toBe(true)
    expect(n.noPassRecorded).toBe(false)
    expect(n.text).toContain('assisted by Eight Player')
  })
  it('an assisted shot with no linked pass keeps the ring and says "no pass recorded"', () => {
    const n = shotNote(t, t.events.shots[1], names)
    expect(n.assisted).toBe(true)
    expect(n.noPassRecorded).toBe(true)
    expect(n.text).toContain('no pass recorded')
  })
  it('a shot that is not assisted has no ring; an assist chance names the passer without calling it an assist', () => {
    const n = shotNote(t, t.events.shots[3], names)
    expect(n.assisted).toBe(false)
    expect(n.text).not.toMatch(/assisted by/)
    expect(n.text).toContain('assist chance')
    expect(shotNote(t, t.events.shots[2], names).noPassRecorded).toBe(false)
  })
  it('the pass arrow says assist only for the provider flag', () => {
    expect(assistNote(t.events.passes[0])).toBe('assist')
    expect(assistNote(t.events.passes[1])).toBe('')
    expect(assistNote({ ...t.events.passes[1], assistOpp: true })).toBe('assist chance, no assist credited')
  })
})

describe('season zones', () => {
  const t = tiny()
  const zone = (x: number, n: number) => ({ x, n })
  it('shows the five zones with x/n and says how many attempts fall outside them', () => {
    t.players['7'].season_zones = { games_played: 30, attempts: zone(60, 140), zones: { restricted_area: zone(20, 30), paint_non_ra: zone(8, 20), mid_range: zone(10, 30), corner_3: zone(5, 15), above_break_3: zone(12, 40) } }
    const v = zoneView(t, '7')!
    expect(v.zones.map((z) => z.zone)).toEqual(['restricted_area', 'paint_non_ra', 'mid_range', 'corner_3', 'above_break_3'])
    expect(v.zones.map((z) => `${z.x}/${z.n}`)).toEqual(['20/30', '8/20', '10/30', '5/15', '12/40'])
    expect(v.attempts).toEqual({ x: 60, n: 140 })
    expect(v.otherAttempts).toBe(5)
    expect(chipCount(t, 'zones', '7', NO_FILTER)).toEqual({ n: 140, tracked: true })
  })
  it('a player with no season row has no zones', () => {
    expect(zoneView(t, '8')).toBeNull()
    expect(chipCount(t, 'zones', '8', NO_FILTER)).toEqual({ n: 0, tracked: false })
  })
  it('the team view sums the roster players\' season rows', () => {
    t.players['8'].season_zones = { games_played: 30, attempts: zone(10, 30), zones: { restricted_area: zone(5, 10), paint_non_ra: zone(1, 5), mid_range: zone(2, 5), corner_3: zone(1, 4), above_break_3: zone(1, 5) } }
    const v = zoneView(t, null)!
    expect(v.zones[0]).toMatchObject({ x: 25, n: 40 })
    expect(v.attempts).toEqual({ x: 70, n: 170 })
    expect(v.players).toBe(2)
  })
})

describe('possession log', () => {
  const t = tiny()
  const order = [10, 20]
  it('newest first: later game, later period, later in the period', () => {
    expect(logRows(t, null, NO_FILTER, { gameOrder: order }).map((r) => r.chance.id)).toEqual(['c2', 'c1'])
  })
  it('a player\'s log holds the chances he was on court for, with his own actions', () => {
    const rows = logRows(t, '7', NO_FILTER, { gameOrder: order })
    expect(rows.map((r) => r.chance.id)).toEqual(['c1'])
    expect(rows[0].mine).toMatchObject({ shots: [0, 1], drives: [0] })
  })
  it('filters: game, half-court or transition, scored', () => {
    expect(logRows(t, null, F(10, 'all'), { gameOrder: order }).map((r) => r.chance.id)).toEqual(['c1'])
    expect(logRows(t, null, F(null, 'trans'), { gameOrder: order }).map((r) => r.chance.id)).toEqual(['c2'])
    expect(logRows(t, null, NO_FILTER, { gameOrder: order, result: 'scored' }).map((r) => r.chance.id)).toEqual(['c1'])
    expect(logRows(t, null, NO_FILTER, { gameOrder: order, result: 'none' }).map((r) => r.chance.id)).toEqual(['c2'])
  })
  it('a chance with no packed frames still opens its possession clip', () => {
    const tg = targetForChance(t, t.chances[1], null, {})
    expect(tg).toMatchObject({ game: 20, poss: 'p2', frame: 900 })
    expect(tg.noFrames).toBe(true)
  })
  it('an event opens its own possession at its own frame', () => {
    expect(targetForEvent(t.events.shots[1], 'shot', null, {})).toMatchObject({ game: 10, poss: 'p1', frame: 200, chance: 'c1' })
  })
  it('period and clock words', () => {
    expect(periodText(1)).toBe('Q1')
    expect(periodText(5)).toBe('OT1')
    expect(clockText(500)).toBe('8:20')
    expect(clockText(59.4)).toBe('0:59')
  })
})

// ---------------------------------------------------------------- the exported data
describe.skipIf(!haveData)('the exported layers data (python -I scripts/scouting_export.py)', () => {
  const teams = [1328, 1322, 1331]
  const docs = Object.fromEntries(teams.map((id) => [id, read(`layers_${id}.json`) as LayersDoc]))
  const names: Record<string, string> = haveData ? read('names.json') : {}

  it('the unfiltered team chip counts are the numbers in meta.counts (pass arrows 483 / 361 / 452 in this build)', () => {
    const arrows = { 1328: 483, 1322: 361, 1331: 452 } as Record<number, number>
    for (const id of teams) {
      const d = docs[id]
      expect(chipCount(d, 'passes', null, NO_FILTER).n).toBe(d.meta.counts.passes!.non_self_arrows)
      expect(d.meta.counts.passes!.non_self_arrows).toBe(arrows[id])
    }
  })
  it('the drawn items equal the meta numbers: the page never has to recount', () => {
    for (const id of teams) {
      const d = docs[id]
      for (const k of ['shots', 'drives', 'passes', 'picks'] as EventLayer[]) expect(layerView(d, k, null, NO_FILTER).drawn).toBe(metaCount(d, k))
      expect(layerView(d, 'shots', null, NO_FILTER).total).toBe(d.meta.counts.shots!.events)
      expect(layerView(d, 'passes', null, NO_FILTER).total).toBe(d.meta.counts.passes!.non_self)
      expect(layerView(d, 'passes', null, NO_FILTER).selfPasses).toBe(d.meta.counts.passes!.self_passes)
      expect(layerView(d, 'picks', null, NO_FILTER).total).toBe(d.meta.counts.picks!.events)
    }
  })
  it('the players\' drawn items add up to the team\'s', () => {
    for (const id of teams) {
      const d = docs[id]
      for (const k of ['shots', 'drives', 'passes'] as EventLayer[]) {
        const sum = Object.keys(d.players).reduce((a, p) => a + layerView(d, k, p, NO_FILTER).drawn, 0)
        expect(sum, `${id} ${k}`).toBe(layerView(d, k, null, NO_FILTER).drawn)
      }
      const picks = Object.keys(d.players).reduce((a, p) => a + layerView(d, 'picks', p, NO_FILTER).drawn, 0)
      expect(picks).toBeLessThanOrEqual(2 * layerView(d, 'picks', null, NO_FILTER).drawn)       // a pick is on the map for both players
    }
  })
  it('the nine provider-assisted shots with no linked pass say "no pass recorded" (2 / 2 / 5)', () => {
    const want = { 1328: 2, 1322: 2, 1331: 5 } as Record<number, number>
    let all = 0
    for (const id of teams) {
      const d = docs[id]
      const n = d.events.shots.filter((s) => shotNote(d, s, names).noPassRecorded).length
      expect(n).toBe(d.meta.counts.shots_provider_assisted!.without_a_pass_in_5s)
      expect(n).toBe(want[id])
      all += n
      for (const s of d.events.shots.filter((x) => shotNote(d, x, names).noPassRecorded)) expect(shotNote(d, s, names).assisted).toBe(true)
      expect(d.events.shots.filter((s) => shotNote(d, s, names).assisted).length).toBe(d.meta.counts.shots_provider_assisted!.made)
    }
    expect(all).toBe(9)
  })
  it('no drawn pass is a self-pass; every drawn pass has both ends', () => {
    for (const id of teams) for (const i of layerView(docs[id], 'passes', null, NO_FILTER).items) { expect(i.ev.selfPass).toBe(false); expect(i.ev.loc).not.toBeNull(); expect(i.ev.recv).not.toBeNull() }
  })
  it('every drawn event and every chance can open a possession clip that exists in its game\'s replay export', () => {
    for (const id of teams) {
      const d = docs[id]
      const poss = new Set<string>()                  // every possession of the team's two games has a clip (a pass by the other team belongs to the other side's possession)
      for (const g of d.meta.games) for (const q of read(`replay/${g}/game.json`).possessions) poss.add(q.id)
      for (const c of d.chances) expect(poss.has(c.poss), `${id} chance ${c.id}`).toBe(true)
      for (const k of ['shots', 'drives', 'passes', 'picks'] as const) for (const i of layerView(d, k, null, NO_FILTER).items) expect(poss.has(i.ev.poss), `${id} ${k} ${i.ev.id}`).toBe(true)
    }
  })
  it('a player\'s log row count equals the JSON chance list; the team log equals meta.counts.chances', () => {
    for (const id of teams) {
      const d = docs[id]
      const order = d.meta.games
      expect(logRows(d, null, NO_FILTER, { gameOrder: order }).length).toBe(d.meta.counts.chances!.events)
      for (const [pid, p] of Object.entries(d.players)) expect(logRows(d, pid, NO_FILTER, { gameOrder: order }).length).toBe(p.chances.length)
    }
  })
  it('layers with 0 tracked events exist in the data (the state the page must show)', () => {
    const d = docs[1328]
    const none = Object.keys(d.players).filter((p) => layerView(d, 'drives', p, NO_FILTER).total === 0)
    expect(none.length).toBeGreaterThan(0)
    for (const p of none) expect(chipCount(d, 'drives', p, NO_FILTER).tracked).toBe(false)
  })
  it('layer keys', () => { expect(LAYER_KEYS).toEqual(['shots', 'zones', 'drives', 'passes', 'picks']) })
})

describe('arrow layers one at a time', () => {
  const S = (...k: LayerKey[]) => new Set<LayerKey>(k)
  it('turning passes on with Overlay off turns drives off, and keeps the other layers', () => {
    expect([...toggleLayer(S('shots', 'drives'), 'passes', false)]).toEqual(['shots', 'passes'])
  })
  it('with Overlay on both arrow layers stay', () => {
    expect([...toggleLayer(S('drives'), 'passes', true)]).toEqual(['drives', 'passes'])
  })
  it('a point layer never turns an arrow layer off; turning a layer off removes only it', () => {
    expect([...toggleLayer(S('drives'), 'picks', false)]).toEqual(['drives', 'picks'])
    expect([...toggleLayer(S('drives', 'passes', 'shots'), 'passes', false)]).toEqual(['drives', 'shots'])
  })
  it('switching Overlay off keeps the arrow layer turned on last', () => {
    expect([...oneArrowLayer(S('passes', 'shots', 'drives'))]).toEqual(['shots', 'drives'])
    const one = S('drives', 'zones')
    expect(oneArrowLayer(one)).toBe(one)
  })
})
