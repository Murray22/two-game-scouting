// Palette, fonts and timing helpers. Dark ground like the football entry's video; the captured page stays in its own
// light house style (explorer/src/styles.css). The study's three estimates keep the README figure's colours (scripts/fig_scouting_recovery.py).
export const FPS = 30;
export const WIDTH = 1920;
export const HEIGHT = 1080;

export const C = {
  // dark house style, as the football entry's video (bg #0E1115, panel #14181E): the page captures stay light by nature
  bg: '#0E1115',
  card: '#14181E',
  navy: '#EEF1F4', // main text (the name is kept from the light palette; it is now the light text colour)
  n70: '#9AA5B1',
  n50: '#7C8794',
  line: '#252C35',
  deepBlue: '#8FC1F0',
  amber: '#F2B01E',
  rust: '#FF8A5C',
  green: '#2EE6A6',
  // the study's three estimates (README Figure 2's hues, lifted for a dark ground): each has one colour, used for nothing else
  raw: '#FF7A3D',
  league: '#4DA3FF',
  blend: '#2EE6A6',
  // the highlight drawn over captured pages
  mark: '#F2B01E',
  // the pointer drawn over a (light) captured page
  ink: '#1A2535',
  codeBg: '#05070A',
} as const;

export const SANS = '"DM Sans", sans-serif';
export const COND = '"Outfit", sans-serif';
export const MONO = '"DM Mono", monospace';
export const NUM = {fontFamily: SANS, fontWeight: 700, fontVariantNumeric: 'tabular-nums'} as const;

export const clamp01 = (x: number) => Math.min(1, Math.max(0, x));
export const ramp = (t: number, t0: number, t1: number) => clamp01((t - t0) / (t1 - t0));
export const lerp = (a: number, b: number, p: number) => a + (b - a) * p;
export const easeOutCubic = (p: number) => 1 - Math.pow(1 - p, 3);
export const easeInCubic = (p: number) => p * p * p;
export const easeInOutCubic = (p: number) => (p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2);
