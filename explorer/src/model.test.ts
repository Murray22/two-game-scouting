import { existsSync, readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'
import type { MDoc, Manifest, OffencePlayer, Scouting } from './data'
import { circleHitsBox, overlaps, placeLabels, zoneBoxes, type Anchor, type LabelIn } from './labels'
import { SOLID_MIN_POSSESSIONS } from './rules'
import {
  blend, coverageRows, ownWeight, verdict, verdictBand, verdictText, groupStacks, isHollow, isolationModel, zoneName, everyRateHasCount, isBlended, labels, METRICS, offenceSections, outcomeWords, peakLine, tooltip, usualZone, zoneShort,
} from './model'

const MD: MDoc = { m: { T1: 4, T2: 40, T3: 30, T4: 30, T5: 4, T6: 8 }, L: { T1: 0.4, T2: 0.5, T3: 0.3, T4: 0.4, T5: 0.45, T6: 0.1 } }
const CI = { T1: { m: 4, lo: 3, hi: 6.5 }, T2: { m: 40, lo: 23.1, hi: 109.7 }, T3: { m: 30, lo: 20, hi: 100 }, T4: { m: 30, lo: 17.5, hi: 100.2 }, T5: { m: 4, lo: 2.6, hi: 6.3 }, T6: { m: 8, lo: 5.5, hi: 9.8 } }
const MANIFEST = { featured: 1, teams: [], team_choice_rule: '', t6_direct: { m: 8, L: 0.1, note: '' }, metrics_in_primary: [], m_intervals: { by: CI, source: '', note: '' } } as Manifest

function player(over: Partial<OffencePlayer['tracked']> = {}): OffencePlayer {
  const xn = (x: number, n: number) => ({ x, n })
  return {
    name: 'Test Player', possessions: { offense: 50, defense: 50 }, tracked_games: [1, 2],
    tracked: { T1: xn(5, 10), T2: xn(30, 60), T3: xn(2, 6), T4: xn(0, 0), T5: xn(3, 6), T6: xn(9, 50), T6_direct: xn(4, 50), ...over },
    usual_spot: { frames: 10, detected_frames: 10, zones: { key: { x: 3, n: 10 }, ra: { x: 7, n: 10 } } },
    season: {
      present: true, games_played: { shots: 20, drives: 20, picks: 20 },
      metrics: { T1: xn(40, 100), T2: xn(60, 120), T3: xn(30, 120), T4: xn(50, 120), T5: xn(40, 120), T6: xn(30, 300), T6_direct: xn(30, 300) },
      drives: { direction: { left: xn(60, 120), right: xn(60, 120) }, end_type: { pullup: xn(10, 120), interior_pass: xn(5, 120), pullout: xn(1, 120), turnover: xn(4, 120), stoppage: xn(3, 120) }, category: {}, total: 120 },
      shots: { catch_and_shoot: xn(5, 10), catch_and_shoot_attempt_mix: xn(10, 100), off_dribble: xn(20, 50), off_dribble_attempt_mix: xn(50, 100), field_goals: xn(40, 100) },
      picks: { handler: { picks: 30, vs_coverage: { over: { n: 20, shot_taken: 8, pass: 6, turnover: 1 }, under: { n: 0 } } } },
    },
    actions: {
      drives: { n: 6, by_endType: { pullup: 1, interiorPass: 1 }, by_category: {}, by_direction: {} },
      picks_as_handler: { n: 4, by_bhrDefType: { over: 3, switch: 1 } },
      shots: { field_goals: xn(4, 10), catch_and_shoot: xn(1, 2), not_catch_and_shoot: xn(3, 8) },
      isolations: { n: 2, by_outcome: { FGX: 1, PASS: 2, TO: 1 } },
    },
  } as unknown as OffencePlayer
}
const DATA_DIR = resolve(__dirname, '../public/data')
const haveData = existsSync(resolve(DATA_DIR, 'manifest.json'))
const readJson = (f: string) => JSON.parse(readFileSync(resolve(DATA_DIR, f), 'utf8'))

const row = (p: OffencePlayer, id: string) => offenceSections(p, MD, MANIFEST).flatMap((s) => s.rows).find((r) => r.id === id)!

describe('the blend S = (x + m L) / (n + m)', () => {
  it('matches the formula', () => { expect(blend(2, 10, 4, 0.4)).toBeCloseTo((2 + 4 * 0.4) / 14, 12) })
  it('is the league average with no trials and the raw rate with many', () => {
    expect(blend(0, 0, 4, 0.4)).toBeCloseTo(0.4, 12)
    expect(blend(5000, 10000, 4, 0.4)).toBeCloseTo(0.5, 3)
  })
  it('flags a tendency as blended whenever n > 0, and only then', () => {
    expect(isBlended(0)).toBe(false)
    expect(isBlended(1)).toBe(true)
    expect(isBlended(4)).toBe(true)
    expect(isBlended(5000)).toBe(true)
  })
})

describe('the headline in the tracked column', () => {
  it('shows the blend, marked, with the raw rate beside it, when n >= m_T', () => {
    const t = row(player(), 'T1').tracked              // n 10 >= m 4: blended (5 + 4 x 0.4) / 14 = 47%, raw 50%
    expect(t.blended).toBe(true)
    expect(t.headline).toBe('47%')
    expect(t.raw).toBe('50%')
    expect(t.tip).toBe(tooltip(2, 4, 'shots'))
    expect(t.count).toBe('5/10')
  })
  it('shows the blended value, marked, when n < m_T', () => {
    const t = row(player(), 'T3').tracked              // n 6 < m 30
    expect(t.blended).toBe(true)
    expect(t.headline).toBe(`${Math.round(blend(2, 6, 30, 0.3) * 100)}%`)
    expect(t.headline).not.toBe('33%')                  // not the raw 2/6
    expect(t.count).toBe('2/6')
    expect(t.raw).toBe('33%')                           // the raw rate sits beside the blend, labelled raw on the page
    expect(t.tip).toBe(tooltip(2, 30, 'drives'))
  })
  it('has an explicit "0 tracked" state with no tracked trials: no rate, no blended number, no mark', () => {
    const t = row(player(), 'T4').tracked              // 0 of 0
    expect(t.zero).toBe(true)
    expect(t.headline).toBeNull()
    expect(t.blended).toBe(false)
    expect(t.tip).toBeUndefined()
    expect(row(player(), 'T3').tracked.zero).toBe(false)
    // a plain (counts-only) row with no tracked trials is also "0 tracked"
    const p = player(); p.actions.drives.n = 0; p.actions.drives.by_endType = {}
    expect(row(p, 'end-pullup').tracked.zero).toBe(true)
    expect(row(p, 'end-pullup').tracked.headline).toBeNull()
  })
  it('the zero-state check can fail: a blended number on a zero cell is caught', () => {
    const sections = offenceSections(player(), MD, MANIFEST)
    const r = sections.flatMap((s) => s.rows).find((x) => x.id === 'T4')!
    r.tracked.headline = '40%'
    expect(everyRateHasCount(sections)).toBe(false)
  })
  it('has no threshold: n == m is blended too (the league average still has half the weight there)', () => {
    const t = row(player({ T3: { x: 6, n: 30 } }), 'T3').tracked
    expect(t.blended).toBe(true)
    expect(t.headline).toBe(`${Math.round(blend(6, 30, 30, 0.3) * 100)}%`)   // (6 + 9) / 60 = 25%
    expect(t.raw).toBe('20%')
  })
  it('uses the post hoc T6-direct numerator and the manifest prior for the handler row', () => {
    const t = row(player(), 'T6_direct').tracked      // 4 direct of 50 possessions, m 8, L 0.1 (not the 9 of all picks)
    expect(t.count).toBe('4/50')
    expect(t.blended).toBe(true)                      // n 50 > m 8, still blended: (4 + 8 x 0.1) / 58 = 8.3 per 100 (raw 8.0)
    expect(t.headline).toBe((blend(4, 50, 8, 0.1) * 100).toFixed(1))
    expect(t.raw).toBe('8.0')
    const s = row(player({ T6_direct: { x: 1, n: 3 } }), 'T6_direct').tracked
    expect(s.blended).toBe(true)
    expect(s.headline).toBe((blend(1, 3, 8, 0.1) * 100).toFixed(1))
  })
  it('tooltip text names the games, the blend and the m_T it needs', () => {
    expect(tooltip(2, 39.15, 'drives')).toBe('2 games of tracking, blended toward the league average; his own number counts as much as the league\'s at about 39 drives.')
  })
  it('flags a tracked count above the season total', () => {
    const r = row(player({ T1: { x: 9, n: 200 } }), 'T1')
    expect(r.flag).toBe('Tracked count is above the season total (the season file counts some actions differently: direct picks only, no fouled misses).')
  })
})

describe('the blend never stops at m_T (display rule: blended for every n > 0, raw beside it)', () => {
  it('shows a tendency with n = 2 m blended, marked, with the raw rate and its count beside it', () => {
    const t = row(player({ T3: { x: 18, n: 60 } }), 'T3').tracked      // m_T3 = 30, so n = 2 m; raw 30%, league 30%
    expect(t.blended).toBe(true)
    expect(t.headline).toBe(`${Math.round(blend(18, 60, 30, 0.3) * 100)}%`)
    const t2 = row(player({ T3: { x: 40, n: 60 } }), 'T3').tracked     // raw 67%, blend (40 + 9) / 90 = 54%
    expect(t2.headline).toBe('54%')
    expect(t2.headline).not.toBe('67%')                                 // not the raw rate
    expect(t2.raw).toBe('67%')
    expect(t2.count).toBe('40/60')
    expect(t2.tip).toBe(tooltip(2, 30, 'drives'))
  })
  it('does so at n == m and far above it, for every tendency', () => {
    for (const [k, m, unit] of [['T1', 4, 'shots'], ['T2', 40, 'drives'], ['T5', 4, 'drives'], ['T6_direct', 8, 'possessions']] as const) {
      for (const n of [m, 2 * m, 20 * m]) {
        const t = row(player({ [k]: { x: n / 2, n } }), k).tracked
        expect(t.blended, `${k} n=${n}`).toBe(true)
        expect(t.tip, `${k} n=${n}`).toBe(tooltip(2, m, unit))
        expect(t.raw, `${k} n=${n}`).toBeDefined()
        expect(t.count, `${k} n=${n}`).toBe(`${n / 2}/${n}`)
      }
    }
  })
  it('still has no rate, no blend and no raw with no tracked trials', () => {
    const t = row(player({ T3: { x: 0, n: 0 } }), 'T3').tracked
    expect(t.zero).toBe(true)
    expect(t.headline).toBeNull()
    expect(t.blended).toBe(false)
    expect(t.raw).toBeUndefined()
  })
})

describe('every displayed rate has its count', () => {
  it('holds for a synthetic player', () => {
    const sections = offenceSections(player(), MD, MANIFEST)
    expect(everyRateHasCount(sections)).toBe(true)
    for (const s of sections) for (const r of s.rows) {
      if (r.season?.rate) expect(r.season.count).toMatch(/^\d+\/\d+$/)
      if (r.tracked.headline) expect(r.tracked.count).toMatch(/^\d+\/\d+$/)
    }
    for (const c of coverageRows(player())) {
      for (const cell of [c.shot, c.pass, c.turnover]) if (cell?.rate) expect(cell.count).toMatch(/^\d+\/\d+$/)
    }
  })
  it('the check itself can fail: a rate without a count is caught', () => {
    const sections = offenceSections(player(), MD, MANIFEST)
    sections[0].rows[0].season!.count = ''
    expect(everyRateHasCount(sections)).toBe(false)
  })
  it('holds for every player of every exported team', () => {
    const dir = resolve(__dirname, '../public/data')
    if (!existsSync(resolve(dir, 'manifest.json'))) return
    const read = (f: string) => JSON.parse(readFileSync(resolve(dir, f), 'utf8'))
    const manifest = read('manifest.json') as Manifest, md = read('two_game_recovery_m.json') as MDoc
    for (const t of manifest.teams) {
      const doc = read(`scouting_${t.id}.json`) as Scouting
      for (const [id, p] of Object.entries(doc.offense.players)) {
        const sections = offenceSections(p, md, manifest)
        expect(everyRateHasCount(sections), `${t.id} ${id}`).toBe(true)
        for (const s of sections) for (const r of s.rows) {
          // a blended row exists exactly when tracked n > 0 (whatever m_T is), with its raw rate beside it; n = 0 is the "0 tracked" state
          if (r.metric) {
            expect(r.tracked.blended, `${id} ${r.id}`).toBe(r.tracked.n > 0)
            expect(r.tracked.raw !== undefined, `${id} ${r.id}`).toBe(r.tracked.n > 0)
            expect(r.tracked.zero, `${id} ${r.id}`).toBe(r.tracked.n === 0)
          }
        }
      }
    }
  })
})

describe('coverage rows', () => {
  it('drops a coverage with no season picks and no tracked picks', () => {
    expect(coverageRows(player()).map((c) => c.id)).toEqual(['over', 'switch'])
  })
  it('keeps a tracked-only coverage with no season cell', () => {
    const sw = coverageRows(player()).find((c) => c.id === 'switch')!
    expect(sw.season).toBeNull()
    expect(sw.tracked).toBe(1)
  })
})

describe('isolations and zone names', () => {
  it('lists outcomes as counts that may sum to more than n', () => {
    const iso = isolationModel(player())
    expect(iso.n).toBe(2)
    expect(iso.outcomes).toEqual([['PASS', 2], ['FGX', 1], ['TO', 1]])
    expect(iso.outcomes.reduce((a, [, v]) => a + v, 0)).toBeGreaterThan(iso.n)
  })
  it('names the far and backcourt regions and leaves the others as exported', () => {
    expect(zoneName('far')).toBe('Deep (well beyond the arc)')
    expect(zoneName('backcourt')).toBe('Backcourt')
    expect(zoneName('ra')).toBe('restricted area')
    expect(zoneName('left wing three')).toBe('left wing three')
    const p = player(); p.usual_spot.zones = { far: { x: 9, n: 10 }, key: { x: 1, n: 10 } }
    expect(usualZone(p.usual_spot)).toEqual({ region: 'Deep (well beyond the arc)', count: '9/10' })
  })
})

describe('small helpers', () => {
  it('has the six metrics, handler row from T6_direct', () => {
    expect(METRICS.map((m) => m.key)).toEqual(['T1', 'T2', 'T3', 'T4', 'T5', 'T6_direct'])
  })
  it('labels by surname, with an initial when two share one', () => {
    expect(labels({ 1: 'Isaiah Wong', 2: 'Kur Kuath' })).toEqual({ 1: 'Wong', 2: 'Kuath' })
    expect(labels({ 1: 'Ana Garcia', 2: 'Bo Garcia' })).toEqual({ 1: 'A. Garcia', 2: 'B. Garcia' })
  })
  it('picks the zone with the most frames', () => { expect(usualZone(player().usual_spot)).toEqual({ region: 'restricted area', count: '7/10' }) })
})

describe('most common spot, hollow markers and stacks', () => {
  it('says the share within the radius with its count, and nothing without frames', () => {
    const s = { frames: 200, detected_frames: 200, zones: {}, peak_share: { x: 50, n: 200 } }
    expect(peakLine(s, 6)).toEqual({ text: '25% of his half-court time within 6 ft of it', count: '50/200 frames' })
    expect(peakLine({ frames: 0, detected_frames: 0, zones: {} }, 6)).toBeNull()
  })
  it('draws a marker hollow below the possession rule and solid at it', () => {
    expect(isHollow(SOLID_MIN_POSSESSIONS - 1, SOLID_MIN_POSSESSIONS)).toBe(true)
    expect(isHollow(SOLID_MIN_POSSESSIONS, SOLID_MIN_POSSESSIONS)).toBe(false)
  })
  it('stacks players whose spots coincide exactly, most possessions first', () => {
    const st = groupStacks([{ id: 'a', x: -38, y: 22, possessions: 10 }, { id: 'b', x: -38, y: 22, possessions: 80 }, { id: 'c', x: -36, y: 22, possessions: 5 }])
    expect(st.map((s) => s.ids)).toEqual([['c'], ['b', 'a']])
  })
  it('gives outcome codes the dictionary words, or null for an unlisted code', () => {
    expect(outcomeWords(['FGX', 'ZZZ'], { FGX: 'Missed field goal' })).toEqual([['FGX', 'Missed field goal'], ['ZZZ', null]])
  })
})

const COURT = { x0: -24.6, x1: 24.6, y0: 0, y1: 45.93 }
function noCollisions(anchors: Anchor[], placed: ReturnType<typeof placeLabels>) {
  const boxes = Object.values(placed)
  for (let i = 0; i < boxes.length; i++) {
    for (let j = i + 1; j < boxes.length; j++) expect(overlaps(boxes[i], boxes[j]), `${boxes[i].id} vs ${boxes[j].id}`).toBe(false)
    for (const a of anchors) expect(circleHitsBox(a.sx, a.sy, a.r, boxes[i]), `${boxes[i].id} on marker ${a.key}`).toBe(false)
    expect(boxes[i].x0 >= COURT.x0 && boxes[i].x1 <= COURT.x1 && boxes[i].y0 >= COURT.y0 && boxes[i].y1 <= COURT.y1).toBe(true)
  }
}

describe('label placement', () => {
  const opts = (stacked: string[] = []) => ({ gap: 0.15, step: 0.8, stacked: new Set(stacked) })
  it('fans four names on one stacked marker out without overlaps, each with a leader', () => {
    const anchors = [{ key: 's', sx: 22, sy: 8, r: 1 }]
    const labs: LabelIn[] = ['Brussino', 'Metu', 'Samar', 'Jefferson'].map((t, i) => ({ id: String(i), anchor: 's', w: t.length * 0.55, h: 1.0 }))
    const placed = placeLabels(anchors, labs, COURT, opts(['s']))
    expect(Object.keys(placed).length).toBe(4)
    noCollisions(anchors, placed)
    expect(Object.values(placed).every((p) => p.leader)).toBe(true)
  })
  it('keeps a lone marker label next to it, with no leader', () => {
    const placed = placeLabels([{ key: 'a', sx: 0, sy: 20, r: 1 }], [{ id: 'a', anchor: 'a', w: 3, h: 1 }], COURT, opts())
    expect(placed.a.leader).toBe(false)
    expect(placed.a.y0).toBeGreaterThan(20)                 // below the marker, the first spot tried
  })
  it('the collision test can fail: two boxes on top of each other are caught', () => {
    expect(overlaps({ x0: 0, x1: 2, y0: 0, y1: 1 }, { x0: 1, x1: 3, y0: 0.5, y1: 1.5 })).toBe(true)
    expect(circleHitsBox(0, 0, 1, { x0: 0.5, x1: 2, y0: -0.2, y1: 0.2 })).toBe(true)
  })
  it.skipIf(!haveData)('places every exported team without a collision, both sides', () => {
    for (const t of readJson('manifest.json').teams as { id: number }[]) {
      const doc = readJson(`scouting_${t.id}.json`) as Scouting
      for (const side of ['off', 'def'] as const) {
        const items = Object.entries(doc.offense.players).flatMap(([id, p]) => {
          const s = side === 'off' ? p.usual_spot : doc.defense.players[id].spot
          return s.frames ? [{ id, x: s.peak_x!, y: s.peak_y!, possessions: 0, name: p.name }] : []
        })
        const st = groupStacks(items)
        const anchors = st.map((s) => ({ key: s.key, sx: -s.y, sy: s.x + 45.93, r: 1.05 }))
        const lab = labels(Object.fromEntries(items.map((i) => [i.id, i.name])))
        const labs = st.flatMap((s) => s.ids.map((id) => ({ id, anchor: s.key, w: lab[id].length * 0.62 + 0.4, h: 1.15 })))
        noCollisions(anchors, placeLabels(anchors, labs, COURT, opts(st.filter((s) => s.ids.length > 1).map((s) => s.key))))
      }
    }
  })
})

describe('zone names', () => {
  it('short names drop the side and use 3 and 2', () => {
    expect(['left corner three', 'right wing two', 'middle three', 'key', 'far', 'ra'].map(zoneShort)).toEqual(['corner 3', 'wing 2', 'middle 3', 'key', 'deep', 'restricted'])
  })
  it('pulls a name inside the court and moves one off another', () => {
    const b = zoneBoxes([{ key: 'a', sx: 24, sy: 5, w: 4, h: 1 }, { key: 'b', sx: 22, sy: 5, w: 4, h: 1 }], COURT)
    expect(b[0].x1).toBeLessThanOrEqual(COURT.x1)
    expect(overlaps(b[0], b[1])).toBe(false)
  })
})

describe("the trust verdict: split at n = m, where his own number gets half the blend's weight", () => {
  it('leans on the league below m, with his games\' share of the weight (Wong: 18 drives against m 39.15 is 31%)', () => {
    const v = verdict(18, 39.15, 'drives', { m: 39.1, lo: 23.1, hi: 109.7 })!
    expect(v.band).toBe('league')
    expect(v.text).toBe('Leans on the league: his games carry 31%')
    expect(v.tip).toBe('Weight on his own tracked games in the blend, n/(n+m); half at m = 39.1 drives (post hoc 95% range 23.1 to 109.7).')
  })
  it('leans on his games above m', () => {
    const v = verdict(19, 4.187, 'shots', CI.T1)!                                       // w = 19 / 23.187 = 0.82
    expect(v.band).toBe('games')
    expect(v.text).toBe('Leans on his games: 82%')
    expect(v.tip).toBe('Weight on his own tracked games in the blend, n/(n+m); half at m = 4.0 shots (post hoc 95% range 3.0 to 6.5).')
  })
  it('leans on his games at exactly n = m (the boundary belongs to his games, at 50%)', () => {
    expect(ownWeight(30, 30)).toBe(0.5)
    expect(verdictBand(30, 30)).toBe('games')
    expect(verdictBand(29.999999, 30)).toBe('league')
    const v = verdict(30, 30, 'drives', CI.T4)!
    expect(v.w).toBe(0.5)
    expect(v.text).toBe('Leans on his games: 50%')
    expect(verdict(29, 30, 'drives', CI.T4)!.text).toBe('Leans on the league: his games carry 49%')
  })
  it('splits on n against m, not on a weight cut-off: 0.31 and 0.45 both lean on the league', () => {
    expect(verdictText('league', 31)).toBe('Leans on the league: his games carry 31%')
    expect(verdict(10, 40, 'drives', CI.T2)!.band).toBe('league')                     // w 0.20
    expect(verdict(9, 11, 'drives', CI.T2)!.band).toBe('league')                      // w 0.45
    expect(verdict(12, 11, 'drives', CI.T2)!.band).toBe('games')                      // w 0.52
  })
  it('is on every tracked tendency row with an m, from that row\'s n and m (T6 shows the direct-picks version, T6\'s m)', () => {
    const p = player()
    expect(row(p, 'T1').tracked.verdict!.w).toBeCloseTo(10 / 14, 12)                   // n 10, m 4
    expect(row(p, 'T2').tracked.verdict!.band).toBe('games')                            // n 60, m 40
    expect(row(p, 'T3').tracked.verdict!.band).toBe('league')                           // n 6, m 30
    expect(row(p, 'T3').tracked.verdict!.text).toBe('Leans on the league: his games carry 17%')
    expect(row(p, 'T6_direct').tracked.verdict!.w).toBeCloseTo(50 / 58, 12)            // n 50, m 8 (T6's)
    expect(row(p, 'T6_direct').tracked.verdict!.tip).toContain('half at m = 8.0 possessions')
    expect(row(p, 'T6_direct').tracked.verdict!.tip).toContain('post hoc 95% range 5.5 to 9.8')
  })
  it('shows no verdict on a row with no m (the counts-only rows), and none without an m or an interval', () => {
    for (const id of ['catch', 'dribble', 'end-pullup', 'end-turnover']) expect(row(player(), id).tracked.verdict).toBeUndefined()
    expect(verdict(10, undefined, 'drives', CI.T2)).toBeNull()
    expect(verdict(10, Number.NaN, 'drives', CI.T2)).toBeNull()
    expect(verdict(10, 40, 'drives', undefined)).toBeNull()
    const noCi = offenceSections(player(), MD, { ...MANIFEST, m_intervals: undefined } as unknown as Manifest).flatMap((s) => s.rows)
    expect(noCi.every((r) => r.tracked.verdict === undefined)).toBe(true)
  })
  it('shows no verdict in the "0 tracked" state', () => {
    expect(row(player(), 'T4').tracked.verdict).toBeUndefined()                          // 0 of 0
    expect(verdict(0, 30, 'drives', CI.T4)).toBeNull()
  })
})
