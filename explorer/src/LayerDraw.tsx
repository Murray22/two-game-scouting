// What the layers draw on the half court: the season zone shading (under the court's lines) and the event layers (over them, under the player
// markers): shots, drives, passes, picks. Every drawn element carries data-layer and data-id so the browser check can count them against the JSON.
// Colours are classes in styles.css built from the :root tokens (the CVD palette); nothing here holds a colour or a number from the data.
import { toSvg } from './court'
import {
  assistNote, periodText, clockText, DRIVE_END_WORDS, type EventLayer, type Item, type LayerView, type LayersDoc, type Pass, type Shot, type ZoneView,
} from './layers'
import { prettify } from './model'
import type { CloseoutEv, DPick, DrawnEv, EvRow, IsoEv } from './evidence'
import { zoneShapes } from './seasonZones'

// Arrow heads are a fixed size on screen (px), whatever the court's size or the arrow's length, so every arrow reads the same; the shaft stops
// at the head's base. `scale` is the court's screen pixels per foot.
export const HEAD_PX = 7, HEAD_HALF_PX = 3
export const arrow = (x1: number, y1: number, x2: number, y2: number, scale: number): { line: string; head: string } => {
  const a = toSvg(x1, y1), b = toSvg(x2, y2)
  const dx = b.sx - a.sx, dy = b.sy - a.sy, len = Math.hypot(dx, dy) || 1, ux = dx / len, uy = dy / len
  const h = Math.min(HEAD_PX / scale, len * 0.6), w = (HEAD_HALF_PX / scale) * (h / (HEAD_PX / scale))
  const bx = b.sx - ux * h, by = b.sy - uy * h
  const px = -uy * w, py = ux * w
  return { line: `M${a.sx.toFixed(2)} ${a.sy.toFixed(2)}L${bx.toFixed(2)} ${by.toFixed(2)}`, head: `M${b.sx.toFixed(2)} ${b.sy.toFixed(2)}L${(bx + px).toFixed(2)} ${(by + py).toFixed(2)}L${(bx - px).toFixed(2)} ${(by - py).toFixed(2)}Z` }
}

/** What the legend (or a layer chip) under the pointer highlights: one layer, or one class inside it (a drive ending, a pass kind, a shot kind,
 *  a pick coverage as `handler:over`). Everything else on the court fades. */
export interface Focus { layer: EventLayer; cls?: string }
export const shotKeys = (s: { made?: boolean; three?: boolean }, assisted: boolean): string[] => [s.made ? 'made' : 'miss', ...(s.three ? ['three'] : []), ...(assisted ? ['assisted'] : [])]
export const passKey = (p: { assist?: boolean; assistOpp?: boolean }): string => (p.assist ? 'assist' : p.assistOpp ? 'chance' : 'plain')
const focusClass = (f: Focus | null, layer: EventLayer, keys: string[]): string => (!f ? '' : f.layer === layer && (!f.cls || keys.includes(f.cls)) ? ' hl' : ' faded')
/** The plays behind a clicked number: of this layer's drawn events, those with these ids stay at full strength and every other drawn event fades. */
export interface EvidenceFocus { layer: EventLayer; ids: Set<string> }

const TRI = 'M0 -0.78L0.72 0.5L-0.72 0.5Z'

export function ZoneShading({ view, deepR }: { view: ZoneView; deepR: number }) {
  const shapes = zoneShapes(deepR)
  const max = Math.max(1, ...view.zones.map((z) => z.n))
  return (
    <g className="season-zones" data-testid="season-zones">
      {view.zones.map((z) => (
        <path key={z.zone} d={shapes[z.zone]} fillRule="evenodd" className="season-zone" style={{ fillOpacity: z.n ? 0.03 + 0.15 * (z.n / max) : 0 }}
          data-layer="zones" data-zone={z.zone} data-x={z.x} data-n={z.n} data-testid={`season-zone-${z.zone}`}>
          <title>{`${z.label}: ${z.x} of ${z.n} made`}</title>
        </path>
      ))}
    </g>
  )
}

interface EventProps {
  doc: LayersDoc; names: Record<string, string>
  views: Partial<Record<EventLayer, LayerView>>
  note: (s: Shot) => { assisted: boolean; text: string }
  onOpen: (kind: 'shot' | 'drive' | 'pass' | 'pick', item: Item) => void
  scale: number                  // screen px per foot (fixed-size arrow heads and drive start dots)
  focus: Focus | null            // the legend entry or chip under the pointer
  evidence?: EvidenceFocus | null  // a number's plays are open (it wins over the pointer's focus)
}

const when = (e: { period: number; clock: number }) => `${periodText(e.period)} ${clockText(e.clock)}`
const nm = (names: Record<string, string>, id: number | null | undefined) => (id == null ? 'unknown' : names[String(id)] ?? `player ${id}`)

export function EventLayers({ names, views, note, onOpen, scale, focus, evidence = null }: EventProps) {
  const fcOf = (layer: EventLayer, id: string, keys: string[]): string =>
    evidence ? (evidence.layer === layer && evidence.ids.has(id) ? ' hl' : ' faded') : focusClass(focus, layer, keys)
  const open = (kind: 'shot' | 'drive' | 'pass' | 'pick', it: Item) => (ev: { stopPropagation: () => void }) => { ev.stopPropagation(); onOpen(kind, it) }
  const key = (kind: 'shot' | 'drive' | 'pass' | 'pick', it: Item) => (ev: React.KeyboardEvent) => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); ev.stopPropagation(); onOpen(kind, it) } }
  const arrows = (views.passes?.drawn ?? 0) + (views.drives?.drawn ?? 0)
  return (
    <g className={`events${focus || evidence ? ' focusing' : ''}${arrows > 120 ? ' dense' : ''}`} data-testid="event-layers"
      data-focus={evidence ? `evidence:${evidence.layer}` : focus ? `${focus.layer}${focus.cls ? `:${focus.cls}` : ''}` : ''}>
      {views.passes && (
        <g className="ev-passes" data-testid="layer-passes">
          {[...views.passes.items].sort((a, b) => Number(!!a.ev.assist) - Number(!!b.ev.assist) || Number(!!a.ev.assistOpp) - Number(!!b.ev.assistOpp)).map((it) => {
            const p = it.ev as Pass & Item['ev']
            const a = arrow(p.loc![0], p.loc![1], p.recv![0], p.recv![1], scale)
            const cls = passKey(p)
            const aw = assistNote(p)
            const fc = fcOf('passes', p.id, [cls])
            return (
              <g key={p.id} className={`ev pass ${cls}${fc}`} data-faded={fc === ' faded' ? '1' : '0'} data-layer="passes" data-id={p.id} data-assist={p.assist ? '1' : '0'} data-testid="ev-pass" role="button" aria-label={`Pass, ${when(p)}, open the possession`}
                tabIndex={-1} onClick={open('pass', it)} onKeyDown={key('pass', it)}>
                <path className="hit" d={a.line} />
                <path className="shaft" d={a.line} />
                <path className="head" d={a.head} />
                <title>{`${when(p)} · ${nm(names, p.player)} to ${nm(names, p.receiver)}${aw ? `, ${aw}` : ''}`}</title>
              </g>
            )
          })}
        </g>
      )}
      {views.drives && (
        <g className="ev-drives" data-testid="layer-drives">
          {views.drives.items.map((it) => {
            const d = it.ev
            const a = arrow(d.loc![0], d.loc![1], d.end![0], d.end![1], scale), s = toSvg(d.loc![0], d.loc![1])
            const fc = fcOf('drives', d.id, [d.endClass ?? 'other'])
            return (
              <g key={d.id} className={`ev drive c-${d.endClass}${fc}`} data-faded={fc === ' faded' ? '1' : '0'} data-layer="drives" data-id={d.id} data-class={d.endClass} data-testid="ev-drive" role="button" aria-label={`Drive, ${when(d)}, open the possession`}
                tabIndex={-1} onClick={open('drive', it)} onKeyDown={key('drive', it)}>
                <path className="hit" d={a.line} />
                <path className="shaft" d={a.line} />
                <path className="head" d={a.head} />
                <circle className="start" cx={s.sx} cy={s.sy} r={2.6 / scale} />
                <title>{`${when(d)} · ${nm(names, d.player)}: drive, ${DRIVE_END_WORDS[d.endClass ?? 'other'] ?? d.endClass}${d.direction ? `, to the ${d.direction}` : ''}`}</title>
              </g>
            )
          })}
        </g>
      )}
      {views.picks && (
        <g className="ev-picks" data-testid="layer-picks">
          {views.picks.items.map((it) => {
            const k = it.ev, role = it.role ?? 'handler'
            const cover = (role === 'handler' ? k.handlerCover : k.screenerCover) ?? 'none'
            const p = toSvg(k.loc![0], k.loc![1])
            const fc = fcOf('picks', k.id, [`${role}:${cover}`])
            const who = role === 'handler' ? `handler ${nm(names, k.handler)}, screener ${nm(names, k.screener)}` : `screener ${nm(names, k.screener)}, for ${nm(names, k.handler)}`
            return (
              <g key={`${k.id}-${role}`} className={`ev pick ${role} cv-${cover}${fc}`} data-faded={fc === ' faded' ? '1' : '0'} transform={`translate(${p.sx} ${p.sy})`} data-layer="picks" data-id={k.id} data-role={role} data-cover={cover} data-testid="ev-pick"
                role="button" aria-label={`Pick, ${when(k)}, open the possession`} tabIndex={-1} onClick={open('pick', it)} onKeyDown={key('pick', it)}>
                <circle className="hit" r={0.95} />
                {role === 'handler' ? <circle className="sym" r={0.62} /> : <path className="sym" d="M0 -0.85L0.85 0L0 0.85L-0.85 0Z" />}
                <title>{`${when(k)} · pick: ${who}; ${role === 'handler' ? 'his defender' : "the screener's defender"} ${cover === 'none' ? 'not tagged' : prettify(cover)}`}</title>
              </g>
            )
          })}
        </g>
      )}
      {views.shots && (
        <g className="ev-shots" data-testid="layer-shots">
          {views.shots.items.map((it) => {
            const s = it.ev as Shot & Item['ev']
            const p = toSvg(s.loc![0], s.loc![1]), n = note(s)
            const fc = fcOf('shots', s.id, shotKeys(s, n.assisted))
            const extra = [s.type ? prettify(s.type) : '', typeof s.dist === 'number' ? `${s.dist.toFixed(1)} ft` : '', s.contest ? `contest ${s.contest}` : ''].filter(Boolean).join(', ')
            return (
              <g key={s.id} className={`ev shot ${s.made ? 'made' : 'miss'}${s.three ? ' three' : ''}${n.assisted ? ' assisted' : ''}${fc}`} data-faded={fc === ' faded' ? '1' : '0'} transform={`translate(${p.sx} ${p.sy})`} data-layer="shots" data-id={s.id}
                data-made={s.made ? '1' : '0'} data-three={s.three ? '1' : '0'} data-assisted={n.assisted ? '1' : '0'} data-testid="ev-shot" role="button" aria-label={`${n.text}, ${when(s)}, open the possession`}
                tabIndex={-1} onClick={open('shot', it)} onKeyDown={key('shot', it)}>
                <circle className="hit" r={1} />
                {n.assisted && <circle className="ring-halo" r={0.95} />}
                {n.assisted && <circle className="ring" r={0.95} data-testid="assist-ring" />}
                {s.three ? <path className="halo" d={TRI} /> : <circle className="halo" r={0.55} />}
                {s.three ? <path className="sym" d={TRI} /> : <circle className="sym" r={0.55} />}
                <title>{`${when(s)} · ${nm(names, s.player)}: ${n.text}${extra ? ` (${extra})` : ''}`}</title>
              </g>
            )
          })}
        </g>
      )}
    </g>
  )
}


// ---------------------------------------------------------------- the plays of a number that no layer chip draws (isolations, picks defended, closeouts)
export interface DrawnFamily { family: 'iso' | 'dpicks' | 'closeouts'; events: DrawnEv[]; ids: Set<string> }
const coverOf = (d: DrawnEv): string => {
  const k = d.ev as DPick
  return (d.role === 'ball' ? k.handlerCover : k.screenerCover) ?? 'none'
}
/** Every event of the family for the picked player, the clicked number's plays at full strength and the rest faded (`data-faded`). Nothing here holds a number. */
export function EvidenceDraw({ drawn, names, scale, onOpen }: { drawn: DrawnFamily; names: Record<string, string>; scale: number; onOpen: (row: EvRow) => void }) {
  const { family, events, ids } = drawn
  const key = (row: EvRow) => (ev: React.KeyboardEvent) => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); ev.stopPropagation(); onOpen(row) } }
  const click = (row: EvRow) => (ev: { stopPropagation: () => void }) => { ev.stopPropagation(); onOpen(row) }
  return (
    <g className="events focusing" data-testid="evidence-layers" data-focus={`evidence:${family}`}>
      {events.map((d) => {
        const fc = ids.has(d.id) ? ' hl' : ' faded'
        const when = `${periodText(d.row.period)} ${clockText(d.row.clock)}`
        if (family === 'dpicks') {
          const k = d.ev as DPick, cover = coverOf(d), p = toSvg(k.loc![0], k.loc![1]), role = d.role === 'ball' ? 'handler' : 'screener'
          return (
            <g key={`${d.id}-${role}`} className={`ev pick ${role} cv-${cover}${fc}`} data-faded={fc === ' faded' ? '1' : '0'} transform={`translate(${p.sx} ${p.sy})`} data-layer="dpicks" data-id={d.id} data-role={role}
              data-cover={cover} data-testid="ev-dpick" role="button" aria-label={`${d.row.text}, ${when}, open the possession`} tabIndex={-1} onClick={click(d.row)} onKeyDown={key(d.row)}>
              <circle className="hit" r={0.95} />
              {role === 'handler' ? <circle className="sym" r={0.62} /> : <path className="sym" d="M0 -0.85L0.85 0L0 0.85L-0.85 0Z" />}
              <title>{`${when} · ${d.row.text}`}</title>
            </g>
          )
        }
        const a = family === 'iso' ? (d.ev as IsoEv) : (d.ev as CloseoutEv)
        const from = (family === 'iso' ? (a as IsoEv).loc : (a as CloseoutEv).start)!, to = (family === 'iso' ? (a as IsoEv).end : (a as CloseoutEv).end)!
        const ar = arrow(from[0], from[1], to[0], to[1], scale), s0 = toSvg(from[0], from[1])
        return (
          <g key={d.id} className={`ev ${family === 'iso' ? 'iso' : 'closeout'}${fc}`} data-faded={fc === ' faded' ? '1' : '0'} data-layer={family} data-id={d.id} data-testid={family === 'iso' ? 'ev-iso' : 'ev-closeout'}
            role="button" aria-label={`${d.row.text}, ${when}, open the possession`} tabIndex={-1} onClick={click(d.row)} onKeyDown={key(d.row)}>
            <path className="hit" d={ar.line} />
            <path className="shaft" d={ar.line} />
            <path className="head" d={ar.head} />
            <circle className="start" cx={s0.sx} cy={s0.sy} r={2.6 / scale} />
            <title>{`${when} · ${nm(names, family === 'iso' ? (a as IsoEv).player : (a as CloseoutEv).defender)}: ${d.row.text}`}</title>
          </g>
        )
      })}
    </g>
  )
}
