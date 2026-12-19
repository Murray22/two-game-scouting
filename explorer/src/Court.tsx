// Half court with SkillCorner's zones (the court's own lines plus the fitted dividers, faint), one marker per player at his most common
// spot, collision-free name labels, and the core-region patch of the hovered or selected player only.
// Court drawing adapted from the GameVibe site's basketball explorer (CourtLines.tsx / court.ts), the author's own code,
// reused under this repository's MIT licence. Changes: half court only, plain CSS classes instead of Tailwind tokens.
import { DASHED, HALF, HALF_EXTRAS, HALF_VIEWBOX, KEY_FILL, SOLID, VIEW, toSvg } from './court'
import type { Zones } from './data'
import { nearestOnBox, placeLabels, zoneBoxes, type Anchor, type LabelIn } from './labels'
import { groupStacks, zoneShort } from './model'
import { placeZoneStats } from './seasonZones'
import { useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from 'react'

export interface Marker {
  id: string
  label: string                  // short on-court name
  name: string                   // full name
  possessions: number
  x: number; y: number           // most common spot, feet (attack frame)
  hollow: boolean
  core: number[][][] | null      // core region polygons, feet
}

interface Props {
  markers: Marker[]
  zones: Zones
  selected: string | null
  mode: 'off' | 'def'
  onSelect: (id: string | null) => void
  showZoneNames: boolean
  possWord: string               // "offensive" or "defensive", for the chooser
  under?: ReactNode              // the season zone shading: above the floor, under the court's lines
  over?: ReactNode | ((scale: number) => ReactNode)   // the event layers: above the lines, under the player markers (given screen px per foot)
  showSpots?: boolean            // the player markers and their names (default on)
  showPatch?: boolean            // the hovered or selected player's core-region patch (off while a layer is drawn: it competes with the events)
  dim?: boolean                  // layers are on and a player is picked: the other players' spots fade
  zoneStats?: { zone: string; text: string }[]   // x/n of each season zone, placed inside its zone clear of the markers
  deepR?: number                 // the deep arc's radius (zones.json geometry.FAR_R): the outer edge of the above-break zone
}

export const DOT = 0.62                    // marker radius, feet
const DOT_MAX = 0.95                       // the largest a marker gets (hover, selected ring): labels keep clear of this
export const LABEL_PX = 12.5               // on-court text never drops below the kit's 12 px floor, whatever the court's size
const BADGE_PX = 9                         // radius of the stack-count badge, screen px (its 12 px number fits inside)
const LABEL_FONT = (px: number) => `700 ${px}px "DM Sans", sans-serif`
const ZONE_FONT = (px: number) => `500 ${px}px "DM Mono", monospace`
const COURT = { x0: -24.6, x1: 24.6, y0: 0, y1: HALF }

let canvas: HTMLCanvasElement | null = null
function textWidth(t: string, px: number, font = LABEL_FONT): number {
  canvas ??= document.createElement('canvas')
  const ctx = canvas.getContext('2d')
  if (!ctx) return t.length * px * 0.6
  ctx.font = font(px)
  return ctx.measureText(t).width
}

const polyPath = (polys: number[][][]): string => polys.map((p) => p.map(([x, y], i) => {
  const s = toSvg(x, y)
  return `${i ? 'L' : 'M'}${s.sx.toFixed(2)} ${s.sy.toFixed(2)}`
}).join('') + 'Z').join('')

export function Court({ markers, zones, selected, mode, onSelect, showZoneNames, possWord, under, over, showSpots = true, showPatch = true, dim = false, zoneStats, deepR = 31.5 }: Props) {
  const ref = useRef<SVGSVGElement>(null)
  const wrap = useRef<HTMLDivElement>(null)
  const [scale, setScale] = useState(14)        // screen pixels per foot
  const [fontsReady, setFontsReady] = useState(0)
  const [hover, setHover] = useState<string | null>(null)
  const [chooser, setChooser] = useState<string | null>(null)
  useLayoutEffect(() => {
    const el = ref.current
    if (!el) return
    const measure = () => { const r = el.getBoundingClientRect(); if (r.width) setScale(Math.min(r.width / VIEW.w, r.height / VIEW.h)) }
    measure()
    const ro = new ResizeObserver(measure)
    ro.observe(el)
    return () => ro.disconnect()
  }, [])
  useEffect(() => { document.fonts?.ready.then(() => setFontsReady((v) => v + 1)) }, [])
  useEffect(() => { setChooser(null) }, [markers])
  useEffect(() => { setHover(null) }, [selected, markers])     // a pick (or a new tab) starts from the selection's own patch
  useEffect(() => {
    if (!chooser) return
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setChooser(null) }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [chooser])

  const byId = useMemo(() => Object.fromEntries(markers.map((m) => [m.id, m])), [markers])
  const stacks = useMemo(() => groupStacks(markers.map((m) => ({ id: m.id, x: m.x, y: m.y, possessions: m.possessions }))), [markers])
  const fontU = LABEL_PX / scale
  const badgeR = BADGE_PX / scale
  const zoneLayout = useMemo(() => (showZoneNames
    ? zoneBoxes(zones.labels.map((l) => ({ key: l.region, sx: l.sx, sy: l.sy, w: textWidth(zoneShort(l.region), LABEL_PX, ZONE_FONT) / scale + 4 / scale, h: fontU * 1.45 })), COURT)
    : []), [showZoneNames, zones, scale, fontU, fontsReady]) // eslint-disable-line react-hooks/exhaustive-deps
  const statLayout = useMemo(() => {
    if (!zoneStats?.length) return []
    const circles = showSpots ? [...stacks.map((s) => { const p = toSvg(s.x, s.y); return { cx: p.sx, cy: p.sy, r: DOT_MAX + 1 / scale } }),
      ...stacks.filter((s) => s.ids.length > 1).map((s) => { const p = toSvg(s.x, s.y); return { cx: p.sx + DOT * 0.95, cy: p.sy - DOT * 0.95, r: badgeR + 1 / scale } })] : []
    return placeZoneStats(zoneStats.map((z) => {
      const w = textWidth(z.text, LABEL_PX, ZONE_FONT) / scale + 5 / scale, h = fontU * 1.3
      return z.zone === 'corner_3' ? { zone: z.zone, w: h, h: w, alt: { w, h } } : { zone: z.zone, w, h }
    }), deepR, circles, zoneLayout)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [zoneStats, stacks, showSpots, scale, fontU, badgeR, deepR, zoneLayout, fontsReady])
  const layout = useMemo(() => {
    const pad = 3 / scale
    const anchors: Anchor[] = stacks.map((s) => ({ key: s.key, ...toSvg(s.x, s.y), r: DOT_MAX + 1 / scale }))
    const stacked = new Set(stacks.filter((s) => s.ids.length > 1).map((s) => s.key))
    const badges = stacks.filter((s) => s.ids.length > 1).map((s) => { const p = toSvg(s.x, s.y); return { cx: p.sx + DOT * 0.95, cy: p.sy - DOT * 0.95, r: badgeR + 1 / scale } })
    const labels: LabelIn[] = stacks.flatMap((s) => s.ids.map((id) => ({
      id, anchor: s.key, w: textWidth(byId[id].label, LABEL_PX) / scale + 2 * pad, h: fontU * 1.15 + pad,
    })))
    return placeLabels(anchors, labels, COURT, { gap: 2 / scale, step: fontU * 0.9, stacked, badges, blocks: [...zoneLayout, ...statLayout] })
    // fontsReady: re-measure the names once the web font has loaded
  }, [stacks, byId, scale, fontU, badgeR, fontsReady, zoneLayout, statLayout]) // eslint-disable-line react-hooks/exhaustive-deps

  const patchId = hover ?? selected
  const patch = patchId ? byId[patchId]?.core : null
  const openStack = chooser ? stacks.find((s) => s.key === chooser) : undefined
  const chooserPos = (() => {
    if (!openStack || !ref.current || !wrap.current) return null
    const r = ref.current.getBoundingClientRect(), w = wrap.current.getBoundingClientRect()
    const ox = r.left - w.left + (r.width - VIEW.w * scale) / 2 - VIEW.x0 * scale
    const oy = r.top - w.top + (r.height - VIEW.h * scale) / 2 - VIEW.y0 * scale
    const p = toSvg(openStack.x, openStack.y)
    return { left: ox + p.sx * scale, top: oy + p.sy * scale, width: w.width, height: w.height }
  })()

  return (
    <div className={`court-box ${mode}`} ref={wrap}>
      <svg ref={ref} className={`court ${mode}${dim ? ' dim' : ''}`} viewBox={HALF_VIEWBOX} role="group" aria-label="Half court" data-testid="court"
        onClick={() => { setChooser(null); onSelect(null) }}>
        <rect className="court-floor" x={COURT.x0} y={COURT.y0} width={COURT.x1 - COURT.x0} height={HALF} />
        <path className="key-fill" d={KEY_FILL} />
        {under}
        <path className="zone-lines" d={zones.path} data-testid="zone-lines" />
        <g className="court-lines">
          {SOLID.map((d, i) => <path key={i} d={d} />)}
          {DASHED.map((d, i) => <path key={'d' + i} d={d} className="dash" />)}
          {HALF_EXTRAS.map((d, i) => <path key={'e' + i} d={d} />)}
          <rect x={COURT.x0} y={COURT.y0} width={COURT.x1 - COURT.x0} height={HALF} className="outline" />
        </g>
        {zoneLayout.map((z) => (
          <text key={z.key} className="zone-label" x={z.cx} y={z.cy} textAnchor="middle" dominantBaseline="central" fontSize={fontU} data-testid="zone-label" data-region={z.key}>{zoneShort(z.key)}</text>
        ))}
        <clipPath id="floor-clip"><rect x={COURT.x0} y={COURT.y0} width={COURT.x1 - COURT.x0} height={HALF} /></clipPath>
        {showSpots && showPatch && patch && <path className="patch" d={polyPath(patch)} fillRule="evenodd" clipPath="url(#floor-clip)" data-testid={`patch-${patchId}`} />}
        {showSpots && <g className="leaders">
          {stacks.flatMap((s) => s.ids.map((id) => {
            const L = layout[id]
            if (!L?.leader) return null
            const a = toSvg(s.x, s.y), e = nearestOnBox(L, a.sx, a.sy)
            const d = Math.hypot(e.x - a.sx, e.y - a.sy) || 1
            return <line key={id} x1={a.sx + ((e.x - a.sx) / d) * DOT} y1={a.sy + ((e.y - a.sy) / d) * DOT} x2={e.x} y2={e.y} data-testid={`leader-${id}`} />
          }))}
        </g>}
        {typeof over === 'function' ? over(scale) : over}
        {statLayout.map((z) => {
          const t = zoneStats!.find((q) => q.zone === z.zone)!
          return <text key={z.zone} className="zone-stat" transform={`translate(${z.cx} ${z.cy}) rotate(${z.rot})`} textAnchor="middle" dominantBaseline="central" fontSize={fontU}
            data-testid={`zone-stat-${z.zone}`} data-zone={z.zone}>{t.text}</text>
        })}
        {showSpots && <g className="markers">
          {stacks.map((s) => {
            const { sx, sy } = toSvg(s.x, s.y)
            const many = s.ids.length > 1
            const ms = s.ids.map((id) => byId[id])
            const hollow = ms.every((m) => m.hollow)
            const on = selected !== null && s.ids.includes(selected)
            const title = many ? `${s.ids.length} players share this spot: ${ms.map((m) => m.name).join(', ')}` : `${ms[0].name}: ${ms[0].possessions} tracked ${possWord} possessions`
            const act = () => {
              if (many) { setChooser((c) => (c === s.key ? null : s.key)); return }
              setChooser(null); onSelect(selected === s.ids[0] ? null : s.ids[0])
            }
            return (
              <g key={s.key} className={`marker${on ? ' on' : ''}${hollow ? ' hollow' : ''}${many ? ' stack' : ''}`} transform={`translate(${sx} ${sy})`}
                tabIndex={0} role="button" aria-label={title} aria-pressed={many ? undefined : on} aria-haspopup={many ? 'dialog' : undefined}
                data-testid={many ? `stack-${s.key}` : `marker-${s.ids[0]}`} data-members={s.ids.join(',')} data-hollow={hollow ? '1' : '0'}
                data-sx={sx.toFixed(2)} data-sy={sy.toFixed(2)}
                onMouseEnter={() => setHover(many ? null : s.ids[0])} onMouseLeave={() => setHover(null)}
                onClick={(ev) => { ev.stopPropagation(); act() }}
                onKeyDown={(ev) => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); act() } }}>
                <circle className="hit" r={DOT_MAX} />
                {on && <circle className="ring-halo" r={DOT + 0.3} />}
                {on && <circle className="ring" r={DOT + 0.3} />}
                <circle className="dot" r={DOT} />
                {many && <g className="badge" transform={`translate(${DOT * 0.95} ${-DOT * 0.95})`} data-testid={`badge-${s.key}`}>
                  <circle r={badgeR} />
                  <text fontSize={12 / scale} textAnchor="middle" dominantBaseline="central">{s.ids.length}</text>
                </g>}
                <title>{title}</title>
              </g>
            )
          })}
        </g>}
        {showSpots && <g className="labels">
          {markers.map((m) => {
            const L = layout[m.id]
            if (!L) return null
            const on = selected === m.id
            return (
              <g key={m.id} className={`lab${on ? ' on' : ''}`} data-testid={`label-${m.id}`}
                onMouseEnter={() => setHover(m.id)} onMouseLeave={() => setHover(null)}
                onClick={(ev) => { ev.stopPropagation(); setChooser(null); onSelect(on ? null : m.id) }}>
                <rect x={L.x0} y={L.y0} width={L.x1 - L.x0} height={L.y1 - L.y0} rx={2 / scale} className="lab-bg" />
                <text x={L.cx} y={L.cy} textAnchor="middle" dominantBaseline="central" fontSize={fontU} className="name">{m.label}</text>
              </g>
            )
          })}
        </g>}
      </svg>
      {openStack && chooserPos && (
        <div className="chooser" role="dialog" aria-label="Players at this spot" data-testid="chooser"
          style={{
            left: chooserPos.left + 18 + 220 <= chooserPos.width ? chooserPos.left + 18 : Math.max(8, chooserPos.left - 18 - 220),
            top: Math.max(8, Math.min(chooserPos.top - 12, chooserPos.height - 40 - 40 * openStack.ids.length)),
          }}
          onClick={(e) => e.stopPropagation()}>
          <p className="chooser-head">{openStack.ids.length} players share this spot</p>
          <ul>
            {openStack.ids.map((id, i) => (
              <li key={id}>
                <button autoFocus={i === 0} onClick={() => { setChooser(null); setHover(null); onSelect(id) }} data-testid={`choose-${id}`}
                  onMouseEnter={() => setHover(id)} onMouseLeave={() => setHover(null)}>
                  <span className={`swatch${byId[id].hollow ? ' hollow' : ''}`} aria-hidden="true" />
                  <span className="who">{byId[id].name}</span>
                  <b>{byId[id].possessions}</b>
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
