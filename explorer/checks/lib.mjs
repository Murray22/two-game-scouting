// Shared helpers for the browser checks: build, serve with `vite preview`, launch a Chromium for playwright-core.
import { spawn, spawnSync } from 'node:child_process'
import { existsSync, readdirSync, readFileSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium } from 'playwright-core'

export const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..')
export const DATA = resolve(ROOT, 'public/data')
export const readData = (name) => JSON.parse(readFileSync(resolve(DATA, name), 'utf8'))
export const VIEWPORTS = [[1440, 900], [1701, 947], [1280, 720]]

export async function startPreview(port = 4173) {
  if (!existsSync(resolve(DATA, 'manifest.json'))) throw new Error('public/data is empty: run  python -I scripts/scouting_export.py  from the repo root')
  const b = spawnSync(resolve(ROOT, 'node_modules/.bin/vite'), ['build', '--logLevel', 'warn'], { cwd: ROOT, stdio: 'inherit' })
  if (b.status !== 0) throw new Error('vite build failed')
  const child = spawn(resolve(ROOT, 'node_modules/.bin/vite'), ['preview', '--port', String(port), '--strictPort', '--host', '127.0.0.1'], { cwd: ROOT, stdio: 'ignore' })
  const url = `http://127.0.0.1:${port}/`
  for (let i = 0; i < 100; i++) {
    try { if ((await fetch(url)).ok) return { url, stop: () => child.kill() } } catch { /* not up yet */ }
    await new Promise((r) => setTimeout(r, 200))
  }
  child.kill(); throw new Error('vite preview did not start')
}

export async function launch() {
  try { return await chromium.launch() } catch { /* fall back to a Chromium already in the playwright cache */ }
  const cache = resolve(process.env.HOME, '.cache/ms-playwright')
  const dirs = existsSync(cache) ? readdirSync(cache).filter((d) => /^chromium-\d+$/.test(d)).sort().reverse() : []
  for (const d of dirs) {
    const exe = resolve(cache, d, 'chrome-linux64/chrome')
    if (existsSync(exe)) { try { return await chromium.launch({ executablePath: exe }) } catch { /* try the next */ } }
  }
  throw new Error('no Chromium found for playwright-core (run: npx playwright-core install chromium)')
}

// ---- shared by dom_check.mjs and layers_check.mjs
// ---- labels: no name box overlaps another, a marker or a badge, and every one sits on the court floor
export const labelBoxes = (page) => page.evaluate(() => {
  const rect = (e) => { const r = e.getBoundingClientRect(); return { x0: r.left, y0: r.top, x1: r.right, y1: r.bottom } }
  const labels = [...document.querySelectorAll('[data-testid^="label-"]')].map((g) => ({ id: g.getAttribute('data-testid').slice(6), text: g.querySelector('text').textContent, ...rect(g.querySelector('text')) }))
  const circles = [...document.querySelectorAll('.markers .dot, .markers .badge circle')].map((c) => { const r = c.getBoundingClientRect(); return { cx: (r.left + r.right) / 2, cy: (r.top + r.bottom) / 2, r: r.width / 2, of: c.closest('[data-testid]').getAttribute('data-testid') } })
  const zoneNames = [...document.querySelectorAll('[data-testid="zone-label"]')].map((t) => ({ text: t.textContent, ...rect(t) }))
  const stats = [...document.querySelectorAll('[data-testid^="zone-stat-"]')].map((t) => ({ text: t.textContent, zone: t.getAttribute('data-zone'), ...rect(t) }))
  return { labels, circles, zoneNames, stats, floor: rect(document.querySelector('.court-floor')) }
})
export function labelProblems({ labels, circles, floor, zoneNames = [], stats = [] }) {
  const out = []
  const hit = (a, b) => a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1
  for (let i = 0; i < stats.length; i++) {                 // the season zones' x/n texts: clear of every name, marker, zone name and each other, and on the court
    const t = stats[i]
    for (let j = i + 1; j < stats.length; j++) if (hit(t, stats[j])) out.push(`zone stat ${t.text} overlaps zone stat ${stats[j].text}`)
    for (const l of labels) if (hit(t, l)) out.push(`zone stat ${t.text} overlaps label ${l.text}`)
    for (const z of zoneNames) if (hit(t, z)) out.push(`zone stat ${t.text} overlaps zone name ${z.text}`)
    for (const c of circles) {
      const nx = Math.max(t.x0, Math.min(c.cx, t.x1)), ny = Math.max(t.y0, Math.min(c.cy, t.y1))
      if ((c.cx - nx) ** 2 + (c.cy - ny) ** 2 < c.r * c.r) out.push(`zone stat ${t.text} overlaps ${c.of}`)
    }
    if (t.x0 < floor.x0 - 0.5 || t.x1 > floor.x1 + 0.5 || t.y0 < floor.y0 - 0.5 || t.y1 > floor.y1 + 0.5) out.push(`zone stat ${t.text} leaves the court`)
  }
  for (let i = 0; i < zoneNames.length; i++) {
    const z = zoneNames[i]
    for (let j = i + 1; j < zoneNames.length; j++) if (hit(z, zoneNames[j])) out.push(`zone name ${z.text} overlaps zone name ${zoneNames[j].text}`)
    for (const l of labels) if (hit(z, l)) out.push(`zone name ${z.text} overlaps label ${l.text}`)
    if (z.x0 < floor.x0 - 0.5 || z.x1 > floor.x1 + 0.5 || z.y0 < floor.y0 - 0.5 || z.y1 > floor.y1 + 0.5) out.push(`zone name ${z.text} leaves the court`)
  }
  for (let i = 0; i < labels.length; i++) {
    const a = labels[i]
    for (let j = i + 1; j < labels.length; j++) if (hit(a, labels[j])) out.push(`label ${a.text} overlaps label ${labels[j].text}`)
    for (const c of circles) {
      const nx = Math.max(a.x0, Math.min(c.cx, a.x1)), ny = Math.max(a.y0, Math.min(c.cy, a.y1))
      if ((c.cx - nx) ** 2 + (c.cy - ny) ** 2 < c.r * c.r) out.push(`label ${a.text} overlaps ${c.of}`)
    }
    if (a.x0 < floor.x0 - 0.5 || a.x1 > floor.x1 + 0.5 || a.y0 < floor.y0 - 0.5 || a.y1 > floor.y1 + 0.5) out.push(`label ${a.text} leaves the court`)
  }
  return out
}
// type floor of the house style: no text below 12 px on screen (HTML by computed size, SVG text by its size times the drawing scale)
export const smallText = (page) => page.evaluate(() => {
  const bad = []
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT)
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    if (!n.textContent.trim()) continue
    const e = n.parentElement
    if (!e || e.closest('script,style')) continue
    const svgText = e.closest('svg')
    const px = svgText ? parseFloat(getComputedStyle(e).fontSize) * (e.closest('svg').getScreenCTM()?.a ?? 1) : parseFloat(getComputedStyle(e).fontSize)
    if (px < 11.95) bad.push(`${(e.className?.baseVal ?? e.className) || e.tagName} "${n.textContent.trim().slice(0, 20)}" ${px.toFixed(1)}px`)
  }
  return bad.slice(0, 5)
})

export const overflow = (page) => page.evaluate(() => {
  const de = document.documentElement, out = []
  if (de.scrollWidth > de.clientWidth) out.push(`page scrolls sideways (${de.scrollWidth} > ${de.clientWidth})`)
  if (document.body.scrollWidth > document.body.clientWidth) out.push('body scrolls sideways')
  for (const sel of ['.side', '.card', '.main', '.top', '.stage']) {
    const e = document.querySelector(sel); if (e && e.scrollWidth > e.clientWidth + 1) out.push(`${sel} overflows sideways (${e.scrollWidth} > ${e.clientWidth})`)
  }
  for (const e of document.querySelectorAll('.card *')) { const r = e.getBoundingClientRect(); if (r.width && r.right > window.innerWidth + 1 && !e.closest('.mark')) { out.push(`${e.tagName}.${e.className} ends at ${Math.round(r.right)} > ${window.innerWidth}`); break } }
  return out
})

