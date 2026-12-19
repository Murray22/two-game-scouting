import { describe, expect, it } from 'vitest'
import { ARC_R, CORNER, CORNER_Y, HOOP_Y, toSvg } from './court'
import { ZONE_ORDER } from './layers'
import { placeZoneStats, zoneAt, zoneShapes, ZONE_TEXT } from './seasonZones'

const FAR = 31.5
describe('season zones', () => {
  it('a point is in the zone the court\'s lines say', () => {
    expect(zoneAt(0, HOOP_Y + 1, FAR)).toBe('restricted_area')
    expect(zoneAt(0, 14, FAR)).toBe('paint_non_ra')
    expect(zoneAt(-14, 16, FAR)).toBe('mid_range')
    expect(zoneAt(0, 24, FAR)).toBe('mid_range')                         // above the free-throw line, inside the arc
    expect(zoneAt(-23, 4, FAR)).toBe('corner_3')
    expect(zoneAt(-19, 4, FAR)).toBe('mid_range')                        // inside the corner segment
    expect(zoneAt(0, 32, FAR)).toBe('above_break_3')
    expect(zoneAt(-23, CORNER_Y + 0.5, FAR)).toBe('above_break_3')       // past the break, outside the arc
    expect(zoneAt(0, 40, FAR)).toBeNull()                                // deep: its own zone in the season file, not drawn
    expect(zoneAt(30, 10, FAR)).toBeNull()                               // off the court
  })
  it('the straight corner line meets the arc at the break', () => {
    expect(Math.hypot(CORNER, CORNER_Y - HOOP_Y)).toBeCloseTo(ARC_R, 9)
  })
  it('every zone has a shape, and each zone\'s preferred text spot lies in that zone', () => {
    const shapes = zoneShapes(FAR)
    for (const z of ZONE_ORDER) { expect(shapes[z]).toMatch(/^M/); expect(zoneAt(ZONE_TEXT[z].sx, ZONE_TEXT[z].sy, FAR)).toBe(z) }
  })
  it('an event location maps into the half court the same way the markers do', () => {
    const p = toSvg(-40.75, 0)                                           // under the hoop
    expect(zoneAt(p.sx, p.sy, FAR)).toBe('restricted_area')
  })
  it('the stat texts sit in their own zones, clear of a marker standing on the preferred spot and of each other', () => {
    const items = ZONE_ORDER.map((zone) => ({ zone, w: zone === 'corner_3' ? 1.2 : 3, h: zone === 'corner_3' ? 3 : 1.2 }))
    const marker = { cx: ZONE_TEXT.mid_range.sx, cy: ZONE_TEXT.mid_range.sy, r: 1.5 }
    const out = placeZoneStats(items, FAR, [marker], [])
    expect(out.length).toBe(5)
    for (const o of out) {
      expect(o.fallback).toBe(false)
      for (const [a, b] of [[o.x0, o.y0], [o.x1, o.y0], [o.x0, o.y1], [o.x1, o.y1]]) expect(zoneAt(a, b, FAR)).toBe(o.zone)
    }
    const mid = out.find((o) => o.zone === 'mid_range')!
    expect(Math.hypot(mid.cx - marker.cx, mid.cy - marker.cy)).toBeGreaterThan(marker.r)
    for (let i = 0; i < out.length; i++) for (let j = i + 1; j < out.length; j++) {
      const a = out[i], b = out[j]
      expect(a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1).toBe(false)
    }
  })
  it('when markers fill the narrow corner strips the text lies across the strip instead, still centred in the corner zone and on the court', () => {
    const wall = [-23, 23].flatMap((sx) => [2, 5, 8].map((sy) => ({ cx: sx, cy: sy, r: 0.8 })))
    const out = placeZoneStats([{ zone: 'corner_3', w: 1.2, h: 3, alt: { w: 3, h: 1.2 } }], FAR, wall, [])
    expect(out[0].fallback).toBe(false)
    expect(out[0].rot).toBe(0)
    expect(zoneAt(out[0].cx, out[0].cy, FAR)).toBe('corner_3')
    expect(out[0].x0).toBeGreaterThanOrEqual(-24.6); expect(out[0].x1).toBeLessThanOrEqual(24.6)
    for (const c of wall) {
      const nx = Math.max(out[0].x0, Math.min(c.cx, out[0].x1)), ny = Math.max(out[0].y0, Math.min(c.cy, out[0].y1))
      expect((c.cx - nx) ** 2 + (c.cy - ny) ** 2).toBeGreaterThanOrEqual(c.r * c.r)
    }
  })
})
