// The plays behind every number on the cards. For every player of all three teams, on both tabs, every number that links to its plays opens exactly as
// many events as it displays (items equal x, items plus exceptions equal n), and the ways the card's own numbers and the data can disagree are planted
// to be caught: an off-by-one link, a dropped event, a possession with two picks.
import { existsSync, readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'
import type { MDoc, Manifest, Scouting } from './data'
import { defenderLinks, offenceLinks, type CardLink } from './cardLinks'
import { byTime, checkLink, drawnIds, evidenceFor, familyEvents, refKey, targetForRow, type EvCtx, type EvDoc, type LinkRef } from './evidence'
import type { LayersDoc } from './layers'
import { fmtFt } from './model'

const DIR = resolve(__dirname, '../public/data')
const haveData = existsSync(resolve(DIR, 'manifest.json')) && existsSync(resolve(DIR, 'evidence_1328.json'))
const read = <T,>(f: string): T => JSON.parse(readFileSync(resolve(DIR, f), 'utf8')) as T

interface Team { id: number; doc: Scouting; ctx: EvCtx }
function load(): { teams: Team[]; md: MDoc; manifest: Manifest } {
  const manifest = read<Manifest>('manifest.json'), md = read<MDoc>('two_game_recovery_m.json'), names = read<Record<string, string>>('names.json')
  const teams = manifest.teams.map((t) => {
    const doc = read<Scouting>(`scouting_${t.id}.json`), ldoc = read<LayersDoc>(`layers_${t.id}.json`), edoc = read<EvDoc>(`evidence_${t.id}.json`)
    const gameOrder = [...doc.meta.games].sort((a, b) => a.date.localeCompare(b.date)).map((g) => g.game_id)
    return { id: t.id, doc, ctx: { doc, ldoc, edoc, names, gameOrder } }
  })
  return { teams, md, manifest }
}

describe.skipIf(!haveData)('every card number opens the plays it counts (all players, both tabs, all three teams)', () => {
  const { teams, md, manifest } = load()
  const rowsFor = (t: Team): { id: string; tab: 'off' | 'def'; link: CardLink }[] => Object.keys(t.doc.offense.players).flatMap((id) => [
    ...offenceLinks(t.doc.offense.players[id], md, manifest).map((link) => ({ id, tab: 'off' as const, link })),
    ...defenderLinks(t.doc, id).map((link) => ({ id, tab: 'def' as const, link })),
  ])

  it('items equal the displayed x and items plus exceptions equal the displayed n', () => {
    let checked = 0
    const problems: string[] = []
    for (const t of teams) {
      for (const r of rowsFor(t)) {
        const e = evidenceFor(r.link.ref, r.id, t.ctx)
        checked++
        if (r.link.ref.k === 'metric' && r.link.ref.key === 'T6_direct') continue        // x counts picks, n counts possessions: its own test below
        problems.push(...checkLink(e, { x: r.link.x, n: r.link.n }).map((p) => `${t.id} ${r.tab} ${r.id} ${r.link.where}: ${p}`))
      }
    }
    console.info(`evidence: ${checked} card numbers across ${teams.length} teams, ${problems.length} mismatches`)
    expect(checked).toBeGreaterThan(teams.reduce((a, t) => a + Object.keys(t.doc.offense.players).length, 0))
    expect(problems).toEqual([])
  })

  it('every offence player has links on every tab that has numbers, and the T6 rate links its direct picks', () => {
    for (const t of teams) {
      for (const id of Object.keys(t.doc.offense.players)) {
        const p = t.doc.offense.players[id]
        if (p.possessions.offense > 0) expect(offenceLinks(p, md, manifest).map((l) => refKey(l.ref))).toContain('offposs')
        if (p.tracked.T6_direct.n > 0) expect(offenceLinks(p, md, manifest).map((l) => refKey(l.ref))).toContain('metric:T6_direct')
      }
    }
  })

  it('the T6 rate opens its x direct picks, and its exceptions are the possessions without one: n minus the possessions the picks fall in, not n minus x', () => {
    let twoPicks = 0
    for (const t of teams) {
      for (const [id, p] of Object.entries(t.doc.offense.players)) {
        const x = p.tracked.T6_direct.x, n = p.tracked.T6_direct.n
        if (n === 0) continue
        const e = evidenceFor({ k: 'metric', key: 'T6_direct' }, id, t.ctx)
        expect(e.items.length, `${t.id} ${id}`).toBe(x)
        const poss = new Set(e.items.map((r) => r.poss))
        expect(e.exceptions.length, `${t.id} ${id}`).toBe(n - poss.size)
        expect(e.exceptions.every((r) => r.kind === 'poss')).toBe(true)
        expect(checkLink(e, { x, n: null }), `${t.id} ${id}`).toEqual([])      // fits and exceptions disjoint
        if (poss.size < x) twoPicks++
      }
    }
    expect(twoPicks).toBeGreaterThan(0)       // a handler with two direct picks in one possession exists in the data, so n - x is not the exception count
  })

  it('closeout medians: the distances the list shows have the median the card prints', () => {
    let n = 0
    for (const t of teams) {
      for (const id of Object.keys(t.doc.offense.players)) {
        const co = t.doc.defense.closeouts.by_defender[id]
        for (const [stat, key] of [['start', 'start_distance'], ['touch', 'touch_distance'], ['end', 'end_distance']] as const) {
          const d = co?.[key]
          if (!d || d.n === 0) continue
          const e = evidenceFor({ k: 'closeouts', stat }, id, t.ctx)
          const raw = new Map(t.ctx.edoc.defence.closeouts.map((c) => [c.id, c]))
          const field = stat === 'start' ? 'startDistance' : stat === 'touch' ? 'touchDistance' : 'endDistance'
          for (const r of e.items) expect(r.value).toBe(fmtFt(raw.get(r.id)![field]!))          // each row prints its own distance
          const vals = e.items.map((r) => raw.get(r.id)![field]!).sort((a, b) => a - b)
          const mid = vals.length % 2 ? vals[(vals.length - 1) / 2] : (vals[vals.length / 2 - 1] + vals[vals.length / 2]) / 2
          expect(Math.round(mid * 100) / 100, `${t.id} ${id} ${stat}`).toBeCloseTo(d.median!, 2)       // the file's median is rounded to 2 dp
          n++
        }
      }
    }
    expect(n).toBeGreaterThan(100)
  })

  it('what the court highlights is the located part of the items, and the family drawn contains it', () => {
    for (const t of teams) {
      for (const r of rowsFor(t).filter((x) => x.tab === 'off').slice(0, 400)) {
        const e = evidenceFor(r.link.ref, r.id, t.ctx)
        const hl = drawnIds(e, 'items')
        expect(hl.size).toBe(e.items.filter((i) => i.located && i.kind !== 'poss' && i.kind !== 'pair').length)
        if (e.family === 'iso' || e.family === 'dpicks' || e.family === 'closeouts') {
          const all = new Set(familyEvents(e, t.ctx).map((f) => f.id))
          for (const id of hl) expect(all.has(id)).toBe(true)
        }
      }
    }
  })

  it('every row opens a replay of a possession in a tracked game', () => {
    const t = teams[0]
    const refs: LinkRef[] = [{ k: 'metric', key: 'T1' }, { k: 'defposs' }, { k: 'switch' }]
    for (const ref of refs) {
      const id = Object.keys(t.doc.offense.players)[0]
      const e = evidenceFor(ref, id, t.ctx)
      for (const r of [...e.items, ...e.exceptions]) {
        const target = targetForRow(r, id, e.title)
        expect(t.ctx.ldoc.meta.replay[String(target.game)]).toBeTruthy()
        expect(target.poss.startsWith('possession-')).toBe(true)
      }
    }
  })

  it('rows are in game order: later periods after earlier ones, the clock counting down', () => {
    const t = teams[0]
    const id = Object.keys(t.doc.offense.players).sort((a, b) => t.doc.offense.players[b].possessions.offense - t.doc.offense.players[a].possessions.offense)[0]
    const e = evidenceFor({ k: 'offposs' }, id, t.ctx)
    const cmp = byTime(t.ctx.gameOrder)
    for (let i = 1; i < e.items.length; i++) expect(cmp({ ...e.items[i - 1] }, { ...e.items[i] })).toBeLessThanOrEqual(0)
  })

  describe('planted failures: the check must catch them', () => {
    const t = teams.find((x) => x.id === manifest.featured)!
    const busiest = (f: (id: string) => number) => Object.keys(t.doc.offense.players).sort((a, b) => f(b) - f(a))[0]
    it('a link that opens one play too few is caught', () => {
      const id = busiest((i) => t.doc.offense.players[i].tracked.T2.n)
      const p = t.doc.offense.players[id]
      const e = evidenceFor({ k: 'metric', key: 'T2' }, id, t.ctx)
      expect(checkLink(e, { x: p.tracked.T2.x, n: p.tracked.T2.n })).toEqual([])
      const off = { ...e, items: e.items.slice(1) }
      expect(checkLink(off, { x: p.tracked.T2.x, n: p.tracked.T2.n }).length).toBeGreaterThan(0)
      const off2 = { ...e, items: [...e.items, e.exceptions[0]] }                       // one play too many
      expect(checkLink(off2, { x: p.tracked.T2.x, n: p.tracked.T2.n }).length).toBeGreaterThan(0)
      const off3 = { ...e, exceptions: e.exceptions.slice(1) }                           // one exception missing
      expect(checkLink(off3, { x: p.tracked.T2.x, n: p.tracked.T2.n }).length).toBeGreaterThan(0)
    })
    it('an exception that is also a fit is caught (disjointness holds for every number)', () => {
      const id = busiest((i) => t.doc.offense.players[i].tracked.T2.n)
      const p = t.doc.offense.players[id]
      const e = evidenceFor({ k: 'metric', key: 'T2' }, id, t.ctx)
      const swapped = { ...e, exceptions: [e.items[0], ...e.exceptions.slice(1)] }       // same counts as the real number, one counted play listed twice
      expect(checkLink(swapped, { x: p.tracked.T2.x, n: p.tracked.T2.n }).join(' ')).toContain('both a fit and an exception')
    })
    it('a number whose data lost an event opens one play too few, and the check names it', () => {
      const id = busiest((i) => t.doc.defense.closeouts.by_defender[i]?.n ?? 0)
      const n = t.doc.defense.closeouts.by_defender[id].n
      const broken: EvCtx = { ...t.ctx, edoc: { ...t.ctx.edoc, players: { ...t.ctx.edoc.players, [id]: { ...t.ctx.edoc.players[id], closeouts: t.ctx.edoc.players[id].closeouts.slice(1) } } } }
      const e = evidenceFor({ k: 'closeouts' }, id, broken)
      expect(checkLink(e, { x: n, n: null })).toEqual([`closeouts: shows ${n}, opens ${n - 1}`])
    })
    it('a shot mislabelled as catch-and-shoot moves one play between the number and its exceptions', () => {
      const id = busiest((i) => t.doc.offense.players[i].actions.shots.field_goals.n)
      const p = t.doc.offense.players[id]
      const extra = t.ctx.ldoc.events.shots.find((s) => String(s.player) === id && !t.ctx.edoc.shot_catch.includes(s.id))!
      const broken: EvCtx = { ...t.ctx, edoc: { ...t.ctx.edoc, shot_catch: [...t.ctx.edoc.shot_catch, extra.id] } }
      const e = evidenceFor({ k: 'shot', kind: 'catch' }, id, broken)
      expect(checkLink(e, { x: p.actions.shots.catch_and_shoot.n, n: p.actions.shots.field_goals.n })).toEqual([`shot:catch: shows ${p.actions.shots.catch_and_shoot.n}, opens ${p.actions.shots.catch_and_shoot.n + 1}`])
    })
  })
})
