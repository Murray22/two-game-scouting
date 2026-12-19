// Every number on a profile card that opens its plays, with the x and n the card prints for it, derived from the same model the card renders
// (model.ts). The unit tests hold each of these to the plays it opens (evidence.test.ts); the browser check reads the numbers back out of the
// page's own text and does the same (checks/evidence_check.mjs), so a number that lost its link cannot go unnoticed.
import type { MDoc, Manifest, OffencePlayer, Scouting } from './data'
import type { LinkRef } from './evidence'
import { coverageRows, defenderModel, isolationModel, offenceSections } from './model'

export interface CardLink { ref: LinkRef; x: number; n: number | null; where: string }

/** The offence card: tracked cells with trials, tracked picks per coverage, isolations and the possessions line. A cell with no tracked trials says "0 tracked" and has no plays. */
export function offenceLinks(p: OffencePlayer, md: MDoc, manifest: Manifest): CardLink[] {
  const out: CardLink[] = []
  for (const s of offenceSections(p, md, manifest)) {
    for (const r of s.rows) {
      if (r.tracked.zero) continue
      out.push({ ref: r.link, x: r.tracked.x, n: r.link.k === 'metric' && r.link.key === 'T6_direct' ? null : r.tracked.n, where: `${s.id}/${r.id}` })
    }
  }
  for (const c of coverageRows(p)) if (c.tracked > 0) out.push({ ref: c.link, x: c.tracked, n: null, where: `coverage/${c.id}` })
  const iso = isolationModel(p)
  if (iso.n > 0) {
    out.push({ ref: { k: 'iso' }, x: iso.n, n: null, where: 'isolations/n' })
    for (const [k, v] of iso.outcomes) out.push({ ref: { k: 'iso', outcome: k }, x: v, n: iso.n, where: `isolations/${k}` })
  }
  if (p.possessions.offense > 0) out.push({ ref: { k: 'offposs' }, x: p.possessions.offense, n: null, where: 'possessions' })
  return out
}

/** The defender card: possessions, coverages used (as the ball handler's and as the screener's defender), the eight matchups shown, switch pairs, closeouts and their three medians. */
export function defenderLinks(doc: Scouting, id: string): CardLink[] {
  const d = defenderModel(doc, id)
  const out: CardLink[] = []
  if (d.possessions > 0) out.push({ ref: { k: 'defposs' }, x: d.possessions, n: null, where: 'possessions' })
  if (d.ballCoverages.n > 0) out.push({ ref: { k: 'dball' }, x: d.ballCoverages.n, n: null, where: 'ball/n' })
  for (const [k, v] of d.ballCoverages.items) out.push({ ref: { k: 'dball', cover: k }, x: v, n: d.ballCoverages.n, where: `ball/${k}` })
  if (d.screenerCoverages.n > 0) out.push({ ref: { k: 'dscr' }, x: d.screenerCoverages.n, n: null, where: 'scr/n' })
  for (const [k, v] of d.screenerCoverages.items) out.push({ ref: { k: 'dscr', cover: k }, x: v, n: d.screenerCoverages.n, where: `scr/${k}` })
  for (const m of d.matchups.slice(0, MATCHUPS_SHOWN)) out.push({ ref: { k: 'match', opp: m.id }, x: m.possessions, n: d.possessions, where: `match/${m.id}` })
  if (d.switchPairs && d.switchPairs.n > 0) out.push({ ref: { k: 'switch' }, x: d.switchPairs.x, n: d.switchPairs.n, where: 'switch' })
  if (d.closeouts.n > 0) out.push({ ref: { k: 'closeouts' }, x: d.closeouts.n, n: null, where: 'closeouts/n' })
  for (const [stat, key] of [['start', 'start_distance'], ['touch', 'touch_distance'], ['end', 'end_distance']] as const) {
    const v = d.closeouts[key]
    if (v && v.n > 0) out.push({ ref: { k: 'closeouts', stat }, x: v.n, n: null, where: `closeouts/${stat}` })
  }
  return out
}
/** How many matched players the defender card lists (the top ones by possessions). */
export const MATCHUPS_SHOWN = 8
