// The plays behind a number (design rule 1: every number is clickable to its plays; rule 2: the exceptions are one click away). Pure functions over
// the three data files: scouting_<team>.json (the numbers the cards print), layers_<team>.json (the team's own shots, drives and picks) and
// evidence_<team>.json (scripts/evidence.py: catch-and-shoot flags, possessions, isolations, picks defended, closeouts, matchups). The browser only
// displays: a number's plays are the events the data holds for it, and `items.length` is the displayed x by construction of the data, never a recount
// of the displayed text (src/evidence.test.ts and checks/evidence_check.mjs hold each displayed number against the plays it opens).
import type { Fetcher, Scouting, TKey } from './data'
import {
  DRIVE_END_WORDS, EVENT_LEAD_FRAMES, clockText, periodText, type BaseEvent, type Drive, type EventLayer, type LayersDoc, type PickEv, type ReplayTarget, type Shot,
} from './layers'
import { prettify } from './model'

// ---------------------------------------------------------------- the evidence file
export interface EvPossession { game: number; period: number; clock0: number; f0: number; off: number }
export interface IsoEv extends BaseEvent { end: [number, number] | null; endFrame: number; outcomes: string[] }
export interface DPick extends BaseEvent {
  handler: number; screener: number; handlerDef: number; screenerDef: number; handlerCover: string | null; screenerCover: string | null; direct: boolean
}
export interface CloseoutEv extends BaseEvent {
  start: [number, number] | null; end: [number, number] | null; touch: [number, number] | null; handler: number; defender: number
  startDistance: number | null; touchDistance: number | null; endDistance: number | null; direct: boolean; action: string | null
}
export interface PairRow {
  id: string; game: number; period: number; clock: number; poss: string; chance: string; transition: boolean; frame: number; off: number; defs: number[]
  starts: Record<string, [number, number]>      // defender -> [frame, game clock] of his first matchup row
}
export interface EvPlayer {
  off_poss: string[]; def_poss: string[]; isolations: number[]; dpicks_ball: number[]; dpicks_screen: number[]; closeouts: number[]; matchups: number[]
}
export interface EvDoc {
  meta: { team_id: number; team_name: string; games: number[]; counts: Record<string, number> }
  shot_catch: string[]
  possessions: Record<string, EvPossession>
  players: Record<string, EvPlayer>
  isolations: IsoEv[]
  defence: { picks: DPick[]; closeouts: CloseoutEv[]; matchups: PairRow[] }
  gates: Record<string, unknown>
}

export async function loadEvidence(id: number, get: Fetcher): Promise<EvDoc> {
  const doc = await get(`evidence_${id}.json`) as EvDoc
  if (doc?.meta?.team_id !== id) throw new Error(`evidence_${id}.json is for team ${doc?.meta?.team_id}`)
  if (!doc.players || !doc.defence?.picks || !doc.possessions || !doc.shot_catch) throw new Error(`evidence_${id}.json is incomplete (rerun scripts/evidence.py and the export)`)
  return doc
}

// ---------------------------------------------------------------- what a number links to
export type LinkRef =
  | { k: 'metric'; key: TKey }                       // T1 to T5 and T6_direct: the tracked x of n
  | { k: 'shot'; kind: 'catch' | 'dribble' }         // catch-and-shoot / off-the-dribble attempts, of all his field-goal attempts
  | { k: 'end'; end: string }                        // a drive ending (the layers file's raw endType), of all his drives
  | { k: 'cover'; cover: string }                    // his picks as ball handler against one coverage
  | { k: 'offposs' }                                 // the possessions he was on court for
  | { k: 'iso'; outcome?: string }                   // his isolations (with one outcome)
  | { k: 'dball'; cover?: string }                   // picks where he guarded the ball handler (with one coverage)
  | { k: 'dscr'; cover?: string }                    // picks where he guarded the screener
  | { k: 'match'; opp: string }                      // the possessions he guarded one opposing player
  | { k: 'switch' }                                  // his matched pairs with two or more defenders
  | { k: 'closeouts'; stat?: 'start' | 'touch' | 'end' }
  | { k: 'defposs' }                                 // the possessions he defended

export const refKey = (r: LinkRef): string => {
  switch (r.k) {
    case 'metric': return `metric:${r.key}`
    case 'shot': return `shot:${r.kind}`
    case 'end': return `end:${r.end}`
    case 'cover': return `cover:${r.cover}`
    case 'iso': return r.outcome ? `iso:${r.outcome}` : 'iso'
    case 'dball': return r.cover ? `dball:${r.cover}` : 'dball'
    case 'dscr': return r.cover ? `dscr:${r.cover}` : 'dscr'
    case 'match': return `match:${r.opp}`
    case 'closeouts': return r.stat ? `closeouts:${r.stat}` : 'closeouts'
    default: return r.k
  }
}

/** What the court draws for a number. `layers` families go through the layer chips' drawing; `drawn` families are drawn by evidence's own layer. null: no place on the court. */
export type Family = 'shots' | 'drives' | 'picks' | 'iso' | 'dpicks' | 'closeouts'
export type RowKind = 'shot' | 'drive' | 'pick' | 'iso' | 'dpick' | 'closeout' | 'poss' | 'pair'

export interface EvRow {
  id: string; kind: RowKind; game: number; period: number; clock: number; frame: number; poss: string; chance: string | null
  located: boolean; text: string; value?: string
  sub?: string                                  // what the replay says about where it opens (pair rows)
  /** replay: the event's frame (opened 2 s before it), or the possession's start */
  at: 'event' | 'possession'
}
export interface Evidence {
  ref: LinkRef; key: string; player: string; title: string
  x: number; n: number | null                  // the displayed x and (where the number has one) n
  unit: string                                 // 'drives', 'shots', 'possessions'
  items: EvRow[]; exceptions: EvRow[]
  exceptionsWord: string                       // "drives to the right"
  family: Family | null; layer: EventLayer | null
  note?: string
}
export interface EvCtx { doc: Scouting; ldoc: LayersDoc; edoc: EvDoc; names: Record<string, string>; gameOrder: number[] }

// ---------------------------------------------------------------- rows
const nameOf = (names: Record<string, string>, id: number | string | null | undefined): string => (id == null ? 'a teammate' : names[String(id)] ?? `player ${id}`)
const label = (v: string | null | undefined): string => (v == null ? 'unlabelled' : v)             // scripts/scouting.py label(): a missing tag is "unlabelled"
const covWord = (v: string | null | undefined): string => (v == null || v === 'unlabelled' ? 'not tagged' : prettify(v))
const plural = (n: number, one: string, many: string): string => `${n} ${n === 1 ? one : many}`

type Base = { id: string; game: number; period: number; clock: number; frame: number; poss: string; chance: string | null }
const row = (b: Base, kind: RowKind, located: boolean, text: string, at: 'event' | 'possession' = 'event', value?: string): EvRow =>
  ({ id: b.id, kind, game: b.game, period: b.period, clock: b.clock, frame: b.frame, poss: b.poss, chance: b.chance, located, text, at, ...(value !== undefined ? { value } : {}) })

/** Chronological: the page's game order, then period, then the clock counting down. */
export const byTime = (order: number[]) => (a: { game: number; period: number; clock: number; id: string }, b: { game: number; period: number; clock: number; id: string }): number =>
  order.indexOf(a.game) - order.indexOf(b.game) || a.period - b.period || b.clock - a.clock || a.id.localeCompare(b.id)

function shotRow(s: Shot, ctx: EvCtx, catchIds: Set<string>): EvRow {
  const bits = [`${s.made ? 'Made' : 'Missed'} ${s.three ? 'three' : 'two'}`, catchIds.has(s.id) ? 'catch-and-shoot' : 'not catch-and-shoot']
  if (s.passer !== null && s.assisted) bits.push(`assisted by ${nameOf(ctx.names, s.passer)}`)
  return row(s, 'shot', !!s.loc, bits.join(', '))
}
function driveRow(d: Drive): EvRow {
  const dir = d.direction ? `to the ${d.direction}` : 'with no direction'
  const end = DRIVE_END_WORDS[d.endClass] ?? d.endClass
  const raw = d.endType && d.endType !== d.endClass ? ` (${prettify(d.endType)})` : ''
  return row(d, 'drive', !!d.loc && !!d.end, `Drive ${dir}${d.category === 'pick' ? ', off a pick' : ''}, ended: ${end}${raw}`)
}
function pickRow(k: PickEv, ctx: EvCtx): EvRow {
  return row(k, 'pick', !!k.loc, `${k.direct ? 'Direct pick' : 'Indirect pick'} for him, screened by ${nameOf(ctx.names, k.screener)}; his defender: ${covWord(k.handlerCover)}`)
}
const isoRow = (i: IsoEv): EvRow => row(i, 'iso', !!i.loc && !!i.end, `Isolation${i.outcomes.length ? `: ${i.outcomes.join(', ')}` : ''}`)
function dpickRow(k: DPick, role: 'ball' | 'scr', ctx: EvCtx): EvRow {
  return role === 'ball'
    ? row(k, 'dpick', !!k.loc, `Guarded the ball handler ${nameOf(ctx.names, k.handler)}, coverage ${covWord(k.handlerCover)}; screener ${nameOf(ctx.names, k.screener)}`)
    : row(k, 'dpick', !!k.loc, `Guarded the screener ${nameOf(ctx.names, k.screener)} (for ${nameOf(ctx.names, k.handler)}), coverage ${covWord(k.screenerCover)}`)
}
const ft = (v: number | null | undefined): string => (v == null ? 'n/a' : `${v.toFixed(1)} ft`)
function closeoutRow(c: CloseoutEv, stat: 'start' | 'touch' | 'end' | undefined, ctx: EvCtx): EvRow {
  const v = stat === 'start' ? c.startDistance : stat === 'touch' ? c.touchDistance : stat === 'end' ? c.endDistance : undefined
  const word = stat === 'start' ? 'starts from' : stat === 'touch' ? 'touch distance' : 'ends at'
  return row(c, 'closeout', !!c.start && !!c.end, `Closeout on ${nameOf(ctx.names, c.handler)}${stat ? `: ${word} ${ft(v)}` : `: ${ft(c.startDistance)} at the start, ${ft(c.touchDistance)} at the touch, ${ft(c.endDistance)} at the end`}`,
    'event', stat ? ft(v) : undefined)
}
function possRow(id: string, ctx: EvCtx, text: string): EvRow {
  const p = ctx.edoc.possessions[id]
  return { id, kind: 'poss', game: p.game, period: p.period, clock: p.clock0, frame: p.f0, poss: id, chance: null, located: false, text, at: 'possession' }
}
/** A (possession, attacker) pair. It opens at the moment that matters for the number: "who he guarded" where he took the attacker; a switch pair where the second
 *  defender took over (a pair he guarded alone: where he took the attacker). `period` is the possession's, so only the clock and frame move. */
function pairRow(g: PairRow, ctx: EvCtx, player: string, mode: 'match' | 'switch'): EvRow {
  const sw = g.defs.length >= 2
  const at = mode === 'switch' && sw ? String(g.defs[1]) : player
  const [frame, clock] = g.starts[at] ?? [g.frame, g.clock]
  const seq = g.defs.map((d) => (String(d) === player ? 'him' : nameOf(ctx.names, d))).join(', then ')
  const text = sw ? `Switch: ${nameOf(ctx.names, g.off)} was guarded by ${seq}` : `Guarded ${nameOf(ctx.names, g.off)} alone`
  const sub = mode === 'switch' && sw ? 'The whole possession plays from the tracking, starting a moment before the switch.'
    : 'The whole possession plays from the tracking, starting a moment before he picks the attacker up.'
  return { id: g.id, kind: 'pair', game: g.game, period: g.period, clock, frame, poss: g.poss, chance: g.chance, located: false, text, at: 'event', sub }
}

// ---------------------------------------------------------------- the plays behind one number
function build(ref: LinkRef, player: string, title: string, unit: string, items: EvRow[], exceptions: EvRow[], exceptionsWord: string, family: Family | null, layer: EventLayer | null,
  n: number | null, ctx: EvCtx, note?: string): Evidence {
  const order = byTime(ctx.gameOrder)
  return { ref, key: refKey(ref), player, title, x: items.length, n, unit, items: [...items].sort(order), exceptions: [...exceptions].sort(order), exceptionsWord, family, layer, note }
}

/** The plays behind a number on `player`'s card. x is the number of items (the displayed x), n the number of items plus exceptions where the number is a share. */
export function evidenceFor(ref: LinkRef, player: string, ctx: EvCtx): Evidence {
  const { ldoc, edoc } = ctx
  const lp = ldoc.players[player], ep = edoc.players[player]
  const catchIds = new Set(edoc.shot_catch)
  const shots = (lp?.shots ?? []).map((i) => ldoc.events.shots[i])
  const drives = (lp?.drives ?? []).map((i) => ldoc.events.drives[i])
  const picks = (lp?.picks ?? []).map((i) => ldoc.events.picks[i])
  const split = <T,>(all: T[], yes: (t: T) => boolean): [T[], T[]] => [all.filter(yes), all.filter((t) => !yes(t))]
  const sh = (a: Shot[]) => a.map((s) => shotRow(s, ctx, catchIds))
  const dv = (a: Drive[]) => a.map(driveRow)
  const pk = (a: PickEv[]) => a.map((k) => pickRow(k, ctx))
  switch (ref.k) {
    case 'metric': {
      switch (ref.key) {
        case 'T1': { const [y, n] = split(shots, (s) => s.three); return build(ref, player, 'Three-point share of attempts', 'shots', sh(y), sh(n), 'two-point attempts', 'shots', 'shots', shots.length, ctx) }
        case 'T2': {
          const lr = drives.filter((d) => d.direction === 'left' || d.direction === 'right')
          const [y, n] = split(lr, (d) => d.direction === 'left')
          return build(ref, player, 'Drives to the left', 'drives', dv(y), dv(n), 'drives to the right', 'drives', 'drives', lr.length, ctx, 'Drives with no left or right direction are not part of this share; they stay faded on the court.')
        }
        case 'T3': { const [y, n] = split(drives, (d) => d.endType === 'kickout'); return build(ref, player, 'Drive ends in a kick-out', 'drives', dv(y), dv(n), 'drives that ended another way', 'drives', 'drives', drives.length, ctx) }
        case 'T4': { const [y, n] = split(drives, (d) => d.endType === 'shotNearBasket'); return build(ref, player, 'Drive ends in a shot at the rim', 'drives', dv(y), dv(n), 'drives that ended another way', 'drives', 'drives', drives.length, ctx) }
        case 'T5': { const [y, n] = split(drives, (d) => d.category === 'pick'); return build(ref, player, 'Drive comes off a pick', 'drives', dv(y), dv(n), 'drives not off a pick', 'drives', 'drives', drives.length, ctx) }
        case 'T6_direct': {
          const direct = picks.filter((k) => k.direct)
          const poss = new Set(direct.map((k) => k.poss))
          const none = (ep?.off_poss ?? []).filter((p) => !poss.has(p)).map((p) => possRow(p, ctx, 'Possession with no direct pick by him as ball handler'))
          return build(ref, player, 'Pick-and-roll handler rate, direct picks', 'picks', pk(direct), none, 'possessions with no direct pick by him', 'picks', 'picks', null, ctx,
            `${plural(direct.length, 'direct pick', 'direct picks')} in ${plural(poss.size, 'possession', 'possessions')}; the rate divides picks by his ${ep?.off_poss.length ?? 0} possessions, so the exceptions are the ${none.length} possessions with none, not ${(ep?.off_poss.length ?? 0) - direct.length}.`)
        }
        default: throw new Error(`no plays for ${ref.key}`)
      }
    }
    case 'shot': {
      const [c, o] = split(shots, (s) => catchIds.has(s.id))
      const finishes = c.filter((s) => s.type !== 'catchAndShoot').length
      const flag = `Catch-and-shoot is SkillCorner's flag, not a jump-shot label: ${plural(finishes, 'shot', 'shots')} of his ${plural(c.length, 'flagged shot', 'flagged shots')} ${finishes === 1 ? 'is' : 'are'} typed as something else (layups, dunks, off-the-move shots finished off a catch).`
      return ref.kind === 'catch'
        ? build(ref, player, 'Catch-and-shoot attempts', 'shots', sh(c), sh(o), 'off-the-dribble attempts', 'shots', 'shots', shots.length, ctx, flag)
        : build(ref, player, 'Off-the-dribble attempts', 'shots', sh(o), sh(c), 'catch-and-shoot attempts', 'shots', 'shots', shots.length, ctx, `Every shot the provider does not flag catch-and-shoot. ${flag}`)
    }
    case 'end': { const [y, n] = split(drives, (d) => (d.endType ?? 'none') === ref.end); return build(ref, player, `Drive ends: ${prettify(ref.end)}`, 'drives', dv(y), dv(n), 'drives that ended another way', 'drives', 'drives', drives.length, ctx) }
    case 'cover': {
      const [y, n] = split(picks, (k) => label(k.handlerCover) === ref.cover)
      return build(ref, player, `Picks as ball handler against ${prettify(ref.cover)}`, 'picks', pk(y), pk(n), 'picks against another coverage', 'picks', 'picks', picks.length, ctx)
    }
    case 'offposs': {
      const rows = (ep?.off_poss ?? []).map((p) => possRow(p, ctx, 'Possession he was on court for, on offence'))
      return build(ref, player, 'Tracked offensive possessions', 'possessions', rows, [], '', null, null, rows.length, ctx, 'Whole possessions: they play from the tracking, they have no single spot on the court.')
    }
    case 'defposs': {
      const rows = (ep?.def_poss ?? []).map((p) => possRow(p, ctx, 'Possession he was on court for, on defence'))
      return build(ref, player, 'Tracked defensive possessions', 'possessions', rows, [], '', null, null, rows.length, ctx, 'Whole possessions: they play from the tracking, they have no single spot on the court.')
    }
    case 'iso': {
      const all = (ep?.isolations ?? []).map((i) => edoc.isolations[i])
      const [y, n] = split(all, (i) => (ref.outcome ? i.outcomes.includes(ref.outcome) : true))
      return build(ref, player, ref.outcome ? `Isolations with outcome ${ref.outcome}` : 'Isolations', 'isolations', y.map(isoRow), n.map(isoRow), 'isolations with another outcome', 'iso', null, all.length, ctx)
    }
    case 'dball': case 'dscr': {
      const ball = ref.k === 'dball'
      const all = ((ball ? ep?.dpicks_ball : ep?.dpicks_screen) ?? []).map((i) => edoc.defence.picks[i])
      const cover = (k: DPick) => label(ball ? k.handlerCover : k.screenerCover)
      const [y, n] = split(all, (k) => (ref.cover ? cover(k) === ref.cover : true))
      const word = ball ? 'ball handler' : 'screener'
      return build(ref, player, ref.cover ? `Guarding the ${word}: ${prettify(ref.cover)}` : `Guarding the ${word}`, 'picks', y.map((k) => dpickRow(k, ball ? 'ball' : 'scr', ctx)),
        n.map((k) => dpickRow(k, ball ? 'ball' : 'scr', ctx)), 'picks against another coverage', 'dpicks', null, all.length, ctx)
    }
    case 'match': {
      const groups = (ep?.matchups ?? []).map((i) => edoc.defence.matchups[i])
      const [y] = split(groups, (g) => String(g.off) === ref.opp)
      const hit = new Set(y.map((g) => g.poss))
      const rest = (ep?.def_poss ?? []).filter((p) => !hit.has(p)).map((p) => possRow(p, ctx, 'Possession he defended, not guarding this player'))
      return build(ref, player, `Who he guarded: ${nameOf(ctx.names, ref.opp)}`, 'possessions', y.map((g) => pairRow(g, ctx, player, 'match')), rest, 'of his other defensive possessions', null, null, ep?.def_poss.length ?? 0, ctx,
        'Possessions, not placed on the court: each opens in the replay, a moment before he picks that player up.')
    }
    case 'switch': {
      const groups = (ep?.matchups ?? []).map((i) => edoc.defence.matchups[i])
      const [y, n] = split(groups, (g) => g.defs.length >= 2)
      return build(ref, player, 'Switch pairs', 'pairs', y.map((g) => pairRow(g, ctx, player, 'switch')), n.map((g) => pairRow(g, ctx, player, 'switch')), 'pairs guarded by him alone', null, null, groups.length, ctx,
        'A pair is one opposing player in one possession; not placed on the court. A switch opens a moment before the second defender takes over; a pair he guarded alone, before he picks the attacker up.')
    }
    case 'closeouts': {
      const all = (ep?.closeouts ?? []).map((i) => edoc.defence.closeouts[i])
      const stat = ref.stat
      const have = stat ? all.filter((c) => (stat === 'start' ? c.startDistance : stat === 'touch' ? c.touchDistance : c.endDistance) !== null) : all
      return build(ref, player, stat ? `Closeouts: ${stat === 'start' ? 'starts from' : stat === 'touch' ? 'touch distance' : 'ends at'}` : 'Closeouts', 'closeouts', have.map((c) => closeoutRow(c, stat, ctx)), [], '', 'closeouts', null, have.length, ctx,
        stat ? 'The list shows each closeout\'s own distance; the median of these is the number on the card.' : undefined)
    }
  }
}

// ---------------------------------------------------------------- the court side
/** The ids of the events highlighted on the court: the items (or the exceptions) that have a place on it. */
export const drawnIds = (e: Evidence, view: 'items' | 'exceptions'): Set<string> =>
  new Set((view === 'items' ? e.items : e.exceptions).filter((r) => r.located && r.kind !== 'poss' && r.kind !== 'pair').map((r) => r.id))

/** Every event of the evidence's family that is drawn for the player, located ones only: what the court shows, faded where it is not highlighted. */
export interface DrawnEv { id: string; row: EvRow; role?: 'ball' | 'scr'; ev: IsoEv | DPick | CloseoutEv }
export function familyEvents(e: Evidence, ctx: EvCtx): DrawnEv[] {
  const ep = ctx.edoc.players[e.player]
  const stat = e.ref.k === 'closeouts' ? e.ref.stat : undefined
  switch (e.family) {
    case 'iso': return (ep?.isolations ?? []).map((i) => ctx.edoc.isolations[i]).filter((i) => i.loc && i.end).map((ev) => ({ id: ev.id, row: isoRow(ev), ev }))
    case 'dpicks': {
      const ball = (ep?.dpicks_ball ?? []).map((i) => ({ ev: ctx.edoc.defence.picks[i], role: 'ball' as const }))
      const scr = (ep?.dpicks_screen ?? []).map((i) => ({ ev: ctx.edoc.defence.picks[i], role: 'scr' as const }))
      return [...ball, ...scr].filter((d) => d.ev.loc).map((d) => ({ id: d.ev.id, row: dpickRow(d.ev, d.role, ctx), role: d.role, ev: d.ev }))
    }
    case 'closeouts': return (ep?.closeouts ?? []).map((i) => ctx.edoc.defence.closeouts[i]).filter((c) => c.start && c.end).map((ev) => ({ id: ev.id, row: closeoutRow(ev, stat, ctx), ev }))
    default: return []
  }
}

// ---------------------------------------------------------------- replay targets
/** A row's replay: the possession from the tracking, starting 2 s before the event, or at the possession's start. The player (the one whose card it is) is ringed. */
export function targetForRow(r: EvRow, player: string, who: string): ReplayTarget {
  const when = `${periodText(r.period)} ${clockText(r.clock)}`
  return {
    game: r.game, poss: r.poss, chance: r.chance ?? '', frame: r.frame, lead: r.at === 'event' ? EVENT_LEAD_FRAMES : 0, player,
    marks: r.at === 'event' ? [{ frame: r.frame, id: r.id, label: r.text }] : undefined,
    title: `${when} · ${who}: ${r.text}`,
    sub: r.sub ?? (r.at === 'event' ? 'The whole possession plays from the tracking, starting a moment before this event.' : 'The whole possession plays from the tracking.'),
  }
}

// ---------------------------------------------------------------- the check the browser and the tests hold the numbers to
/** Displayed x and n against the plays a number opens: items equal x; with an n, exceptions equal n - x. Returns the problems (empty: the link is right). */
export function checkLink(e: Evidence, shown: { x: number; n: number | null }, opts: { exceptionsEqualNMinusX?: boolean } = {}): string[] {
  const out: string[] = []
  const fit = new Set(e.items.map((r) => `${r.kind}:${r.id}`))
  const both = e.exceptions.filter((r) => fit.has(`${r.kind}:${r.id}`))
  if (both.length) out.push(`${e.key}: ${both.length} plays are both a fit and an exception (${both[0].id})`)
  if (fit.size !== e.items.length) out.push(`${e.key}: a play is listed twice among the fits`)
  if (e.items.length !== shown.x) out.push(`${e.key}: shows ${shown.x}, opens ${e.items.length}`)
  if (shown.n !== null && opts.exceptionsEqualNMinusX !== false && e.items.length + e.exceptions.length !== shown.n) {
    out.push(`${e.key}: shows ${shown.x}/${shown.n}, opens ${e.items.length} plus ${e.exceptions.length} exceptions`)
  }
  return out
}
