// Adapted from the football entry's video sensors (analytics-cup-football/video/checks/probe.mjs, the author's own code, MIT):
// the same harness, with this repo's scratch folder.
// Shared browser harness: bundle a Remotion entry, serve it, open it in headless Chromium and visit frames.
// Chromium is Remotion's own chrome-headless-shell (the one that renders the video) driven through
// playwright-core: the DOM inspected here is the DOM that gets rendered, and no system browser is involved.
import {mkdirSync, existsSync, createReadStream, statSync} from 'node:fs';
import {createServer} from 'node:http';
import {homedir} from 'node:os';
import {join, extname, normalize} from 'node:path';
import {bundle} from '@remotion/bundler';
import {selectComposition, getCompositions, ensureBrowser} from '@remotion/renderer';
import {chromium} from 'playwright-core';

const CACHE = join(homedir(), '.cache', 'wt-cup-basketball');
export const WIDTH = 1920;
export const HEIGHT = 1080;

export function useScratch() {
  // Scratch lives under ~/.cache, never /tmp (house rule).
  const tmp = process.env.TMPDIR && !process.env.TMPDIR.startsWith('/tmp') ? process.env.TMPDIR : join(CACHE, 'tmp');
  mkdirSync(tmp, {recursive: true});
  process.env.TMPDIR = tmp;
  return tmp;
}

const MIME = {'.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.css': 'text/css', '.woff2': 'font/woff2', '.woff': 'font/woff', '.png': 'image/png', '.svg': 'image/svg+xml', '.map': 'application/json'};

export async function bundleEntry(entry, name) {
  useScratch();
  const outDir = join(CACHE, `bundle-${name}`);
  const dir = await bundle({entryPoint: entry, outDir, onProgress: () => {}});
  return dir;
}

export function serveDir(dir) {
  return new Promise((resolve) => {
    const server = createServer((req, res) => {
      const url = decodeURIComponent((req.url ?? '/').split('?')[0]);
      let f = normalize(join(dir, url === '/' ? 'index.html' : url));
      if (!f.startsWith(dir) || !existsSync(f) || statSync(f).isDirectory()) {
        res.statusCode = 404;
        res.end('not found');
        return;
      }
      res.setHeader('content-type', MIME[extname(f)] ?? 'application/octet-stream');
      createReadStream(f).pipe(res);
    });
    server.listen(0, '127.0.0.1', () => resolve({server, url: `http://127.0.0.1:${server.address().port}`}));
  });
}

export async function listCompositions(serveUrl) {
  useScratch();
  const comps = await getCompositions(serveUrl, {inputProps: {}});
  return comps;
}

export async function launch() {
  useScratch();
  await ensureBrowser();
  const base = join(process.cwd(), 'node_modules', '.remotion', 'chrome-headless-shell');
  const exe = join(base, 'linux64', 'chrome-headless-shell-linux64', 'chrome-headless-shell');
  if (!existsSync(exe)) throw new Error(`Remotion's chrome-headless-shell not found at ${exe}`);
  return chromium.launch({executablePath: exe, headless: true});
}

// Runs inside the page: every visible text node's line boxes, and which part of each is actually on top.
function collectInPage() {
  const root = document.getElementById('root') ?? document.body;
  const out = [];
  let nodeId = 0;
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  let n;
  while ((n = walker.nextNode())) {
    const text = n.textContent.replace(/\s+/g, ' ').trim();
    if (!text) continue;
    const el = n.parentElement;
    if (!el || ['SCRIPT', 'STYLE', 'NOSCRIPT'].includes(el.tagName)) continue;
    let op = 1;
    let gone = false;
    for (let e = el; e; e = e.parentElement) {
      const cs = getComputedStyle(e);
      op *= parseFloat(cs.opacity);
      if (cs.display === 'none' || cs.visibility === 'hidden') gone = true;
    }
    if (gone || op < 0.05) continue;
    const id = nodeId++;
    const range = document.createRange();
    range.selectNodeContents(n);
    const rects = [...range.getClientRects()].filter((r) => r.width > 0.5 && r.height > 0.5);
    // Every ancestor that clips (overflow other than visible, or a clip-path inset) gives a clip rectangle.
    const clips = [];
    for (let e = el; e && e !== document.documentElement; e = e.parentElement) {
      const cs = getComputedStyle(e);
      const b = e.getBoundingClientRect();
      if (cs.overflowX !== 'visible' || cs.overflowY !== 'visible') {
        clips.push({l: b.left, t: b.top, r: b.right, b: b.bottom, by: 'overflow'});
      }
      const m = /^inset\((.*?)\)/.exec(cs.clipPath || '');
      if (m) {
        const parts = m[1].split('round')[0].trim().split(/\s+/);
        const val = (s, size) => (s.endsWith('%') ? (parseFloat(s) / 100) * size : parseFloat(s));
        const [a, c = a, d = a, f = c] = parts;
        const top = val(a, b.height);
        const right = val(c, b.width);
        const bottom = val(d, b.height);
        const left = val(f, b.width);
        clips.push({l: b.left + left, t: b.top + top, r: b.right - right, b: b.bottom - bottom, by: 'clip-path'});
      }
    }
    for (const r of rects) {
      // partly clipped: some of the box is inside a clip rectangle and some is cut off
      let clipped = null;
      for (const c of clips) {
        const ix = Math.min(r.right, c.r) - Math.max(r.left, c.l);
        const iy = Math.min(r.bottom, c.b) - Math.max(r.top, c.t);
        const inter = Math.max(0, ix) * Math.max(0, iy);
        const area = r.width * r.height;
        if (inter > 1 && inter < area - 1.5 * Math.max(r.width, r.height)) clipped = c.by;
      }
      // Sample a grid; a point counts when the topmost element there is this text's element (or inside it).
      const cols = 12;
      const rows = 3;
      let seen = 0;
      let minX = Infinity;
      let minY = Infinity;
      let maxX = -Infinity;
      let maxY = -Infinity;
      for (let i = 0; i < cols; i++) {
        for (let j = 0; j < rows; j++) {
          const x = r.left + ((i + 0.5) / cols) * r.width;
          const y = r.top + ((j + 0.5) / rows) * r.height;
          if (x < 0 || y < 0 || x >= innerWidth || y >= innerHeight) {
            seen++; // off-screen points cannot be tested; treat as visible so "outside" is judged on the raw box
            minX = Math.min(minX, x - r.width / cols / 2);
            maxX = Math.max(maxX, x + r.width / cols / 2);
            minY = Math.min(minY, y - r.height / rows / 2);
            maxY = Math.max(maxY, y + r.height / rows / 2);
            continue;
          }
          const top = document.elementFromPoint(x, y);
          if (top && (top === el || el.contains(top))) {
            seen++;
            minX = Math.min(minX, x - r.width / cols / 2);
            maxX = Math.max(maxX, x + r.width / cols / 2);
            minY = Math.min(minY, y - r.height / rows / 2);
            maxY = Math.max(maxY, y + r.height / rows / 2);
          }
        }
      }
      if (seen === 0) continue; // fully covered by something else: not visible
      out.push({
        node: id,
        clipped,
        text,
        raw: {x: r.left, y: r.top, w: r.width, h: r.height},
        vis: {x: Math.max(minX, r.left), y: Math.max(minY, r.top), w: Math.min(maxX, r.right) - Math.max(minX, r.left), h: Math.min(maxY, r.bottom) - Math.max(minY, r.top)},
      });
    }
  }
  return out;
}

/** Open a composition in a fresh page. Returns {visit(frame) -> {boxes, errors}, close()}. */
export async function openComposition(browser, serveUrl, compositionId) {
  const comp = await selectComposition({serveUrl, id: compositionId, inputProps: {}});
  const ctx = await browser.newContext({viewport: {width: comp.width, height: comp.height}, deviceScaleFactor: 1});
  const page = await ctx.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(`pageerror: ${e.message}`));
  page.on('console', (m) => {
    if (m.type() === 'error') errors.push(`console.error: ${m.text()}`);
  });
  page.on('requestfailed', (r) => errors.push(`requestfailed: ${r.url()}`));
  await page.addInitScript(() => {
    window.remotion_puppeteerTimeout = 30000;
    window.remotion_isMainTab = true;
    window.remotion_inputProps = '{}';
    window.remotion_initialFrame = 0;
    window.remotion_attempt = 1;
    window.remotion_audioEnabled = false;
    window.remotion_videoEnabled = true;
    window.remotion_logLevel = 'error';
    window.remotion_mediaCacheSizeInBytes = null;
    window.remotion_initialMemoryAvailable = null;
    window.remotion_sampleRate = 48000;
    window.remotion_broadcastChannel = new BroadcastChannel('remotion-video-frame-extraction');
    if (window.process === undefined) window.process = {};
    if (window.process.env === undefined) window.process.env = {};
    window.process.env.NODE_ENV = 'production';
  });
  await page.goto(`${serveUrl}/index.html`);
  await page.waitForFunction(() => typeof window.remotion_setBundleMode === 'function', null, {timeout: 30000});
  await page.evaluate((c) => {
    window.remotion_setBundleMode({
      type: 'composition',
      compositionName: c.id,
      serializedResolvedPropsWithSchema: '{}',
      compositionDurationInFrames: c.durationInFrames,
      compositionFps: c.fps,
      compositionHeight: c.height,
      compositionWidth: c.width,
      compositionDefaultCodec: c.defaultCodec,
      compositionDefaultOutName: c.defaultOutName,
      compositionDefaultVideoImageFormat: c.defaultVideoImageFormat,
      compositionDefaultPixelFormat: c.defaultPixelFormat,
      compositionDefaultProResProfile: c.defaultProResProfile,
      compositionDefaultSampleRate: c.defaultSampleRate,
    });
  }, comp);
  const ready = () => page.waitForFunction(() => window.remotion_renderReady === true, null, {timeout: 60000});
  await ready();
  return {
    comp,
    errors,
    async visit(frame) {
      await page.evaluate(([f, c]) => window.remotion_setFrame(f, c, 1), [frame, compositionId]);
      await ready();
      await page.evaluate(() => document.fonts.ready);
      await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
      return page.evaluate(collectInPage);
    },
    close: () => ctx.close(),
  };
}

/**
 * Visit frames 0, step, 2*step ... of a composition, plus every frame inside each window (in frames, [from, to]).
 * Returns {comp, frames: [{frame, boxes}], errors}.
 */
export async function probeComposition(browser, serveUrl, compositionId, step = 5, windows = []) {
  const page = await openComposition(browser, serveUrl, compositionId);
  const wanted = new Set();
  for (let f = 0; f < page.comp.durationInFrames; f += step) wanted.add(f);
  for (const [a, b] of windows) {
    for (let f = Math.max(0, a); f <= Math.min(page.comp.durationInFrames - 1, b); f++) wanted.add(f);
  }
  const frames = [];
  for (const f of [...wanted].sort((x, y) => x - y)) frames.push({frame: f, boxes: await page.visit(f)});
  const errors = [...page.errors];
  await page.close();
  return {comp: {id: page.comp.id, width: page.comp.width, height: page.comp.height, fps: page.comp.fps, durationInFrames: page.comp.durationInFrames}, frames, errors};
}
