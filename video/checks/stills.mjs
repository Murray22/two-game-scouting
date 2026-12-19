// `node checks/stills.mjs <out_dir> [seconds ...]`: full-size stills of Main3 at the given times (default: one per scene beat),
// for review. Scratch and bundle under ~/.cache (house rule: never /tmp).
import {mkdirSync} from 'node:fs';
import {join, dirname, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {homedir} from 'node:os';
import {bundle} from '@remotion/bundler';
import {renderStill, selectComposition} from '@remotion/renderer';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const CACHE = join(homedir(), '.cache', 'wt-cup-basketball');
process.env.TMPDIR = join(CACHE, 'tmp');
mkdirSync(process.env.TMPDIR, {recursive: true});
const out = resolve(process.argv[2] ?? join(CACHE, 'stills'));
mkdirSync(out, {recursive: true});
const {LINES, TIMES} = await import('../src/timeline.ts');
const times = process.argv.length > 3 ? process.argv.slice(3).map(Number) : LINES.map((l) => (TIMES[l.id][0] + TIMES[l.id][1]) / 2);
const serveUrl = await bundle({entryPoint: join(root, 'src', 'index.ts'), outDir: join(CACHE, 'bundle-stills'), onProgress: () => {}});
const composition = await selectComposition({serveUrl, id: 'Main3', inputProps: {}});
for (const s of times) {
  const frame = Math.min(composition.durationInFrames - 1, Math.round(s * composition.fps));
  const file = join(out, `still_${s.toFixed(1).padStart(5, '0')}.png`);
  await renderStill({composition, serveUrl, output: file, frame, inputProps: {}});
  console.log(file);
}
