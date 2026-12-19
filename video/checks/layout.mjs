// Adapted from the football entry's video sensors (analytics-cup-football/video/checks/layout.mjs, the author's own code, MIT).
// Sensor 1: layout. For each sampled frame: text-on-text overlaps, text outside the frame, text partly clipped, runtime errors.
import {WIDTH, HEIGHT} from './probe.mjs';

const OVERLAP_PX = 1.5; // boxes must overlap by more than this in both directions to count

export function evaluateLayout(probe) {
  const overlaps = [];
  const outside = [];
  const clipped = [];
  for (const {frame, boxes} of probe.frames) {
    for (const b of boxes) {
      const r = b.raw;
      if (r.x < -0.5 || r.y < -0.5 || r.x + r.w > WIDTH + 0.5 || r.y + r.h > HEIGHT + 0.5) {
        outside.push({frame, text: b.text, box: r});
      }
    }
    for (const b of boxes) if (b.clipped) clipped.push({frame, text: b.text, by: b.clipped, box: b.raw});
    for (let i = 0; i < boxes.length; i++) {
      for (let j = i + 1; j < boxes.length; j++) {
        if (boxes[i].node === boxes[j].node) continue; // lines of one text node cannot overlap each other
        const a = boxes[i].vis;
        const c = boxes[j].vis;
        if (a.w <= 0 || a.h <= 0 || c.w <= 0 || c.h <= 0) continue;
        const ox = Math.min(a.x + a.w, c.x + c.w) - Math.max(a.x, c.x);
        const oy = Math.min(a.y + a.h, c.y + c.h) - Math.max(a.y, c.y);
        if (ox > OVERLAP_PX && oy > OVERLAP_PX) overlaps.push({frame, a: boxes[i].text, b: boxes[j].text});
      }
    }
  }
  return {
    frames: probe.frames.length,
    overlaps: overlaps.length,
    outside: outside.length,
    clipped: clipped.length,
    errors: probe.errors.length,
    total: overlaps.length + outside.length + clipped.length + probe.errors.length,
    // every distinct offending pair (first frame, how many frames), so one run shows them all; the counts above are unchanged
    pairs: distinct([...overlaps.map((o) => ({k: `overlap: ${o.a} / ${o.b}`, frame: o.frame})), ...outside.map((o) => ({k: `outside: ${o.text}`, frame: o.frame})), ...clipped.map((o) => ({k: `clipped: ${o.text}`, frame: o.frame}))]),
    detail: {overlaps: overlaps.slice(0, 8), outside: outside.slice(0, 8), clipped: clipped.slice(0, 8), errors: probe.errors.slice(0, 8)},
  };
}

function distinct(items) {
  const m = new Map();
  for (const {k, frame} of items) {
    const e = m.get(k);
    if (e) e.frames++;
    else m.set(k, {what: k, first: frame, frames: 1});
  }
  return [...m.values()];
}
