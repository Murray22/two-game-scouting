// Shared pieces: the section strip, captions, callout cards. Cards enter by sliding 40 px and leave whole (a short fade of
// the entire card), so no number is ever shown partly. Pattern from the football entry's video (src/scenes/Chrome.tsx).
import React from 'react';
import {C, COND, MONO, SANS, easeOutCubic, ramp} from '../theme';
import {LINES, SECTION_START, Section, TIMES, DURATION_S} from '../timeline';

const STRIP: Record<Section, string> = {what: 'What I did', why: 'Why this problem', how: 'How I approached it', open: 'What it means'};

export const STAGE = {x: 60, y: 104, w: 1800, h: 760};
export const COL = {x: 1336, w: 524}; // the right-hand column beside a captured page

export interface Motion {
  dx: number;
  op: number;
}
/** Slide in (40 px, eased, 0.35 s) and fade in with it; leave as a whole card with a 0.25 s fade. null when absent. */
export const enter = (t: number, tin: number, tout: number | null): Motion | null => {
  if (t < tin) return null;
  const p = easeOutCubic(ramp(t, tin, tin + 0.35));
  let op = p;
  if (tout !== null) {
    if (t >= tout + 0.25) return null;
    op *= 1 - ramp(t, tout, tout + 0.25);
  }
  return {dx: -40 * (1 - p), op};
};

const SECTIONS: Section[] = ['what', 'why', 'how', 'open'];
/** The four required topics as a strip across the top; the current one is filled and grows with time. */
export const SectionStrip: React.FC<{t: number}> = ({t}) => {
  const ends: Record<Section, number> = {what: SECTION_START.why, why: SECTION_START.how, how: SECTION_START.open, open: DURATION_S};
  return (
    <div style={{position: 'absolute', left: STAGE.x, top: 30, width: STAGE.w, height: 52, display: 'flex', gap: 12}}>
      {SECTIONS.map((s) => {
        const a = SECTION_START[s];
        const b = ends[s];
        const p = ramp(t, a, b);
        const on = t >= a && t < b;
        return (
          <div key={s} style={{flex: b - a, position: 'relative', height: 52}}>
            <div style={{position: 'absolute', left: 0, right: 0, top: 44, height: 6, background: C.line, borderRadius: 3}} />
            <div style={{position: 'absolute', left: 0, width: `${p * 100}%`, top: 44, height: 6, background: on ? C.navy : C.n50, borderRadius: 3}} />
            <div
              style={{
                position: 'absolute',
                left: 0,
                top: 0,
                fontFamily: MONO,
                fontWeight: 500,
                fontSize: 26,
                letterSpacing: '0.06em',
                textTransform: 'uppercase',
                color: on ? C.navy : C.n50,
                whiteSpace: 'nowrap',
              }}
            >
              {STRIP[s]}
            </div>
          </div>
        );
      })}
    </div>
  );
};

/** The caption: the line being spoken, from its start until the next line starts. */
export const Caption: React.FC<{t: number}> = ({t}) => {
  let cur = -1;
  for (let i = 0; i < LINES.length; i++) if (t >= TIMES[LINES[i].id][0]) cur = i;
  if (cur < 0) return null;
  const line = LINES[cur];
  const next = cur + 1 < LINES.length ? TIMES[LINES[cur + 1].id][0] : DURATION_S;
  if (t >= next) return null;
  const placeholder = line.text.startsWith('[');
  return (
    <div
      style={{
        position: 'absolute',
        left: 160,
        width: 1600,
        top: 888,
        height: 160,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
      }}
    >
      <div
        key={line.id}
        style={{
          fontFamily: SANS,
          fontWeight: 400,
          fontSize: 42,
          lineHeight: 1.3,
          color: placeholder ? C.rust : C.navy,
          fontStyle: placeholder ? 'italic' : 'normal',
          textAlign: 'center',
          maxWidth: 1600,
        }}
      >
        {line.text}
      </div>
    </div>
  );
};

/** A dark panel card in the right-hand column (or anywhere), sliding in at tin and fading out whole at tout. */
export const Card: React.FC<{t: number; tin: number; tout: number | null; x: number; y: number; w: number; children: React.ReactNode; tone?: 'plain' | 'mark'}> = ({
  t,
  tin,
  tout,
  x,
  y,
  w,
  children,
  tone = 'plain',
}) => {
  const m = enter(t, tin, tout);
  if (!m) return null;
  return (
    <div
      style={{
        position: 'absolute',
        left: x + m.dx,
        top: y,
        width: w,
        opacity: m.op,
        background: C.card,
        border: `1px solid ${C.line}`,
        borderLeft: tone === 'mark' ? `8px solid ${C.mark}` : `1px solid ${C.line}`,
        borderRadius: 8,
        padding: '22px 28px',
        boxSizing: 'border-box',
      }}
    >
      {children}
    </div>
  );
};

export const Kicker: React.FC<{children: React.ReactNode; color?: string}> = ({children, color = C.n70}) => (
  <div style={{fontFamily: MONO, fontWeight: 500, fontSize: 26, letterSpacing: '0.06em', textTransform: 'uppercase', color, lineHeight: 1.25}}>{children}</div>
);
export const Big: React.FC<{children: React.ReactNode; color?: string; size?: number}> = ({children, color = C.navy, size = 52}) => (
  <div style={{fontFamily: COND, fontWeight: 700, fontSize: size, color, lineHeight: 1.12, fontVariantNumeric: 'tabular-nums'}}>{children}</div>
);
export const Body: React.FC<{children: React.ReactNode; color?: string; size?: number}> = ({children, color = C.navy, size = 32}) => (
  <div style={{fontFamily: SANS, fontWeight: 400, fontSize: size, color, lineHeight: 1.3}}>{children}</div>
);
export const Pill: React.FC<{children: React.ReactNode; color?: string}> = ({children, color = C.n70}) => (
  <span
    style={{
      display: 'inline-block',
      fontFamily: MONO,
      fontWeight: 500,
      fontSize: 26,
      color,
      border: `2px solid ${color}`,
      borderRadius: 999,
      padding: '2px 14px',
      lineHeight: 1.3,
      whiteSpace: 'nowrap',
      textTransform: 'uppercase',
      letterSpacing: '0.04em',
    }}
  >
    {children}
  </span>
);
