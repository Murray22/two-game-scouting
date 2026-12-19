// A captured page on screen: one or more screenshots of the real scouting page (public/captures, `npm run captures`),
// crossfading, under a camera that pans and zooms in page coordinates (CSS px of the 1440x900 page). Overlays (rings, boxes,
// the pointer) are drawn in the same coordinates, so they stay on the thing they point at while the camera moves.
// No text is ever drawn inside the screen: it clips (overflow hidden), and text belongs in the cards beside it.
import React from 'react';
import {Img, staticFile} from 'remotion';
import {C, easeInOutCubic, lerp, ramp} from '../theme';
import type {Box} from '../data';

export const PAGE = {w: 1440, h: 900};
export interface Cam {
  cx: number;
  cy: number;
  z: number; // 1 = the whole page fits the screen
}
export const FULL: Cam = {cx: PAGE.w / 2, cy: PAGE.h / 2, z: 1};
export const camOn = (b: Box, z: number, dx = 0, dy = 0): Cam => ({cx: b.x + b.w / 2 + dx, cy: b.y + b.h / 2 + dy, z});

/** Camera at time t from keys [time, cam]: holds before the first key, eases between keys over `move` seconds. */
export function camAt(t: number, keys: [number, Cam][], move = 1.0): Cam {
  let cam = keys[0][1];
  for (let i = 1; i < keys.length; i++) {
    const [tk, next] = keys[i];
    if (t < tk) break;
    const p = easeInOutCubic(ramp(t, tk, tk + move));
    cam = {cx: lerp(cam.cx, next.cx, p), cy: lerp(cam.cy, next.cy, p), z: lerp(cam.z, next.z, p)};
  }
  return cam;
}

export interface Layer {
  src: string; // under public/
  opacity: number;
  /** where the image sits in page coordinates (default: the whole page) */
  at?: Box;
}

export const Screen: React.FC<{x: number; y: number; w: number; h: number; cam: Cam; layers: Layer[]; children?: React.ReactNode}> = ({
  x,
  y,
  w,
  h,
  cam,
  layers,
  children,
}) => {
  const s0 = Math.min(w / PAGE.w, h / PAGE.h);
  const s = s0 * cam.z;
  // keep the view inside the page where the page is larger than the screen
  const half = (len: number, page: number) => (page * s > len ? [len / 2 / s, page - len / 2 / s] : [page / 2, page / 2]);
  const [xa, xb] = half(w, PAGE.w);
  const [ya, yb] = half(h, PAGE.h);
  const cx = Math.min(Math.max(cam.cx, xa), xb);
  const cy = Math.min(Math.max(cam.cy, ya), yb);
  const tx = w / 2 - cx * s;
  const ty = h / 2 - cy * s;
  return (
    <div
      style={{
        position: 'absolute',
        left: x,
        top: y,
        width: w,
        height: h,
        overflow: 'hidden',
        background: C.bg,
        border: `1px solid ${C.line}`,
        borderRadius: 10,
        boxSizing: 'border-box',
      }}
    >
      <div style={{position: 'absolute', left: 0, top: 0, width: PAGE.w, height: PAGE.h, transformOrigin: '0 0', transform: `translate(${tx}px, ${ty}px) scale(${s})`}}>
        {layers
          .filter((l) => l.opacity > 0.001)
          .map((l) => {
            const b = l.at ?? {x: 0, y: 0, w: PAGE.w, h: PAGE.h};
            return <Img key={l.src} src={staticFile(l.src)} style={{position: 'absolute', left: b.x, top: b.y, width: b.w, height: b.h, opacity: l.opacity}} />;
          })}
        <svg width={PAGE.w} height={PAGE.h} viewBox={`0 0 ${PAGE.w} ${PAGE.h}`} style={{position: 'absolute', left: 0, top: 0, overflow: 'visible'}}>
          {children}
        </svg>
      </div>
    </div>
  );
};

/** An amber ring around a box, drawn in over 0.4 s from tin and gone at tout. */
export const Ring: React.FC<{b: Box; t: number; tin: number; tout?: number; pad?: number}> = ({b, t, tin, tout = Infinity, pad = 6}) => {
  if (t < tin || t >= tout) return null;
  const p = easeInOutCubic(ramp(t, tin, tin + 0.4));
  const r = Math.max(b.w, b.h) / 2 + pad;
  const c = 2 * Math.PI * r;
  return (
    <circle cx={b.x + b.w / 2} cy={b.y + b.h / 2} r={r} fill="none" stroke={C.mark} strokeWidth={4} vectorEffect="non-scaling-stroke" strokeDasharray={`${c * p} ${c}`} transform={`rotate(-90 ${b.x + b.w / 2} ${b.y + b.h / 2})`} />
  );
};

/** An amber box around a box (e.g. a number on the card). */
export const Frame: React.FC<{b: Box; t: number; tin: number; tout?: number; pad?: number}> = ({b, t, tin, tout = Infinity, pad = 4}) => {
  if (t < tin || t >= tout) return null;
  const p = easeInOutCubic(ramp(t, tin, tin + 0.35));
  const per = 2 * (b.w + b.h + 4 * pad);
  return (
    <rect
      x={b.x - pad}
      y={b.y - pad}
      width={b.w + 2 * pad}
      height={b.h + 2 * pad}
      rx={4}
      fill="none"
      stroke={C.mark}
      strokeWidth={4}
      vectorEffect="non-scaling-stroke"
      strokeDasharray={`${per * p} ${per}`}
    />
  );
};

/** The pointer: moves from (x0, y0) to the centre of b between t0 and t1, then a click ripple at t1. */
export const Pointer: React.FC<{b: Box; t: number; t0: number; t1: number; from: [number, number]; tout?: number}> = ({b, t, t0, t1, from, tout = Infinity}) => {
  if (t < t0 || t >= tout) return null;
  const p = easeInOutCubic(ramp(t, t0, t1));
  const x = lerp(from[0], b.x + b.w / 2, p);
  const y = lerp(from[1], b.y + b.h / 2, p);
  const rp = ramp(t, t1, t1 + 0.5);
  return (
    <g>
      {t >= t1 && rp < 1 && <circle cx={x} cy={y} r={6 + 22 * rp} fill="none" stroke={C.mark} strokeWidth={3} opacity={1 - rp} />}
      <path d={`M ${x} ${y} l 0 22 l 6 -5 l 5 10 l 4 -2 l -5 -10 l 8 0 z`} fill={C.ink} stroke="#FFFFFF" strokeWidth={1.5} />
    </g>
  );
};
