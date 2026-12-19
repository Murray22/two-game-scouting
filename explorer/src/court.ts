// Court markings: FIBA half court as SVG path strings. Adapted from the GameVibe site's basketball explorer
// (site/src/basketball/explorer/court.ts), the author's own code, reused here under this repository's MIT licence.
// Changes: the full-court helpers are dropped (half court only) and the file carries no colours (styles.css does).
// Half court (SVG): hoop at the top. An attack-normalised event or tracking (x, y), in feet, maps to sx = -y, sy = x + 45.93,
// the attacked basket being at negative x (the scouting JSON uses this frame for every team).
export const HALF = 45.93                 // half the court length, feet
export const HOOP_X = 40.75
export const HOOP_Y = HALF - HOOP_X       // hoop centre y in half-court SVG units
export const WIDTH = 49.21
export const ARC_R = 22.15, CORNER = 21.65
export const CORNER_Y = HOOP_Y + Math.sqrt(ARC_R * ARC_R - CORNER * CORNER)
export const KEY_HALF = 8.04, KEY_DEEP = 19.03, RA_R = 4.10
const FT_R = 5.91, BOARD_Y = 3.94, BOARD_HALF = 2.95, RING_R = 0.74

const f = (n: number): number => Math.round(n * 100) / 100

/** Solid lines, in half-court units (hoop at the top, baseline at sy = 0). */
export const SOLID = [
  'M' + (-CORNER) + ' 0V' + f(CORNER_Y) + 'A' + ARC_R + ' ' + ARC_R + ' 0 0 0 ' + CORNER + ' ' + f(CORNER_Y) + 'V0',
  'M' + (-KEY_HALF) + ' 0V' + KEY_DEEP + 'H' + KEY_HALF + 'V0',
  'M' + (-FT_R) + ' ' + KEY_DEEP + 'A' + FT_R + ' ' + FT_R + ' 0 0 0 ' + FT_R + ' ' + KEY_DEEP,
  'M' + (-RA_R) + ' ' + f(HOOP_Y) + 'A' + RA_R + ' ' + RA_R + ' 0 0 0 ' + RA_R + ' ' + f(HOOP_Y),
  'M' + (-BOARD_HALF) + ' ' + BOARD_Y + 'H' + BOARD_HALF,
  'M' + (-RING_R) + ' ' + f(HOOP_Y) + 'a' + RING_R + ' ' + RING_R + ' 0 1 0 ' + (2 * RING_R) + ' 0a' + RING_R + ' ' + RING_R + ' 0 1 0 ' + (-2 * RING_R) + ' 0',
]
/** Dashed: the far half of the free-throw circle. */
export const DASHED = ['M' + (-FT_R) + ' ' + KEY_DEEP + 'A' + FT_R + ' ' + FT_R + ' 0 0 1 ' + FT_R + ' ' + KEY_DEEP]
export const KEY_FILL = 'M' + (-KEY_HALF) + ' 0V' + KEY_DEEP + 'H' + KEY_HALF + 'V0Z'
/** The half-court line and the centre circle's near half, and the outline, as path data. */
export const HALF_EXTRAS = [
  'M-24.6 ' + HALF + 'H24.6',
  'M-' + FT_R + ' ' + HALF + 'A' + FT_R + ' ' + FT_R + ' 0 0 1 ' + FT_R + ' ' + HALF,
]
export const HALF_VIEWBOX = '-24.6 -1 49.2 48'
export const VIEW = { x0: -24.6, y0: -1, w: 49.2, h: 48 }

export function toSvg(x: number, y: number): { sx: number; sy: number } { return { sx: -y, sy: x + HALF } }

/** The full court for the replay, in raw tracking feet (origin at centre court, x to the right): the half court drawn twice, once at each end,
 *  as transforms (from the GameVibe explorer's court.ts). The attacked end of a normalised possession is the left one. */
export const FULL_ENDS = [
  { transform: `matrix(0 -1 1 0 ${-HALF} 0)` },
  { transform: `matrix(0 1 -1 0 ${HALF} 0)` },
]
