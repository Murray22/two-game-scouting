// The five season shot zones as court geometry, in half-court units (hoop at the top; sx = -y, sy = x + 45.93): the shapes the layer shades,
// the rule that says which zone a point is in, and the place of each zone's x/n text. The outlines come from the FIBA markings this page already
// draws (restricted-area arc, key, three-point line with its corner segments); the season file does not publish its own boundaries, so the
// edge between "above-break three" and the deep zone the file keeps separately is the fitted 31.5 ft arc of zones.json (geometry.FAR_R).
import { ARC_R, CORNER, CORNER_Y, HALF, HOOP_Y, KEY_DEEP, KEY_HALF, RA_R } from './court'
import { overlaps, type Box } from './labels'
import { ZONE_ORDER } from './layers'

const SIDE = 24.6
const f = (n: number): string => (Math.round(n * 100) / 100).toString()

/** Which of the five zones a court point is in, or null (deep, backcourt, outside the lines). The rule the shapes below draw. */
export function zoneAt(sx: number, sy: number, deepR: number): string | null {
  if (Math.abs(sx) > SIDE || sy < 0 || sy > HALF) return null
  const d = Math.hypot(sx, sy - HOOP_Y)
  if (d <= RA_R) return 'restricted_area'
  if (Math.abs(sx) <= KEY_HALF && sy <= KEY_DEEP) return 'paint_non_ra'
  const three = sy <= CORNER_Y ? Math.abs(sx) > CORNER : d > ARC_R
  if (!three) return 'mid_range'
  if (sy <= CORNER_Y) return 'corner_3'
  return d <= deepR ? 'above_break_3' : null
}

/** The shapes (SVG path data; fill-rule evenodd for all of them). */
export function zoneShapes(deepR: number): Record<string, string> {
  const cy = f(CORNER_Y), hy = f(HOOP_Y)
  const arcIn = `M${-CORNER} 0V${cy}A${ARC_R} ${ARC_R} 0 0 0 ${CORNER} ${cy}V0Z`
  const key = `M${-KEY_HALF} 0V${KEY_DEEP}H${KEY_HALF}V0Z`
  const ra = `M${-RA_R} ${hy}a${RA_R} ${RA_R} 0 1 0 ${2 * RA_R} 0a${RA_R} ${RA_R} 0 1 0 ${-2 * RA_R} 0Z`
  const sideY = f(HOOP_Y + Math.sqrt(deepR * deepR - SIDE * SIDE))
  return {
    restricted_area: ra,
    paint_non_ra: `${key}${ra}`,
    mid_range: `${arcIn}${key}`,
    corner_3: `M${-SIDE} 0H${-CORNER}V${cy}H${-SIDE}ZM${CORNER} 0H${SIDE}V${cy}H${CORNER}Z`,
    above_break_3: `M${-SIDE} ${cy}H${-CORNER}A${ARC_R} ${ARC_R} 0 0 0 ${CORNER} ${cy}H${SIDE}V${sideY}A${deepR} ${deepR} 0 0 1 ${-SIDE} ${sideY}Z`,
  }
}

/** Where each zone's text likes to sit (half-court units); rot -90 is for the narrow corner strip. */
export const ZONE_TEXT: Record<string, { sx: number; sy: number; rot: number }> = {
  restricted_area: { sx: 0, sy: HOOP_Y + 2.4, rot: 0 },
  paint_non_ra: { sx: 0, sy: 14, rot: 0 },
  mid_range: { sx: -14, sy: 16, rot: 0 },
  corner_3: { sx: -23.1, sy: 4.9, rot: -90 },
  above_break_3: { sx: 0, sy: 32, rot: 0 },
}

export interface StatIn { zone: string; w: number; h: number; alt?: { w: number; h: number } }   // box size on screen as drawn (rotated for the corner); alt: the horizontal box
export interface StatPlaced extends Box { zone: string; cx: number; cy: number; rot: number; fallback: boolean }

/** Put each zone's x/n inside its own zone, as close to its preferred spot as possible, clear of the markers (circles), of the other texts and of `blocks`.
 *  The corner strip is only 2.95 ft wide, so its text first tries standing upright inside the strip; when markers leave no room there, it tries lying
 *  across the strip (its centre still in the zone, the box on the court). A zone with no clear spot gets its preferred spot (`fallback`), never off the court. */
export function placeZoneStats(items: StatIn[], deepR: number, circles: { cx: number; cy: number; r: number }[], blocks: Box[]): StatPlaced[] {
  const placed: StatPlaced[] = []
  for (const it of items) {
    const pref = ZONE_TEXT[it.zone]
    const variants = [{ w: it.w, h: it.h, rot: pref.rot, strict: true }, ...(it.alt ? [{ w: it.alt.w, h: it.alt.h, rot: 0, strict: false }] : [])]
    const hits = (b: Box) => placed.some((p) => overlaps(p, b)) || blocks.some((p) => overlaps(p, b)) || circles.some((c) => {
      const nx = Math.max(b.x0, Math.min(c.cx, b.x1)), ny = Math.max(b.y0, Math.min(c.cy, b.y1))
      return (c.cx - nx) ** 2 + (c.cy - ny) ** 2 < c.r * c.r
    })
    let done: StatPlaced | null = null
    for (const v of variants) {
      const box = (cx: number, cy: number): Box => ({ x0: cx - v.w / 2, x1: cx + v.w / 2, y0: cy - v.h / 2, y1: cy + v.h / 2 })
      const inside = (cx: number, cy: number) => (v.strict
        ? [[-1, -1], [1, -1], [-1, 1], [1, 1], [0, 0]].every(([a, b]) => zoneAt(cx + (a * v.w) / 2, cy + (b * v.h) / 2, deepR) === it.zone)
        : zoneAt(cx, cy, deepR) === it.zone && cx - v.w / 2 >= -SIDE && cx + v.w / 2 <= SIDE && cy - v.h / 2 >= 0 && cy + v.h / 2 <= HALF)
      const cands: [number, number][] = []
      for (let sx = -SIDE; sx <= SIDE; sx += 0.5) for (let sy = 0; sy <= HALF; sy += 0.5) if (inside(sx, sy)) cands.push([sx, sy])
      cands.sort((a, b) => Math.hypot(a[0] - pref.sx, a[1] - pref.sy) - Math.hypot(b[0] - pref.sx, b[1] - pref.sy))
      const at = cands.find(([cx, cy]) => !hits(box(cx, cy)))
      if (at) { done = { zone: it.zone, ...box(at[0], at[1]), cx: at[0], cy: at[1], rot: v.rot, fallback: false }; break }
    }
    if (!done) {
      const v = variants[0]
      done = { zone: it.zone, x0: pref.sx - v.w / 2, x1: pref.sx + v.w / 2, y0: pref.sy - v.h / 2, y1: pref.sy + v.h / 2, cx: pref.sx, cy: pref.sy, rot: pref.rot, fallback: true }
    }
    placed.push(done)
  }
  return placed
}
export { ZONE_ORDER }
