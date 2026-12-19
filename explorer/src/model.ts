// Display model: turns one player's JSON into the rows the cards print. Pure functions, no DOM, so the unit tests can check
// the blend formula and that no rate is ever produced without its count. Numbers come from the data and from the study's
// m_T and L_T; nothing here holds one.
import type { MDoc, Manifest, MInterval, OffencePlayer, Scouting, Spot, TKey, XN, Counts, Closeouts } from './data'
import type { LinkRef } from './evidence'

// ---------------------------------------------------------------- the blend
/** S = (x + m L) / (n + m): the tracked rate pulled toward the league average L with prior strength m. */
export function blend(x: number, n: number, m: number, L: number): number {
  return (x + m * L) / (n + m)
}
/** A tracked tendency is shown blended whenever it has any tracked trial. The study tested blending every number, so the display has no
 *  switch at m_T (at n = m the blend still gives the league average half the weight); n = 0 is the "0 tracked" state instead. */
export const isBlended = (n: number): boolean => n > 0

// ---------------------------------------------------------------- formatting
export const fmtInt = (v: number): string => Math.round(v).toLocaleString('en-US')
export const countText = (c: XN): string => `${c.x}/${c.n}`
export function fmtPct(r: number): string { return `${Math.round(r * 100)}%` }
export function fmtPer100(r: number): string { return `${(r * 100).toFixed(1)}`}
export function fmtFt(v: number | undefined): string { return v === undefined ? 'n/a' : `${v.toFixed(1)} ft` }

export interface MetricDef { key: TKey; mKey: string; label: string; note?: string; unit: string; fmt: (r: number) => string; suffix?: string }
export const METRICS: MetricDef[] = [
  { key: 'T1', mKey: 'T1', label: 'Three-point share of attempts', unit: 'shots', fmt: fmtPct },
  { key: 'T2', mKey: 'T2', label: 'Drives to the left', note: 'of drives left or right', unit: 'drives', fmt: fmtPct },
  { key: 'T3', mKey: 'T3', label: 'Drive ends in a kick-out', unit: 'drives', fmt: fmtPct },
  { key: 'T4', mKey: 'T4', label: 'Drive ends in a shot at the rim', unit: 'drives', fmt: fmtPct },
  { key: 'T5', mKey: 'T5', label: 'Drive comes off a pick', unit: 'drives', fmt: fmtPct },
  { key: 'T6_direct', mKey: 'T6', label: 'Pick-and-roll handler rate, direct picks', note: 'per 100 possessions (post hoc: direct picks only)', unit: 'possessions', fmt: fmtPer100 },
]

export interface Prior { m: number; L: number; ci?: MInterval }
export function priorFor(def: MetricDef, md: MDoc, manifest: Manifest): Prior {
  const ci = manifest.m_intervals?.by?.[def.mKey]       // T6-direct uses T6's m_T, so T6's interval
  if (def.key === 'T6_direct') return { m: manifest.t6_direct.m, L: manifest.t6_direct.L, ci }
  return { m: md.m[def.mKey], L: md.L[def.mKey], ci }
}

// ---------------------------------------------------------------- the trust verdict (display rule set after the study)
/** How much of the blend's weight his own tracked plays carry: w = n / (n + m). At n = m it is one half. */
export const ownWeight = (n: number, m: number): number => n / (n + m)
/** Two bands, split where his own number gets half the weight: n < m leans on the league, n >= m on his games. The split is
 *  the blend's own half-weight point (m), not a cut-off chosen for the page; the study measured m, not whether a given w helps. */
export type VerdictBand = 'league' | 'games'
export function verdictBand(n: number, m: number): VerdictBand {
  return n < m ? 'league' : 'games'
}
export const verdictText = (band: VerdictBand, pct: number): string =>
  band === 'league' ? `Leans on the league: his games carry ${pct}%` : `Leans on his games: ${pct}%`
export interface Verdict { w: number; band: VerdictBand; text: string; tip: string }
const one = (v: number): string => v.toFixed(1)
/** The verdict for a tracked tendency with n tracked trials and the study's m and its interval. None without an m, an
 *  interval, or a tracked trial (the "0 tracked" state already says there is nothing to weigh). */
export function verdict(n: number, m: number | undefined, unit: string, ci: MInterval | undefined): Verdict | null {
  if (n <= 0 || m === undefined || !Number.isFinite(m) || !ci) return null
  const w = ownWeight(n, m)
  const band = verdictBand(n, m)
  const tip = `Weight on his own tracked games in the blend, n/(n+m); half at m = ${one(ci.m)} ${unit} `
    + `(post hoc 95% range ${one(ci.lo)} to ${one(ci.hi)}).`
  return { w, band, text: verdictText(band, Math.round(w * 100)), tip }
}

export function tooltip(games: number, m: number, unit: string): string {
  return `${games} games of tracking, blended toward the league average; his own number counts as much as the league's at about ${Math.round(m)} ${unit}.`
}

// ---------------------------------------------------------------- cells
export interface SeasonCell { x: number; n: number; count: string; rate: string | null; flag?: string }
export interface TrackedCell {
  x: number; n: number; count: string
  headline: string | null          // the shown value (T-rows only); counts-only rows have none
  blended: boolean; tip?: string
  zero: boolean                    // no tracked trials: shown as "0 tracked", never a rate or a blended number
  raw?: string                     // the raw tracked rate, T-rows only, shown small beside the blended headline whenever n > 0
  verdict?: Verdict                // T-rows with an m only: how much his two games count (see verdict())
}
export interface Row { id: string; label: string; note?: string; season: SeasonCell | null; tracked: TrackedCell; metric?: MetricDef; flag?: string; link: LinkRef }
export interface Section { id: string; title: string; rows: Row[] }

const rateOf = (c: XN, fmt: (r: number) => string): string | null => (c.n > 0 ? fmt(c.x / c.n) : null)

function seasonCell(c: XN | undefined, fmt: (r: number) => string): SeasonCell | null {
  if (!c) return null
  return { x: c.x, n: c.n, count: countText(c), rate: rateOf(c, fmt) }
}

function metricRow(def: MetricDef, p: OffencePlayer, md: MDoc, manifest: Manifest, games: number): Row {
  const t = p.tracked[def.key]
  const s = p.season.metrics?.[def.key]
  const { m, L, ci } = priorFor(def, md, manifest)
  const zero = t.n === 0
  const blended = isBlended(t.n)
  const S = blend(t.x, t.n, m, L)
  const season = seasonCell(s, def.fmt)
  let flag: string | undefined
  if (s && (t.x > s.x || t.n > s.n)) flag = 'Tracked count is above the season total (the season file counts some actions differently: direct picks only, no fouled misses).'
  return {
    id: def.key, label: def.label, note: def.note, season, metric: def, flag, link: { k: 'metric', key: def.key },
    tracked: {
      x: t.x, n: t.n, count: countText(t),
      headline: blended ? def.fmt(S) : null,
      blended, zero, tip: blended ? tooltip(games, m, def.unit) : undefined,
      raw: t.n > 0 ? def.fmt(t.x / t.n) : undefined,
      verdict: verdict(t.n, m, def.unit, ci) ?? undefined,
    },
  }
}

function plainRow(id: string, label: string, season: XN | undefined, tracked: XN, link: LinkRef, note?: string): Row {
  return {
    id, label, note, link, season: seasonCell(season, fmtPct),
    tracked: { x: tracked.x, n: tracked.n, count: countText(tracked), headline: null, blended: false, zero: tracked.n === 0 },
  }
}

export const snakeToCamel = (s: string): string => s.replace(/_([a-z])/g, (_, c: string) => c.toUpperCase())
export const prettify = (s: string): string => s.replace(/_/g, ' ').replace(/([a-z])([A-Z])/g, '$1 $2').toLowerCase()

const END_OTHER = ['pullup', 'interior_pass', 'pullout', 'turnover', 'stoppage']
export const COVERAGES = ['over', 'under', 'switch', 'ice', 'blitz']

export function offenceSections(p: OffencePlayer, md: MDoc, manifest: Manifest): Section[] {
  const games = p.tracked_games.length
  const row = (k: TKey) => metricRow(METRICS.find((d) => d.key === k)!, p, md, manifest, games)
  const sh = p.season.shots
  const dr = p.season.drives
  const tsh = p.actions.shots
  const dn = p.actions.drives.n
  const shooting: Row[] = [row('T1')]
  if (sh) {
    shooting.push(plainRow('catch', 'Catch-and-shoot attempts', sh.catch_and_shoot_attempt_mix, { x: tsh.catch_and_shoot.n, n: tsh.field_goals.n }, { k: 'shot', kind: 'catch' }, 'of field-goal attempts; provider flag, includes layups and dunks off a catch'))
    shooting.push(plainRow('dribble', 'Off-the-dribble attempts', sh.off_dribble_attempt_mix, { x: tsh.not_catch_and_shoot.n, n: tsh.field_goals.n }, { k: 'shot', kind: 'dribble' }, 'tracked: not flagged catch-and-shoot'))
  }
  const drives: Row[] = [row('T2'), row('T3'), row('T4'), row('T5')]
  if (dr) {
    for (const k of END_OTHER) {
      drives.push(plainRow(`end-${k}`, `Drive ends: ${prettify(k)}`, dr.end_type[k], { x: p.actions.drives.by_endType[snakeToCamel(k)] ?? 0, n: dn }, { k: 'end', end: snakeToCamel(k) }))
    }
  }
  const picks: Row[] = [row('T6_direct')]
  return [
    { id: 'shooting', title: 'Shooting', rows: shooting },
    { id: 'drives', title: 'Drives', rows: drives },
    { id: 'picks', title: 'Pick-and-roll as ball handler', rows: picks },
  ]
}

export interface CoverageRow { id: string; coverage: string; season: XN | null; shot: SeasonCell | null; pass: SeasonCell | null; turnover: SeasonCell | null; tracked: number; link: LinkRef }

export function coverageRows(p: OffencePlayer): CoverageRow[] {
  const vs = p.season.picks?.handler.vs_coverage ?? {}
  const tr = p.actions.picks_as_handler.by_bhrDefType
  const out: CoverageRow[] = []
  for (const c of COVERAGES) {
    const s = vs[c]
    const t = tr[c] ?? 0
    if ((!s || s.n === 0) && t === 0) continue
    const cell = (k: string): SeasonCell | null => (s ? seasonCell({ x: s[k] ?? 0, n: s.n }, fmtPct) : null)
    out.push({ id: c, coverage: c, season: s ? { x: s.n, n: s.n } : null, shot: cell('shot_taken'), pass: cell('pass'), turnover: cell('turnover'), tracked: t, link: { k: 'cover', cover: c } })
  }
  return out
}

// ---------------------------------------------------------------- isolations
/** Outcomes are a list per isolation, so their counts can sum to more than n: shown as counts, never as shares of n. */
export function isolationModel(p: OffencePlayer): { n: number; outcomes: [string, number][] } {
  const iso = p.actions.isolations
  return { n: iso.n, outcomes: Object.entries(iso.by_outcome).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])) }
}

// ---------------------------------------------------------------- season header
export function seasonGames(p: OffencePlayer): { text: string; games: number | null } {
  const g = p.season.games_played
  if (!p.season.present || !g) return { text: 'no season row', games: null }
  const vals = Object.values(g)
  const first = vals[0]
  if (vals.every((v) => v === first)) return { text: `${first}`, games: first }
  return { text: Object.entries(g).map(([k, v]) => `${v} ${k}`).join(' / '), games: Math.max(...vals) }
}

/** SkillCorner's `far`, `backcourt` and `ra` regions get plain names on the page. */
export const ZONE_NAMES: Record<string, string> = { far: 'Deep (well beyond the arc)', backcourt: 'Backcourt', ra: 'restricted area' }
/** On the court, where space is short: the side is plain from where the name sits, so "left corner three" is "corner 3". */
export const ZONE_SHORT: Record<string, string> = { far: 'deep', ra: 'restricted' }
export const zoneShort = (region: string): string =>
  ZONE_SHORT[region] ?? region.replace(/^(left|right) /, '').replace(/ three$/, ' 3').replace(/ two$/, ' 2')
export const zoneName = (region: string): string => ZONE_NAMES[region] ?? region

export function usualZone(s: Spot): { region: string; count: string } | null {
  const z = Object.entries(s.zones)
  if (!z.length) return null
  const best = z.sort((a, b) => b[1].x - a[1].x || a[0].localeCompare(b[0]))[0]
  return { region: zoneName(best[0]), count: countText(best[1]) }
}

// ---------------------------------------------------------------- most common spot, hollow markers, stacks
/** "25% of his half-court time within 6 ft of it" with its count; null when the player has no tracked frames. */
export function peakLine(s: Spot, radiusFt: number): { text: string; count: string } | null {
  const ps = s.peak_share
  if (!s.frames || !ps || ps.n === 0) return null
  return { text: `${fmtPct(ps.x / ps.n)} of his half-court time within ${fmtNum(radiusFt)} ft of it`, count: `${countText(ps)} frames` }
}
export const fmtNum = (v: number): string => (Number.isInteger(v) ? String(v) : v.toFixed(1))

export const isHollow = (possessions: number, minSolid: number): boolean => possessions < minSolid

export interface Spotted { id: string; x: number; y: number; possessions: number }
export interface Stack { key: string; x: number; y: number; ids: string[] }
/** Players whose most common spots coincide exactly share one marker. Members sorted by possessions (most first), then id. */
export function groupStacks(items: Spotted[]): Stack[] {
  const by = new Map<string, Spotted[]>()
  for (const it of items) {
    const k = `${it.x}|${it.y}`
    by.set(k, [...(by.get(k) ?? []), it])
  }
  return [...by.entries()].sort((a, b) => a[0].localeCompare(b[0])).map(([key, v]) => ({
    key, x: v[0].x, y: v[0].y,
    ids: [...v].sort((a, b) => b.possessions - a.possessions || a.id.localeCompare(b.id)).map((m) => m.id),
  }))
}

/** Outcome codes shown with SkillCorner's own words (outcome_codes.json); a code the dictionary does not list gets null. */
export function outcomeWords(codes: string[], dict: Record<string, string>): [string, string | null][] {
  return codes.map((c) => [c, dict[c] ?? null])
}

export function surname(name: string): string {
  const t = name.trim().split(/\s+/)
  return t[t.length - 1]
}
/** Short on-court labels: the surname, or "I. Surname" when two players share one. */
export function labels(names: Record<string, string>): Record<string, string> {
  const count: Record<string, number> = {}
  for (const n of Object.values(names)) count[surname(n)] = (count[surname(n)] ?? 0) + 1
  return Object.fromEntries(Object.entries(names).map(([id, n]) => [id, count[surname(n)] > 1 ? `${n[0]}. ${surname(n)}` : surname(n)]))
}

// ---------------------------------------------------------------- defence
export interface DefenderModel {
  possessions: number
  ballCoverages: { n: number; items: [string, number][] }
  screenerCoverages: { n: number; items: [string, number][] }
  matchups: { id: string; possessions: number }[]
  switchPairs: SeasonCell | null
  closeouts: Closeouts
}
const sortedCounts = (c: Counts): [string, number][] => Object.entries(c).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))

export function defenderModel(doc: Scouting, id: string): DefenderModel {
  const d = doc.defense
  const pk = d.picks_defended.by_defender[id]
  const matchups = Object.entries(d.matchups.pairs)
    .filter(([k]) => k.split('|')[0] === id)
    .map(([k, v]) => ({ id: k.split('|')[1], possessions: v.possessions }))
    .sort((a, b) => b.possessions - a.possessions || a.id.localeCompare(b.id))
  const sw = d.matchups.by_defender_switch_pairs[id]
  return {
    possessions: d.players[id].possessions,
    ballCoverages: { n: pk?.as_ball_defender.n ?? 0, items: sortedCounts(pk?.as_ball_defender.by_bhrDefType ?? {}) },
    screenerCoverages: { n: pk?.as_screener_defender.n ?? 0, items: sortedCounts(pk?.as_screener_defender.by_scrDefType ?? {}) },
    matchups,
    switchPairs: seasonCell(sw, fmtPct),
    closeouts: d.closeouts.by_defender[id] ?? { n: 0 },
  }
}

export function teamCoverageMix(doc: Scouting): [string, number][] { return sortedCounts(doc.defense.picks_defended.by_coverage) }

/** Every rate string this model emits must come with its count; used by the unit test. */
export function everyRateHasCount(sections: Section[]): boolean {
  return sections.every((s) => s.rows.every((r) => {
    if (r.season && r.season.rate !== null && !/^\d+\/\d+$/.test(r.season.count)) return false
    if (r.tracked.zero && (r.tracked.headline !== null || r.tracked.blended)) return false
    return r.tracked.headline === null || /^\d+\/\d+$/.test(r.tracked.count)
  }))
}
