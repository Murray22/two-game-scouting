import { existsSync, readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'
import { intervalProblems, loadShared, loadTeam, type Fetcher } from './data'

const DATA = resolve(__dirname, '../public/data')
const haveData = existsSync(resolve(DATA, 'manifest.json'))
const fromDisk: Fetcher = async (p) => JSON.parse(readFileSync(resolve(DATA, p), 'utf8'))

describe.skipIf(!haveData)('the exported data (python -I scripts/scouting_export.py)', () => {
  it('loads the shared files and every team', async () => {
    const shared = await loadShared(fromDisk)
    expect(shared.manifest.teams.length).toBe(3)
    expect(shared.manifest.teams.map((t) => t.id)).toContain(shared.manifest.featured)
    for (const k of ['T1', 'T2', 'T3', 'T4', 'T5', 'T6']) {
      expect(shared.m.m[k]).toBeGreaterThan(0)
      expect(shared.m.L[k]).toBeGreaterThan(0)
    }
    expect(shared.manifest.t6_direct.m).toBe(shared.m.m.T6)
    expect(intervalProblems(shared.manifest, shared.m)).toEqual([])   // every m_T has its post hoc interval, and it is that m_T's
    expect(shared.zones.path.startsWith('M')).toBe(true)
    for (const t of shared.manifest.teams) {
      const doc = await loadTeam(t.id, fromDisk)
      expect(doc.meta.team_id).toBe(t.id)
      expect(doc.meta.team_name).toBe(t.name)
      for (const [id, p] of Object.entries(doc.offense.players)) {
        expect(doc.defense.players[id]).toBeDefined()
        expect(p.tracked.T6_direct.n).toBe(p.tracked.T6.n)
        expect(p.tracked.T6_direct.x).toBeLessThanOrEqual(p.tracked.T6.x)
      }
    }
  })

  it('has a name for every opponent in the matchup lists', async () => {
    const shared = await loadShared(fromDisk)
    for (const t of shared.manifest.teams) {
      const doc = await loadTeam(t.id, fromDisk)
      for (const k of Object.keys(doc.defense.matchups.pairs)) {
        expect(shared.names[k.split('|')[1]], k).toBeDefined()
      }
    }
  })
})

describe('loading stops on a wrong file', () => {
  const ci = (m: number) => ({ m, lo: m / 2, hi: m * 2 })
  const intervals = { by: { T1: ci(1), T2: ci(1), T3: ci(1), T4: ci(1), T5: ci(1), T6: ci(1) }, source: '', note: '' }
  const good = { manifest: { featured: 1, teams: [{ id: 1 }], m_intervals: intervals }, m: { m: { T1: 1, T2: 1, T3: 1, T4: 1, T5: 1, T6: 1 }, L: { T1: 0.1, T2: 0.1, T3: 0.1, T4: 0.1, T5: 0.1, T6: 0.1 } }, names: {}, zones: { path: '', labels: [] }, outcomes: { source: '', codes: { FGX: 'Missed field goal' } }, chance: { source: '', startType: { FGM: 'Field Goal Made' }, outcome: { FGM3: 'Made 3 pointer' } } }
  const stub = (over: Record<string, unknown> = {}): Fetcher => async (p) => {
    const files: Record<string, unknown> = { 'manifest.json': good.manifest, 'two_game_recovery_m.json': good.m, 'names.json': good.names, 'zones.json': good.zones, 'outcome_codes.json': good.outcomes, 'chance_codes.json': good.chance, ...over }
    if (!(p in files)) throw new Error('HTTP 404 for ' + p)
    return files[p]
  }
  it('accepts a complete set', async () => { await expect(loadShared(stub())).resolves.toBeDefined() })
  it('rejects a missing m_T', async () => {
    await expect(loadShared(stub({ 'two_game_recovery_m.json': { m: { T1: 1 }, L: { T1: 0.1 } } }))).rejects.toThrow(/lacks m or L/)
  })
  it('rejects a manifest without m intervals', async () => {
    await expect(loadShared(stub({ 'manifest.json': { featured: 1, teams: [{ id: 1 }] } }))).rejects.toThrow(/no m_intervals/)
  })
  it('rejects an m interval missing for one tendency', async () => {
    const by = { ...intervals.by } as Record<string, unknown>
    delete by.T4
    await expect(loadShared(stub({ 'manifest.json': { ...good.manifest, m_intervals: { ...intervals, by } } }))).rejects.toThrow(/T4: no m interval/)
  })
  it("rejects an m interval whose m is not the study's m_T", async () => {
    const by = { ...intervals.by, T2: ci(2) }
    await expect(loadShared(stub({ 'manifest.json': { ...good.manifest, m_intervals: { ...intervals, by } } }))).rejects.toThrow(/T2: interval m 2 is not the study's m_T 1/)
  })
  it('rejects an m interval that does not hold its m', async () => {
    const by = { ...intervals.by, T1: { m: 1, lo: 1.5, hi: 3 } }
    await expect(loadShared(stub({ 'manifest.json': { ...good.manifest, m_intervals: { ...intervals, by } } }))).rejects.toThrow(/T1: interval 1.5 to 3 does not hold m 1/)
  })
  it('rejects a team file for another team', async () => {
    await expect(loadTeam(1, stub({ 'scouting_1.json': { meta: { team_id: 2 } } }))).rejects.toThrow(/is for team 2/)
  })
  it('rejects a team file without T6_direct', async () => {
    const doc = { meta: { team_id: 1 }, offense: { players: { 5: { tracked: { T6: { x: 0, n: 0 } } } } } }
    await expect(loadTeam(1, stub({ 'scouting_1.json': doc }))).rejects.toThrow(/no T6_direct/)
  })
  it('rejects an outcome-code file with no codes', async () => {
    await expect(loadShared(stub({ 'outcome_codes.json': { source: '', codes: {} } }))).rejects.toThrow(/no codes/)
  })
  it('rejects a chance-code file with no outcome codes', async () => {
    await expect(loadShared(stub({ 'chance_codes.json': { source: '', startType: { FGM: 'x' } } }))).rejects.toThrow(/chance_codes/)
  })
  it('rejects a team file without the most-common-spot fields', async () => {
    const doc = { meta: { team_id: 1 }, offense: { players: { 5: { tracked: { T6_direct: { x: 0, n: 0 } } } } } }
    await expect(loadTeam(1, stub({ 'scouting_1.json': doc }))).rejects.toThrow(/most-common-spot/)
  })
  it('propagates a missing file', async () => {
    const inner = stub()
    const get: Fetcher = async (p) => { if (p === 'names.json') throw new Error('HTTP 404 for ' + p); return inner(p) }
    await expect(loadShared(get)).rejects.toThrow(/404/)
  })
})
