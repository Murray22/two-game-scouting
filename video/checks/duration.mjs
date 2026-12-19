// Sensor 3: duration. The cut must be 180.0 s or shorter (competition rule from 2026-11-10: a voiced video of up to 3 minutes).
export const LIMITS = {Main3: 180.0, Voiced3: 180.0};
const limitOf = (id) => LIMITS[id] ?? 180.0;

export function evaluateDuration(comps) {
  const rows = comps.map((c) => ({id: c.id, seconds: c.durationInFrames / c.fps, max: limitOf(c.id)}));
  const over = rows.filter((r) => r.seconds > r.max + 1e-9);
  return {rows, over: over.length, total: over.length};
}
