// Collision-free name labels for the court. Pure geometry (no DOM): every label gets a box that overlaps no other label, no marker
// and no badge, and stays inside the court. A label tries spots around its own marker, nearest ring first; when it has to move
// away from the marker (or its marker is a stack of several players), the court draws a short leader line from the marker to it.

export interface Anchor { key: string; sx: number; sy: number; r: number }        // a marker (or stack) and its radius, court units
export interface LabelIn { id: string; anchor: string; w: number; h: number }      // label box size in court units
export interface Box { x0: number; y0: number; x1: number; y1: number }
export interface Placed extends Box { id: string; cx: number; cy: number; leader: boolean }

// Directions tried around a marker, in order: below, right, left, above, then the diagonals (screen coordinates, y down).
const DIRS: [number, number][] = [[0, 1], [1, 0], [-1, 0], [0, -1], [1, 1], [-1, 1], [1, -1], [-1, -1],
  [0.5, 1], [-0.5, 1], [0.5, -1], [-0.5, -1], [1, 0.5], [-1, 0.5], [1, -0.5], [-1, -0.5]]
export const RINGS = 9

export const overlaps = (a: Box, b: Box): boolean => a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1

/** Does a circle touch a box? */
export function circleHitsBox(cx: number, cy: number, r: number, b: Box): boolean {
  const nx = Math.max(b.x0, Math.min(cx, b.x1)), ny = Math.max(b.y0, Math.min(cy, b.y1))
  return (cx - nx) ** 2 + (cy - ny) ** 2 < r * r
}

/** The box of a label whose nearest edge sits `gap` away from the anchor circle, in direction (ux, uy). */
function boxAt(a: Anchor, w: number, h: number, ux: number, uy: number, gap: number): Box {
  const n = Math.hypot(ux, uy), dx = ux / n, dy = uy / n
  const d = a.r + gap
  // push the box centre out along the direction until its near edge clears distance d (box half-extent along the direction)
  const ext = Math.abs(dx) * w / 2 + Math.abs(dy) * h / 2
  const cx = a.sx + dx * (d + ext), cy = a.sy + dy * (d + ext)
  return { x0: cx - w / 2, x1: cx + w / 2, y0: cy - h / 2, y1: cy + h / 2 }
}

/**
 * Place every label. `stacked` anchors always get leader lines (their labels fan out around them). `bounds` keeps labels on the court.
 * Order: labels of stacks first, then labels by how crowded their marker is (most neighbours first), ties by id: deterministic.
 */
export function placeLabels(anchors: Anchor[], labels: LabelIn[], bounds: Box, opts: { gap: number; step: number; stacked: Set<string>; badges?: { cx: number; cy: number; r: number }[]; blocks?: Box[] }): Record<string, Placed> {
  const byKey = new Map(anchors.map((a) => [a.key, a]))
  const circles = [...anchors.map((a) => ({ cx: a.sx, cy: a.sy, r: a.r })), ...(opts.badges ?? [])]
  const crowd = (a: Anchor) => anchors.filter((b) => b !== a && Math.hypot(a.sx - b.sx, a.sy - b.sy) < 8).length
  const order = [...labels].sort((p, q) => {
    const A = byKey.get(p.anchor)!, B = byKey.get(q.anchor)!
    return Number(opts.stacked.has(q.anchor)) - Number(opts.stacked.has(p.anchor)) || crowd(B) - crowd(A) || p.id.localeCompare(q.id)
  })
  const placed: Box[] = [...(opts.blocks ?? [])]               // fixed boxes (zone names, when shown) count as placed labels
  const out: Record<string, Placed> = {}
  const inside = (b: Box) => b.x0 >= bounds.x0 && b.x1 <= bounds.x1 && b.y0 >= bounds.y0 && b.y1 <= bounds.y1
  for (const l of order) {
    const a = byKey.get(l.anchor)!
    const stacked = opts.stacked.has(l.anchor)
    let best: { box: Box; ring: number; cost: number } | null = null
    for (let ring = stacked ? 1 : 0; ring < RINGS && !(best && best.cost === 0); ring++) {
      for (const [ux, uy] of DIRS) {
        const box = boxAt(a, l.w, l.h, ux, uy, opts.gap + ring * opts.step)
        const cost = (inside(box) ? 0 : 1000) + placed.filter((p) => overlaps(p, box)).length * 10
          + circles.filter((c) => circleHitsBox(c.cx, c.cy, c.r, box)).length * 10
        if (!best || cost < best.cost) best = { box, ring, cost }
        if (cost === 0) break
      }
    }
    const b = best!.box
    const p: Placed = { id: l.id, x0: b.x0, x1: b.x1, y0: b.y0, y1: b.y1, cx: (b.x0 + b.x1) / 2, cy: (b.y0 + b.y1) / 2, leader: stacked || best!.ring > 0 }
    placed.push(p)
    out[l.id] = p
  }
  return out
}

/** The point of a box nearest to (x, y): where a leader line ends. */
export function nearestOnBox(b: Box, x: number, y: number): { x: number; y: number } {
  return { x: Math.max(b.x0, Math.min(x, b.x1)), y: Math.max(b.y0, Math.min(y, b.y1)) }
}

/** Zone names sit at their region's label point, pulled inside the court when the box would cross a sideline or the baseline,
 *  and nudged up or down (in half-height steps) when a name already placed is in the way. */
export function zoneBoxes(items: { key: string; sx: number; sy: number; w: number; h: number }[], bounds: Box): (Box & { key: string; cx: number; cy: number })[] {
  const out: (Box & { key: string; cx: number; cy: number })[] = []
  for (const z of items) {
    const cx = Math.max(bounds.x0 + z.w / 2, Math.min(bounds.x1 - z.w / 2, z.sx))
    const at = (cy: number) => ({ key: z.key, cx, cy, x0: cx - z.w / 2, x1: cx + z.w / 2, y0: cy - z.h / 2, y1: cy + z.h / 2 })
    const clampY = (y: number) => Math.max(bounds.y0 + z.h / 2, Math.min(bounds.y1 - z.h / 2, y))
    let box = at(clampY(z.sy))
    for (let k = 1; k <= 12 && out.some((o) => overlaps(o, box)); k++) {
      const down = at(clampY(z.sy + k * z.h / 2)), up = at(clampY(z.sy - k * z.h / 2))
      box = !out.some((o) => overlaps(o, down)) ? down : up
    }
    out.push(box)
  }
  return out
}
