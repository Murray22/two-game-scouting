// The layers' data and rules: what each layer draws and counts for a selection (a player, or the team) under the game and
// play-type filters. Pure functions over `layers_<team>.json` (scripts/layers.py); no DOM. The browser only displays: chip counts for
// the whole team with no filter are meta.counts as written by the script, never recounted here.
import type { Fetcher, XN } from './data'

export type LayerKey = 'shots' | 'zones' | 'drives' | 'passes' | 'picks'
export const LAYER_KEYS: LayerKey[] = ['shots', 'zones', 'drives', 'passes', 'picks']
export type EventLayer = Exclude<LayerKey, 'zones'>
export const LAYER_LABEL: Record<LayerKey, string> = { shots: 'Shots', zones: 'Season zones', drives: 'Drives', passes: 'Passes', picks: 'Picks' }

export type PlayFilter = 'all' | 'half' | 'trans'
export interface Filters { game: number | null; play: PlayFilter }
export const NO_FILTER: Filters = { game: null, play: 'all' }

export interface BaseEvent { id: string; game: number; period: number; clock: number; frame: number; poss: string; chance: string; transition: boolean; player: number; loc: [number, number] | null }
export interface Shot extends BaseEvent { made: boolean; three: boolean; assisted: boolean; assistOpp: boolean; passer: number | null; type?: string | null; dist?: number; contest?: string | null }
export interface Drive extends BaseEvent { end: [number, number] | null; endClass: string; endType?: string | null; direction?: string | null; category?: string | null; direct?: boolean }
export interface Pass extends BaseEvent {
  recv: [number, number] | null; receiver: number | null; selfPass: boolean; assist: boolean; assistOpp: boolean; shot: string | null; shotMade?: boolean | null
  complete?: boolean; turnover?: boolean; scoredOffPass?: boolean
}
export interface PickEv extends BaseEvent { handler: number; screener: number; handlerCover: string | null; screenerCover: string | null; direct: boolean }
export type LEvent = Shot | Drive | Pass | PickEv

export interface ChanceRow { c: string; shots?: number[]; drives?: number[]; passes?: number[]; picks?: number[]; screens?: number[] }   // only the non-empty lists are written
export interface SeasonZones { games_played?: number; attempts: XN; zones: Record<string, XN> }
export interface LPlayer {
  name: string; shots: number[]; drives: number[]; passes: number[]; self_passes: number[]; picks: number[]; screens: number[]
  chances: ChanceRow[]; season_zones: SeasonZones | null
}
export interface Chance {
  id: string; game: number; period: number; clock0: number; clock1: number; f0: number; f1: number; frames: number; poss: string
  start: string; outcome: string; pts: number; transition: boolean; usable: boolean; on: number[]
}
export type CountBlock = Record<string, number>
export interface LayersDoc {
  meta: { team_id: number; team_name: string; games: number[]; replay: Record<string, string>; counts: Partial<Record<'shots' | 'drives' | 'passes' | 'picks' | 'chances' | 'shots_provider_assisted', CountBlock>> }
  events: { shots: Shot[]; drives: Drive[]; passes: Pass[]; picks: PickEv[] }
  players: Record<string, LPlayer>
  chances: Chance[]
  receivers_not_placed: { id: string; game: number; reason: string }[]
}

export async function loadLayers(id: number, get: Fetcher): Promise<LayersDoc> {
  const doc = await get(`layers_${id}.json`) as LayersDoc
  if (doc?.meta?.team_id !== id) throw new Error(`layers_${id}.json is for team ${doc?.meta?.team_id}`)
  const c = doc.meta.counts
  if (!c?.shots || !c.drives || !c.passes || !c.picks || !c.chances) throw new Error(`layers_${id}.json has no meta.counts (rerun scripts/layers.py and the export)`)
  return doc
}

// ---------------------------------------------------------------- which layers are on
/** The arrow layers. They are drawn one at a time unless Overlay is on: drives and passes together cross the whole court. */
export const ARROW_LAYERS: LayerKey[] = ['drives', 'passes']
/** Turn a layer chip on or off. Turning an arrow layer on with Overlay off turns the other arrow layer off. The set keeps the order layers were turned on. */
export function toggleLayer(active: Set<LayerKey>, k: LayerKey, overlay: boolean): Set<LayerKey> {
  const n = new Set(active)
  if (n.has(k)) { n.delete(k); return n }
  if (!overlay && ARROW_LAYERS.includes(k)) for (const o of ARROW_LAYERS) n.delete(o)
  n.add(k)
  return n
}
/** Overlay switched off: of the arrow layers that are on, the one turned on last stays. */
export function oneArrowLayer(active: Set<LayerKey>): Set<LayerKey> {
  const on = [...active].filter((k) => ARROW_LAYERS.includes(k))
  if (on.length < 2) return active
  const n = new Set(active)
  for (const k of on.slice(0, -1)) n.delete(k)
  return n
}

// ---------------------------------------------------------------- filters
export const matchesFilters = (e: { game: number; transition: boolean }, f: Filters): boolean =>
  (f.game === null || e.game === f.game) && (f.play === 'all' || (f.play === 'half' ? !e.transition : e.transition))

// ---------------------------------------------------------------- what a layer draws
export type Role = 'handler' | 'screener'
export interface Item { idx: number; ev: LEvent & Partial<Shot & Drive & Pass & PickEv>; role?: Role }
export interface Hidden { key: string; n: number }
export interface LayerView { layer: EventLayer; items: Item[]; total: number; drawn: number; hidden: Hidden[]; selfPasses: number }

export const HIDDEN_WORDS: Record<string, string> = {
  no_location: 'have no location in the data',
  no_end_location: 'have no end location in the data',
  no_passer_location: 'have no passer location in the data',
  no_end_frame: 'incomplete passes with no end frame, so no receiver position',
  no_receiver_id: 'turnovers with no receiver named',
  frame_not_in_tracking: 'receiver not placed: the end frame has no tracked players (dead time)',
  receiver_not_in_frame: 'receiver not in the tracked frame',
}

const tally = (keys: string[]): Hidden[] => {
  const m = new Map<string, number>()
  for (const k of keys) m.set(k, (m.get(k) ?? 0) + 1)
  return [...m].map(([key, n]) => ({ key, n })).sort((a, b) => b.n - a.n || a.key.localeCompare(b.key))
}

/** The events a layer draws for the selected player (`null` = the whole team) under the filters, with what is counted but not drawn. */
export function layerView(doc: LayersDoc, layer: EventLayer, player: string | null, f: Filters): LayerView {
  const evs = doc.events[layer] as Item['ev'][]
  const p = player !== null ? doc.players[player] : undefined
  let base: { idx: number; role?: Role }[]
  if (player === null) base = evs.map((_, idx) => ({ idx, ...(layer === 'picks' ? { role: 'handler' as Role } : {}) }))
  else if (!p) base = []
  else if (layer === 'picks') base = [...p.picks.map((idx) => ({ idx, role: 'handler' as Role })), ...p.screens.map((idx) => ({ idx, role: 'screener' as Role }))]
  else base = p[layer].map((idx) => ({ idx }))
  const unplaced = new Map(doc.receivers_not_placed.map((r) => [r.id, r.reason]))
  let selfPasses = 0
  if (layer === 'passes') {
    if (player === null) selfPasses = evs.filter((e) => e.selfPass && matchesFilters(e, f)).length
    else if (p) selfPasses = p.self_passes.filter((i) => matchesFilters(evs[i], f)).length
    if (player === null) base = base.filter((b) => !evs[b.idx].selfPass)       // a self-pass is a split touch: never a pass, never an arrow
  }
  const kept = base.filter((b) => matchesFilters(evs[b.idx], f))
  const items: Item[] = [], hid: string[] = []
  for (const b of kept) {
    const ev = evs[b.idx]
    let why: string | null = null
    if (layer === 'passes') { if (!ev.loc) why = 'no_passer_location'; else if (!ev.recv) why = unplaced.get(ev.id) ?? 'receiver_not_in_frame' }
    else if (layer === 'drives') { if (!ev.loc || !ev.end) why = 'no_end_location' }
    else if (!ev.loc) why = 'no_location'
    if (why) hid.push(why); else items.push({ idx: b.idx, ev, ...(b.role ? { role: b.role } : {}) })
  }
  return { layer, items, total: kept.length, drawn: items.length, hidden: tally(hid), selfPasses }
}

/** The one meta.counts number each layer's chip shows for the whole team with nothing filtered. */
export function metaCount(doc: LayersDoc, layer: EventLayer): number {
  const c = doc.meta.counts
  const v = layer === 'shots' ? c.shots?.located : layer === 'drives' ? c.drives?.with_end : layer === 'passes' ? c.passes?.non_self_arrows : c.picks?.located
  if (typeof v !== 'number') throw new Error(`meta.counts has no number for ${layer}`)
  return v
}

// ---------------------------------------------------------------- season zones
export const ZONE_ORDER = ['restricted_area', 'paint_non_ra', 'mid_range', 'corner_3', 'above_break_3']
export const ZONE_WORDS: Record<string, string> = {
  restricted_area: 'Restricted area', paint_non_ra: 'Paint, outside the restricted area', mid_range: 'Mid-range', corner_3: 'Corner three', above_break_3: 'Above-break three',
}
export interface ZoneView { zones: { zone: string; label: string; x: number; n: number }[]; attempts: XN; otherAttempts: number; players: number }

/** The player's season shot zones (x makes of n attempts in each of the five), or the sum over the roster's season rows for the team. */
export function zoneView(doc: LayersDoc, player: string | null): ZoneView | null {
  const rows = (player === null ? Object.values(doc.players) : doc.players[player] ? [doc.players[player]] : []).map((p) => p.season_zones).filter((z): z is SeasonZones => !!z)
  if (!rows.length) return null
  const zones = ZONE_ORDER.map((zone) => ({ zone, label: ZONE_WORDS[zone], x: rows.reduce((a, r) => a + (r.zones[zone]?.x ?? 0), 0), n: rows.reduce((a, r) => a + (r.zones[zone]?.n ?? 0), 0) }))
  const attempts = { x: rows.reduce((a, r) => a + r.attempts.x, 0), n: rows.reduce((a, r) => a + r.attempts.n, 0) }
  return { zones, attempts, otherAttempts: attempts.n - zones.reduce((a, z) => a + z.n, 0), players: rows.length }
}

// ---------------------------------------------------------------- chips
export interface Chip { n: number; tracked: boolean }
/** A layer chip's count for the current selection. Whole team, no filter: the number in meta.counts. Otherwise the drawn events. `tracked` false is the "0 tracked" state. */
export function chipCount(doc: LayersDoc, layer: LayerKey, player: string | null, f: Filters): Chip {
  if (layer === 'zones') {
    const z = zoneView(doc, player)
    return { n: z ? z.attempts.n : 0, tracked: !!z && z.attempts.n > 0 }
  }
  const v = layerView(doc, layer, player, f)
  const whole = player === null && f.game === null && f.play === 'all'
  return { n: whole ? metaCount(doc, layer) : v.drawn, tracked: v.total > 0 }
}

// ---------------------------------------------------------------- words for shots and passes
const nameOf = (names: Record<string, string>, id: number | null): string => (id === null ? 'a teammate' : names[String(id)] ?? `player ${id}`)

export interface ShotNote { assisted: boolean; noPassRecorded: boolean; text: string }
/** The shot's tooltip. The assisted ring is the provider's `assisted` flag and the passer is the shot row's `passer`; the pass it links to is only used to
 *  say whether a pass was recorded (9 provider-assisted shots in this build have none within 5 s: put-backs, lobs logged as turnovers). */
export function shotNote(doc: LayersDoc, s: Shot, names: Record<string, string>): ShotNote {
  const linked = linkedShots(doc)
  const noPassRecorded = s.assisted && !linked.has(s.id)
  const what = `${s.made ? 'Made' : 'Missed'} ${s.three ? 'three' : 'two'}`
  const bits = [what]
  if (s.assisted) bits.push(s.passer !== null ? `assisted by ${nameOf(names, s.passer)}` : 'assisted')
  else if (s.assistOpp && s.passer !== null) bits.push(`assist chance from ${nameOf(names, s.passer)}`)
  if (noPassRecorded) bits.push('no pass recorded')
  return { assisted: s.assisted, noPassRecorded, text: bits.join(', ') }
}
const linkCache = new WeakMap<LayersDoc, Set<string>>()
function linkedShots(doc: LayersDoc): Set<string> {
  let s = linkCache.get(doc)
  if (!s) { s = new Set(doc.events.passes.flatMap((p) => (p.shot ? [p.shot] : []))); linkCache.set(doc, s) }
  return s
}

/** The pass arrow's wording: "assist" only for the provider's flag; an assist chance is not an assist. */
export function assistNote(p: Pick<Pass, 'assist' | 'assistOpp'>): string {
  return p.assist ? 'assist' : p.assistOpp ? 'assist chance, no assist credited' : ''
}

// ---------------------------------------------------------------- the possession log and the replay targets
export const periodText = (p: number): string => (p <= 4 ? `Q${p}` : `OT${p - 4}`)
export function clockText(sec: number): string {
  const s = Math.max(0, Math.floor(sec))
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}

export interface LogCounts { shots: number; drives: number; passes: number; picks: number; screens: number }
export interface LogRow { chance: Chance; mine: ChanceRow | null; counts: LogCounts }
export interface LogOpts { gameOrder: number[]; result?: 'all' | 'scored' | 'none'; actedOnly?: boolean }

/** One row per chance, newest first (later game, later period, later in the period), under the filters. */
export function logRows(doc: LayersDoc, player: string | null, f: Filters, o: LogOpts): LogRow[] {
  const byId = new Map(doc.chances.map((c) => [c.id, c]))
  let rows: LogRow[]
  if (player === null) {
    const grouped = new Map<string, LogCounts>()
    const bump = (cid: string, k: keyof LogCounts) => { const g = grouped.get(cid) ?? { shots: 0, drives: 0, passes: 0, picks: 0, screens: 0 }; g[k]++; grouped.set(cid, g) }
    for (const s of doc.events.shots) bump(s.chance, 'shots')
    for (const d of doc.events.drives) bump(d.chance, 'drives')
    for (const p of doc.events.passes) if (!p.selfPass) bump(p.chance, 'passes')
    for (const k of doc.events.picks) bump(k.chance, 'picks')
    rows = doc.chances.map((chance) => ({ chance, mine: null, counts: grouped.get(chance.id) ?? { shots: 0, drives: 0, passes: 0, picks: 0, screens: 0 } }))
  } else {
    const p = doc.players[player]
    rows = (p?.chances ?? []).flatMap((m) => {
      const chance = byId.get(m.c)
      return chance ? [{ chance, mine: m, counts: { shots: m.shots?.length ?? 0, drives: m.drives?.length ?? 0, passes: m.passes?.length ?? 0, picks: m.picks?.length ?? 0, screens: m.screens?.length ?? 0 } }] : []
    })
  }
  rows = rows.filter((r) => matchesFilters(r.chance, f))
  if (o.result === 'scored') rows = rows.filter((r) => r.chance.pts > 0)
  if (o.result === 'none') rows = rows.filter((r) => r.chance.pts === 0)
  if (o.actedOnly && player !== null) rows = rows.filter((r) => Object.values(r.counts).some((n) => n > 0))
  const g = (id: number) => o.gameOrder.indexOf(id)
  return rows.sort((a, b) => g(b.chance.game) - g(a.chance.game) || b.chance.period - a.chance.period || a.chance.clock0 - b.chance.clock0 || b.chance.f0 - a.chance.f0)
}

export interface Mark { frame: number; label: string; id: string }
export interface ReplayTarget {
  game: number; poss: string; chance: string; frame: number; lead: number; player: string | null; title: string; sub: string; noFrames?: boolean
  marks?: Mark[]       // ticks the replay's scrubber shows instead of the player's own events (an evidence row: the event it opened on)
}
export interface TargetCtx { names?: Record<string, string>; codes?: { startType?: Record<string, string>; outcome?: Record<string, string> } }

/** A replay opened on an event starts this many frames (2 s at 25 fps) before it. */
export const EVENT_LEAD_FRAMES = 50
const KIND_WORDS: Record<string, string> = { shot: 'shot', drive: 'drive', pass: 'pass', pick: 'pick' }
export function targetForEvent(ev: LEvent & Partial<Shot & Drive & Pass & PickEv>, kind: 'shot' | 'drive' | 'pass' | 'pick', player: string | null, ctx: TargetCtx): ReplayTarget {
  const names = ctx.names ?? {}
  const who = nameOf(names, ev.player)
  let what: string = KIND_WORDS[kind]
  if (kind === 'shot') what = `${ev.made ? 'made' : 'missed'} ${ev.three ? 'three' : 'two'}`
  else if (kind === 'drive') what = `drive, ${ev.endClass ?? 'other'}`
  else if (kind === 'pass') what = ev.receiver ? `pass to ${nameOf(names, ev.receiver)}` : 'pass'
  else what = `pick for ${nameOf(names, ev.handler ?? null)}, screened by ${nameOf(names, ev.screener ?? null)}`
  return {
    game: ev.game, poss: ev.poss, chance: ev.chance, frame: ev.frame, lead: EVENT_LEAD_FRAMES, player,
    title: `${periodText(ev.period)} ${clockText(ev.clock)} · ${who}: ${what}`, sub: 'The whole possession plays from the tracking, starting a moment before this event.',
  }
}
export function targetForChance(doc: LayersDoc, c: Chance, player: string | null, ctx: TargetCtx): ReplayTarget {
  const start = ctx.codes?.startType?.[c.start] ?? c.start, out = ctx.codes?.outcome?.[c.outcome] ?? c.outcome
  return {
    game: c.game, poss: c.poss, chance: c.id, frame: c.f0, lead: 0, player, noFrames: c.frames === 0,
    title: `${periodText(c.period)} ${clockText(c.clock0)} · ${doc.meta.team_name} chance`,
    sub: `Began: ${start}. Ended: ${out}. ${c.pts} ${c.pts === 1 ? 'point' : 'points'}.`,
  }
}

/** The events of a possession for the scrubber's ticks: the selected player's, or the team's when nobody is selected. */
export function marksFor(doc: LayersDoc, poss: string, player: string | null): Mark[] {
  const out: Mark[] = []
  const mine = (e: BaseEvent, extra?: boolean) => e.poss === poss && (player === null || String(e.player) === player || !!extra)
  for (const s of doc.events.shots) if (mine(s)) out.push({ id: s.id, frame: s.frame, label: `shot: ${s.made ? 'made' : 'missed'}` })
  for (const d of doc.events.drives) if (mine(d)) out.push({ id: d.id, frame: d.frame, label: 'drive' })
  for (const p of doc.events.passes) if (!p.selfPass && mine(p)) out.push({ id: p.id, frame: p.frame, label: 'pass' })
  for (const k of doc.events.picks) if (mine(k, player !== null && String(k.screener) === player)) out.push({ id: k.id, frame: k.frame, label: 'pick' })
  return out.sort((a, b) => a.frame - b.frame)
}

// ---------------------------------------------------------------- words for the drawing's colours (the colours themselves are tokens in styles.css)
export const DRIVE_END_WORDS: Record<string, string> = { rim: 'shot at the rim', kickout: 'kick-out', pullup: 'pull-up', interiorPass: 'interior pass', turnover: 'turnover', other: 'other (stoppage, pullout)' }
export const DRIVE_END_ORDER = ['rim', 'kickout', 'pullup', 'interiorPass', 'turnover', 'other']
export const HANDLER_COVERS = ['over', 'under', 'switch', 'ice', 'blitz']
export const SCREENER_COVERS = ['soft', 'show', 'switch', 'ice', 'blitz', 'none']
