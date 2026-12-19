// `node checks/layout-only.mjs`: sensor 1 alone on Main3, same sampling as `npm run check`, listing every distinct problem.
// For iterating on layout; `npm run check` is still the gate.
import {join, dirname} from 'node:path';
import {fileURLToPath} from 'node:url';
import {useScratch, bundleEntry, serveDir, launch, probeComposition} from './probe.mjs';
import {evaluateLayout} from './layout.mjs';
import {LINES, TIMES} from '../src/timeline.ts';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
useScratch();
const dir = await bundleEntry(join(root, 'src', 'index.ts'), 'main');
const main = await serveDir(dir);
const browser = await launch();
try {
  const windows = LINES.map((l) => [Math.floor((TIMES[l.id][0] - 0.3) * 30), Math.ceil((TIMES[l.id][0] + 0.8) * 30)]);
  const L = evaluateLayout(await probeComposition(browser, main.url, 'Main3', 3, windows));
  console.log(`${L.frames} frames; overlaps ${L.overlaps}, outside ${L.outside}, clipped ${L.clipped}, errors ${L.errors} => ${L.total}`);
  for (const d of L.pairs) console.log(`  ${d.what.slice(0, 160)} (first ${(d.first / 30).toFixed(1)} s, ${d.frames} frames)`);
  for (const e of L.detail.errors) console.log(`  error ${JSON.stringify(e)}`);
  process.exitCode = L.total === 0 ? 0 : 1;
} finally {
  await browser.close();
  main.server.close();
}
