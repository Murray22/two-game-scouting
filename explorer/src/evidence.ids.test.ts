// Evidence by play id (LESSONS 25). For every number on every card (all players, both tabs, all three teams) the plays the page opens are compared, as
// sets of ids, with an independent rebuild from the raw event tables (tests/evidence_oracle.py, which imports nothing from scripts/): the fits, the
// exceptions, their disjointness and union, and the replay each row opens (its possession, its frame, the lead). A wrong play with the right count fails here.
import { spawnSync } from 'node:child_process'
import { existsSync, readFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { resolve } from 'node:path'
import { beforeAll, describe, expect, it } from 'vitest'
import type { MDoc, Manifest, Scouting } from './data'
import { defenderLinks, offenceLinks } from './cardLinks'
import { evidenceFor, refKey, targetForRow, type EvCtx, type EvDoc, type EvRow } from './evidence'
import { EVENT_LEAD_FRAMES, type LayersDoc } from './layers'

const DIR = resolve(__dirname, '../public/data')
const REPO = resolve(__dirname, '../..')
const haveData = existsSync(resolve(DIR, 'manifest.json')) && existsSync(resolve(DIR, 'evidence_1328.json'))
const read = <T,>(f: string): T => JSON.parse(readFileSync(resolve(DIR, f), 'utf8')) as T

interface Oracle { numbers: Record<string, { items: string[]; exceptions: string[]; frames?: Record<string, number> }>; frames: Record<string, { kind: string; game: number; frame: number; poss: string }> }
const EVENT_KINDS = new Set(['shot', 'drive', 'pick', 'iso', 'dpick', 'closeout', 'pair'])

describe.skipIf(!haveData)('what a number opens, by id, against the raw rebuild', () => {
  const manifest = read<Manifest>('manifest.json'), md = read<MDoc>('two_game_recovery_m.json'), names = read<Record<string, string>>('names.json')
  let oracle: Record<string, Oracle> = {}
  beforeAll(() => {
    const out = resolve(tmpdir(), `evidence_oracle_${process.pid}.json`)
    const run = spawnSync(resolve(REPO, '.venv/bin/python'), ['-I', resolve(REPO, 'tests/evidence_oracle.py'), '--out', out], { encoding: 'utf8' })
    if (run.status !== 0) throw new Error(`the oracle did not run (it must, the check is not optional): ${run.stderr}`)
    oracle = JSON.parse(readFileSync(out, 'utf8'))
  }, 120000)

  const teams = manifest.teams.map((t) => {
    const doc = read<Scouting>(`scouting_${t.id}.json`), ldoc = read<LayersDoc>(`layers_${t.id}.json`), edoc = read<EvDoc>(`evidence_${t.id}.json`)
    const gameOrder = [...doc.meta.games].sort((a, b) => a.date.localeCompare(b.date)).map((g) => g.game_id)
    return { id: t.id, doc, ctx: { doc, ldoc, edoc, names, gameOrder } as EvCtx }
  })
  const all = () => teams.flatMap((t) => Object.keys(t.doc.offense.players).flatMap((id) => [
    ...offenceLinks(t.doc.offense.players[id], md, manifest).map((l) => ({ t, id, ref: l.ref })), ...defenderLinks(t.doc, id).map((l) => ({ t, id, ref: l.ref }))]))

  it('items and exceptions are the oracle\'s ids, as sets, for every card number', () => {
    let n = 0
    const bad: string[] = []
    for (const { t, id, ref } of all()) {
      const want = oracle[String(t.id)].numbers[`${id}|${refKey(ref)}`]
      if (!want) { bad.push(`${t.id} ${id} ${refKey(ref)}: the oracle has no such number`); continue }
      const e = evidenceFor(ref, id, t.ctx)
      const key = (rows: EvRow[]) => rows.map((r) => r.id).sort()
      const items = key(e.items), exc = key(e.exceptions)
      n++
      if (JSON.stringify(items) !== JSON.stringify(want.items)) bad.push(`${t.id} ${id} ${refKey(ref)} fits: page ${items.length} ids vs raw ${want.items.length}; differ at ${items.find((x) => !want.items.includes(x)) ?? want.items.find((x) => !items.includes(x))}`)
      if (JSON.stringify(exc) !== JSON.stringify(want.exceptions)) bad.push(`${t.id} ${id} ${refKey(ref)} exceptions: page ${exc.length} ids vs raw ${want.exceptions.length}; differ at ${exc.find((x) => !want.exceptions.includes(x)) ?? want.exceptions.find((x) => !exc.includes(x))}`)
      const fit = new Set(want.items)
      if (want.exceptions.some((x) => fit.has(x))) bad.push(`${t.id} ${id} ${refKey(ref)}: the oracle's own fits and exceptions overlap`)
    }
    console.info(`evidence by id: ${n} card numbers compared with the raw rebuild, ${bad.length} differences`)
    expect(n).toBeGreaterThan(1000)
    expect(bad.slice(0, 5)).toEqual([])
  })

  it('every row opens the replay of its own possession, at its own frame, with the lead its kind gets', () => {
    let rows = 0
    const bad: string[] = []
    for (const { t, id, ref } of all()) {
      const o = oracle[String(t.id)]
      const want = o.numbers[`${id}|${refKey(ref)}`]
      const e = evidenceFor(ref, id, t.ctx)
      for (const r of [...e.items, ...e.exceptions]) {
        const target = targetForRow(r, id, 'x')
        const f = o.frames[r.id]
        const frame = want.frames?.[r.id] ?? f?.frame
        rows++
        if (frame === undefined) { bad.push(`${refKey(ref)} ${r.id}: no raw frame`); continue }
        const poss = f?.poss ?? r.id.split('|')[0]
        const game = f?.game ?? Number(r.id.split('-')[1])
        if (target.frame !== frame) bad.push(`${t.id} ${id} ${refKey(ref)} ${r.id}: opens at frame ${target.frame}, the raw event is at ${frame}`)
        if (target.poss !== poss) bad.push(`${t.id} ${id} ${refKey(ref)} ${r.id}: opens possession ${target.poss}, the raw event is in ${poss}`)
        if (target.game !== game) bad.push(`${t.id} ${id} ${refKey(ref)} ${r.id}: opens game ${target.game}, the raw event is in ${game}`)
        if (EVENT_KINDS.has(r.kind) && target.lead !== EVENT_LEAD_FRAMES) bad.push(`${refKey(ref)} ${r.id}: lead ${target.lead}, events open ${EVENT_LEAD_FRAMES} frames early`)
        if (r.kind === 'poss' && target.lead !== 0) bad.push(`${refKey(ref)} ${r.id}: a possession row opens at its start`)
        if (target.player !== id) bad.push(`${refKey(ref)} ${r.id}: rings ${target.player}, not the card's player ${id}`)
      }
    }
    console.info(`replay targets: ${rows} rows checked against the raw frames, ${bad.length} differences`)
    expect(rows).toBeGreaterThan(10000)
    expect(bad.slice(0, 5)).toEqual([])
  })
})
