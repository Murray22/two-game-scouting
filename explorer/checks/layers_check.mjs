// Browser check of the layers against `vite preview`. Expected values are computed here from layers_<team>.json by code of its own (it does not
// import src/), the page's DOM is what is read. For the featured team's whole-team view and three players (the busiest shooter, a player with 0
// tracked drives, the busiest passer): every layer chip's number, the number of elements drawn for each layer (data-layer in the court's DOM), the
// assisted rings, the "no pass recorded" tooltips, the assist arrows, the season zones' x/n and their shapes (SVG isPointInFill against the FIBA
// markings), the "0 tracked" state, the key's numbers; one arrow layer at a time and Overlay; no core-region patch while a layer is on; the highlight
// (a legend entry, a layer chip, one drawn arrow under the pointer: that class stays, every other drawn event fades); every game and play-type filter; the whole-team counts of the other two teams against meta.counts. Three replays
// (a possession-log row, a drawn shot, a drawn pass) must load, advance frames, highlight the player and carry the predicted-ball note. At 1440x900,
// 1701x947 and 1280x720: 0 console errors, no sideways overflow, no label, zone text or marker overlapping, nothing under 12 px, the replay dialog inside
// the window.   node checks/layers_check.mjs [--no-selftest | --plant]
import { spawnSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { VIEWPORTS, labelBoxes, labelProblems, launch, overflow, readData, smallText, startPreview } from './lib.mjs'

const args = process.argv.slice(2)
const PLANT = args.includes('--plant')
const manifest = readData('manifest.json')
const names = readData('names.json')
const zonesDoc = readData('zones.json')
const TEAM = manifest.featured
const D = Object.fromEntries(manifest.teams.map((t) => [t.id, readData(`layers_${t.id}.json`)]))
const scouting = readData(`scouting_${TEAM}.json`)
const EVENT_LAYERS = ['shots', 'drives', 'passes', 'picks']
const ALL_LAYERS = ['shots', 'zones', 'drives', 'passes', 'picks']

let compared = 0
const fails = [], problems = []
const eq = (label, got, want) => { compared++; if (String(got) !== String(want)) fails.push(`${label}: page "${got}" vs data "${want}"`) }

// ---- the expected side, from the JSON only
const keep = (e, f) => (f.game === null || e.game === f.game) && (f.play === 'all' || (f.play === 'half' ? !e.transition : e.transition))
function expected(d, layer, player, f) {
  const E = d.events, P = player === null ? null : d.players[player]
  let base
  if (layer === 'shots') base = (P ? P.shots.map((i) => E.shots[i]) : E.shots)
  else if (layer === 'drives') base = (P ? P.drives.map((i) => E.drives[i]) : E.drives)
  else if (layer === 'passes') base = (P ? P.passes.map((i) => E.passes[i]) : E.passes.filter((p) => !p.selfPass))
  else base = P ? [...P.picks.map((i) => ({ ...E.picks[i], role: 'handler' })), ...P.screens.map((i) => ({ ...E.picks[i], role: 'screener' }))] : E.picks.map((p) => ({ ...p, role: 'handler' }))
  const kept = base.filter((e) => keep(e, f))
  const drawn = kept.filter((e) => (layer === 'passes' ? e.loc && e.recv : layer === 'drives' ? e.loc && e.end : e.loc))
  return { total: kept.length, drawn }
}
const whole = (f) => f.game === null && f.play === 'all'
function expectedChip(d, layer, player, f) {
  if (layer === 'zones') {
    const rows = (player === null ? Object.values(d.players) : [d.players[player]]).map((p) => p.season_zones).filter(Boolean)
    const n = rows.reduce((a, r) => a + r.attempts.n, 0)
    return n > 0 ? String(n) : '0 tracked'
  }
  const e = expected(d, layer, player, f)
  if (e.total === 0) return '0 tracked'
  if (player === null && whole(f)) {
    const m = d.meta.counts
    const meta = layer === 'shots' ? m.shots.located : layer === 'drives' ? m.drives.with_end : layer === 'passes' ? m.passes.non_self_arrows : m.picks.located
    if (meta !== e.drawn.length) fails.push(`${layer}: meta.counts says ${meta} but the events give ${e.drawn.length}`)
    return String(meta)
  }
  return String(e.drawn.length)
}

// ---- reading the page
const text = (page, id) => page.evaluate((t) => document.querySelector(`[data-testid="${t}"]`)?.textContent ?? null, id)
const count = (page, sel) => page.locator(sel).count()
const settle = (page, ms = 90) => page.waitForTimeout(ms)
const pressed = async (page, id) => (await page.getAttribute(`[data-testid="${id}"]`, 'aria-pressed')) === 'true'
async function setLayers(page, want) {
  // drives and passes are one at a time unless Arrows: Overlay is on
  if (want.includes('drives') && want.includes('passes') && !(await pressed(page, 'arrows-overlay'))) await page.click('[data-testid="arrows-overlay"]')
  for (let round = 0; round < 2; round++) {
    for (const k of ALL_LAYERS) if ((await pressed(page, `chip-${k}`)) !== want.includes(k)) await page.click(`[data-testid="chip-${k}"]`)
  }
  await settle(page)
}
const openPage = async (page, url, q) => {
  await page.goto(`${url}?${q}`)
  await page.waitForSelector('[data-testid="court"]')
  await page.evaluate(() => document.fonts.ready)
  await page.waitForTimeout(250)
}

// ---- the FIBA markings, written again here, to test the drawn zone shapes
const HALF = 45.93, HOOP_Y = HALF - 40.75, ARC = 22.15, CORNER = 21.65, KEY_H = 8.04, KEY_D = 19.03, RA = 4.1
const CORNER_Y = HOOP_Y + Math.sqrt(ARC * ARC - CORNER * CORNER)
function zoneOf(sx, sy, deep) {
  const d = Math.hypot(sx, sy - HOOP_Y)
  if (d <= RA) return 'restricted_area'
  if (Math.abs(sx) <= KEY_H && sy <= KEY_D) return 'paint_non_ra'
  const three = sy <= CORNER_Y ? Math.abs(sx) > CORNER : d > ARC
  if (!three) return 'mid_range'
  if (sy <= CORNER_Y) return 'corner_3'
  return d <= deep ? 'above_break_3' : null
}
async function checkZoneShapes(page, tag) {
  const deep = zonesDoc.geometry.FAR_R
  const pts = []
  for (let sx = -24.1; sx < 24.6; sx += 1.0) for (let sy = 0.31; sy < 45; sy += 1.0) pts.push([sx, sy, zoneOf(sx, sy, deep)])
  const got = await page.evaluate((points) => {
    const els = [...document.querySelectorAll('[data-layer="zones"]')]
    return points.map(([sx, sy]) => {
      const inside = els.filter((e) => e.isPointInFill(new DOMPoint(sx, sy))).map((e) => e.getAttribute('data-zone'))
      return inside.join('+') || null
    })
  }, pts)
  let bad = 0
  pts.forEach(([sx, sy, z], i) => { if ((got[i] ?? null) !== z) { bad++; if (bad <= 3) fails.push(`${tag} zone shape at (${sx.toFixed(1)}, ${sy.toFixed(1)}): drawn ${got[i]}, markings say ${z}`) } })
  compared += pts.length
}

// ---- one selection: every layer's chip, drawn count and extras
const linked = (d) => new Set(d.events.passes.filter((p) => p.shot).map((p) => p.shot))
async function checkSelection(page, d, player, f, tag, layers = ALL_LAYERS) {
  await setLayers(page, layers)
  for (const k of ALL_LAYERS) {
    const on = layers.includes(k)
    eq(`${tag} chip ${k}`, await text(page, `chip-count-${k}`), expectedChip(d, k, player, f))
    if (k === 'zones') continue
    const exp = expected(d, k, player, f)
    eq(`${tag} drawn ${k}`, await count(page, `[data-layer="${k}"]`), on ? exp.drawn.length : 0)
    if (!on) continue
    if (k === 'shots') {
      eq(`${tag} assisted rings`, await count(page, '[data-layer="shots"][data-assisted="1"]'), exp.drawn.filter((s) => s.assisted).length)
      eq(`${tag} ring elements`, await count(page, '[data-testid="assist-ring"]'), exp.drawn.filter((s) => s.assisted).length)
      const titles = await page.evaluate(() => [...document.querySelectorAll('[data-layer="shots"]')].map((e) => [e.getAttribute('data-id'), e.querySelector('title').textContent]))
      const lk = linked(d)
      const want = exp.drawn.filter((s) => s.assisted && !lk.has(s.id)).map((s) => s.id).sort()
      eq(`${tag} shots saying "no pass recorded"`, titles.filter(([, t]) => /no pass recorded/.test(t)).map(([id]) => id).sort().join(','), want.join(','))
      for (const s of exp.drawn.filter((x) => x.assisted && x.passer != null).slice(0, 5)) {
        const t = titles.find(([id]) => id === s.id)?.[1] ?? ''
        if (!t.includes(`assisted by ${names[String(s.passer)]}`)) fails.push(`${tag} ${s.id}: tooltip "${t}" does not name the passer ${names[String(s.passer)]} from the shot row`)
        compared++
      }
      eq(`${tag} made shots`, await count(page, '[data-layer="shots"][data-made="1"]'), exp.drawn.filter((s) => s.made).length)
      eq(`${tag} threes`, await count(page, '[data-layer="shots"][data-three="1"]'), exp.drawn.filter((s) => s.three).length)
      eq(`${tag} key shots text`, await text(page, 'key-shots-text'), exp.total === 0 ? '0 tracked shots in these games.' : `${exp.drawn.length} of ${exp.total} shots drawn.`)
      const made = exp.drawn.filter((s) => s.made).length
      eq(`${tag} legend made / missed / three / assisted`, await page.evaluate(() => ['made', 'miss', 'three', 'assisted'].map((c) => document.querySelector(`[data-testid="lg-shots-${c}"] b`)?.textContent.trim()).join(' ')),
        [made, exp.drawn.length - made, exp.drawn.filter((s) => s.three).length, exp.drawn.filter((s) => s.assisted).length].join(' '))
    }
    if (k === 'passes') {
      const drawnIds = await page.evaluate(() => [...document.querySelectorAll('[data-layer="passes"]')].map((e) => e.getAttribute('data-id')))
      const selfIds = new Set(d.events.passes.filter((p) => p.selfPass).map((p) => p.id))
      eq(`${tag} self-passes drawn`, drawnIds.filter((id) => selfIds.has(id)).length, 0)
      eq(`${tag} assist arrows`, await count(page, '[data-layer="passes"][data-assist="1"]'), exp.drawn.filter((p) => p.assist).length)
      const selfN = player === null ? d.events.passes.filter((p) => p.selfPass && keep(p, f)).length : d.players[player].self_passes.filter((i) => keep(d.events.passes[i], f)).length
      eq(`${tag} key passes self text`, await text(page, 'key-passes-self'), `${selfN} self-passes (split touches, not passes) not counted or drawn.`)
      eq(`${tag} key passes text`, await text(page, 'key-passes-text'), exp.total === 0 ? '0 tracked passes in these games.' : `${exp.drawn.length} of ${exp.total} passes drawn, passer to the receiver's tracked spot.`)
      {
        const as = exp.drawn.filter((p) => p.assist).length, ch = exp.drawn.filter((p) => !p.assist && p.assistOpp).length
        eq(`${tag} legend pass / assist / chance`, await page.evaluate(() => ['plain', 'assist', 'chance'].map((c) => document.querySelector(`[data-testid="lg-passes-${c}"] b`)?.textContent.trim()).join(' ')), [exp.drawn.length - as - ch, as, ch].join(' '))
      }
    }
    if (k === 'drives') {
      for (const c of ['rim', 'kickout', 'pullup', 'interiorPass', 'turnover', 'other']) {
        const n = exp.drawn.filter((x) => x.endClass === c).length
        eq(`${tag} drives ending ${c}`, await count(page, `[data-layer="drives"][data-class="${c}"]`), n)
        eq(`${tag} legend drives ending ${c}`, await page.evaluate((cc) => document.querySelector(`[data-testid="lg-drives-${cc}"] b`)?.textContent.trim() ?? '-', c), n ? String(n) : '-')
      }
      if (exp.total === 0) eq(`${tag} drives 0-tracked key`, await text(page, 'key-drives-text'), '0 tracked drives in these games.')
    }
    if (k === 'picks') {
      eq(`${tag} picks as handler`, await count(page, '[data-layer="picks"][data-role="handler"]'), exp.drawn.filter((x) => x.role === 'handler').length)
      eq(`${tag} picks as screener`, await count(page, '[data-layer="picks"][data-role="screener"]'), exp.drawn.filter((x) => x.role === 'screener').length)
      const bad = await page.evaluate(() => [...document.querySelectorAll('[data-layer="picks"]')].filter((e) => e.querySelector('text') || /region/i.test(e.querySelector('title').textContent)).length)
      eq(`${tag} pick elements with region text`, bad, 0)
    }
  }
  if (layers.includes('zones')) {
    const rows = (player === null ? Object.values(d.players) : [d.players[player]]).map((p) => p.season_zones).filter(Boolean)
    const zoneNames = ['restricted_area', 'paint_non_ra', 'mid_range', 'corner_3', 'above_break_3']
    eq(`${tag} zones drawn`, await count(page, '[data-layer="zones"]'), rows.length ? 5 : 0)
    for (const z of zoneNames) {
      const x = rows.reduce((a, r) => a + (r.zones[z]?.x ?? 0), 0), n = rows.reduce((a, r) => a + (r.zones[z]?.n ?? 0), 0)
      eq(`${tag} zone ${z} data-x/n`, `${await page.getAttribute(`[data-testid="season-zone-${z}"]`, 'data-x')}/${await page.getAttribute(`[data-testid="season-zone-${z}"]`, 'data-n')}`, `${x}/${n}`)
      eq(`${tag} zone ${z} text on court`, await text(page, `zone-stat-${z}`), `${x}/${n}`)
      eq(`${tag} zone ${z} line in the key`, (await text(page, `zone-line-${z}`))?.replace(/^.*?(\d+\/\d+)$/, '$1'), `${x}/${n}`)
    }
    const attempts = rows.reduce((a, r) => a + r.attempts.n, 0), inZones = zoneNames.reduce((a, z) => a + rows.reduce((b, r) => b + (r.zones[z]?.n ?? 0), 0), 0)
    eq(`${tag} attempts outside the five zones`, (await text(page, 'key-zones-other'))?.split(' ')[0], attempts - inZones)
    await checkZoneShapes(page, tag)
  }
}

// ---- one arrow layer at a time, Overlay, the core-region patch off while a layer is on, and the highlight: pointing at a legend entry, a layer
// chip or one drawn arrow keeps that class (that arrow) at full strength and fades every other drawn event. Read from the DOM (data-faded and the
// computed opacity), expected sets from the JSON.
const drawnState = (page) => page.evaluate(() => [...document.querySelectorAll('[data-layer]:not([data-layer="zones"])')].map((e) => ({
  layer: e.getAttribute('data-layer'), id: e.getAttribute('data-id'), cls: e.getAttribute('data-class'), assist: e.getAttribute('data-assist'),
  faded: e.getAttribute('data-faded'), op: Number(getComputedStyle(e).opacity),
})))
// what is wrong with the drawn state if exactly the events `isHl` picks should be highlighted (and `want` of them), the rest faded
function dimProblems(state, isHl, want, tag) {
  const out = [], hl = state.filter(isHl)
  if (hl.length !== want) out.push(`${tag}: ${hl.length} events highlighted, the data says ${want}`)
  const strong = state.filter((e) => e.op >= 0.99).length, faint = state.filter((e) => e.op <= 0.15).length
  for (const e of state) {
    if (isHl(e) && e.op < 0.99) { out.push(`${tag}: highlighted ${e.layer} ${e.id} drawn at opacity ${e.op}`); break }
    if (!isHl(e) && e.op > 0.15) { out.push(`${tag}: ${e.layer} ${e.id} not faded (opacity ${e.op}); ${strong} strong, ${faint} faint`); break }
  }
  return out
}
async function checkInteractions(page, url, d, id, tag) {
  await openPage(page, url, `team=${TEAM}&tab=off&p=${id}`)
  const P = d.players[id], f0 = { game: null, play: 'all' }
  const hasCore = (scouting.offense.players[id].usual_spot.core_region?.length ?? 0) > 0
  eq(`${tag} patch with no layer on`, await count(page, '[data-testid^="patch-"]'), hasCore ? 1 : 0)
  // one at a time (the default): Passes after Drives turns Drives off
  eq(`${tag} arrows default is one at a time`, await pressed(page, 'arrows-one'), true)
  await page.click('[data-testid="chip-drives"]'); await page.click('[data-testid="chip-passes"]'); await settle(page)
  eq(`${tag} one at a time: drives chip after passes`, await pressed(page, 'chip-drives'), false)
  eq(`${tag} one at a time: drives drawn`, await count(page, '[data-layer="drives"]'), 0)
  eq(`${tag} one at a time: passes drawn`, await count(page, '[data-layer="passes"]'), expected(d, 'passes', id, f0).drawn.length)
  eq(`${tag} no patch while a layer is on`, await count(page, '[data-testid^="patch-"]'), 0)
  eq(`${tag} legend says the patch is hidden`, await text(page, 'legend-patch'), 'hidden while a layer is drawn')
  // Overlay: both
  await page.click('[data-testid="arrows-overlay"]'); await page.click('[data-testid="chip-drives"]'); await settle(page)
  const nd = expected(d, 'drives', id, f0).drawn, np = expected(d, 'passes', id, f0).drawn
  eq(`${tag} overlay: drives and passes drawn`, `${await count(page, '[data-layer="drives"]')}/${await count(page, '[data-layer="passes"]')}`, `${nd.length}/${np.length}`)
  // the highlight from a legend entry: the commonest drive ending
  const by = {}
  for (const x of nd) by[x.endClass] = (by[x.endClass] ?? 0) + 1
  const cls = Object.keys(by).sort((a, b) => by[b] - by[a] || a.localeCompare(b))[0]
  await page.mouse.move(1, 1); await settle(page, 250)
  const idle = await drawnState(page)
  eq(`${tag} nothing faded before pointing`, idle.filter((e) => e.faded === '1').length, 0)
  const planted = dimProblems(idle, (e) => e.layer === 'drives' && e.cls === cls, by[cls], `${tag} planted`)   // the same test on an un-hovered court must fail
  eq(`${tag} the dim check fires when nothing is dimmed`, planted.length > 0, true)
  await page.hover(`[data-testid="lg-drives-${cls}"]`); await settle(page, 300)
  for (const p of dimProblems(await drawnState(page), (e) => e.layer === 'drives' && e.cls === cls, by[cls], `${tag} legend ${cls} hovered`)) fails.push(p)
  compared++
  eq(`${tag} legend hover sets the focus`, await page.getAttribute('[data-testid="event-layers"]', 'data-focus'), `drives:${cls}`)
  // a pass kind from the legend
  const assists = np.filter((p) => p.assist).length
  await page.hover('[data-testid="lg-passes-assist"]'); await settle(page, 300)
  for (const p of dimProblems(await drawnState(page), (e) => e.layer === 'passes' && e.assist === '1', assists, `${tag} legend assist hovered`)) fails.push(p)
  compared++
  // a layer chip: the whole layer
  await page.hover('[data-testid="chip-passes"]'); await settle(page, 300)
  for (const p of dimProblems(await drawnState(page), (e) => e.layer === 'passes', np.length, `${tag} passes chip hovered`)) fails.push(p)
  compared++
  // one drawn arrow under the pointer, at a point where it is the topmost element
  const pt = await page.evaluate(() => {
    for (const g of document.querySelectorAll('[data-layer="drives"]')) {
      const hit = g.querySelector('.hit'), m = hit.getScreenCTM(), L = hit.getTotalLength()
      for (const t of [0.5, 0.4, 0.6, 0.3, 0.7, 0.2, 0.8]) {
        const q = hit.getPointAtLength(L * t), x = m.a * q.x + m.c * q.y + m.e, y = m.b * q.x + m.d * q.y + m.f
        if (document.elementFromPoint(x, y)?.closest('[data-layer]') === g) return { x, y, id: g.getAttribute('data-id') }
      }
    }
    return null
  })
  if (!pt) fails.push(`${tag}: no drive arrow could be pointed at`)
  else {
    await page.mouse.move(pt.x, pt.y); await settle(page, 300)
    for (const p of dimProblems(await drawnState(page), (e) => e.layer === 'drives' && e.id === pt.id, 1, `${tag} one arrow hovered`)) fails.push(p)
    compared++
  }
  await page.mouse.move(1, 1); await settle(page, 250)
  eq(`${tag} all back to normal after the pointer leaves`, (await drawnState(page)).filter((e) => e.op <= 0.15).length, 0)
  // back to One: the later layer stays
  await page.click('[data-testid="arrows-one"]'); await settle(page)
  eq(`${tag} back to one at a time keeps the later layer`, `${await pressed(page, 'chip-drives')}/${await pressed(page, 'chip-passes')}`, 'true/false')
  await page.click('[data-testid="layers-clear"]'); await settle(page)
  eq(`${tag} patch back after Clear all`, await count(page, '[data-testid^="patch-"]'), hasCore ? 1 : 0)
}

// ---- boxes: labels, zone texts, markers; overflow; the 12 px floor
async function checkLayout(page, tag) {
  const boxes = await labelBoxes(page)
  for (const p of labelProblems(boxes)) fails.push(`${tag}: ${p}`)
  compared++
  for (const b of await smallText(page)) fails.push(`${tag} text under 12 px: ${b}`)
  return boxes
}

// ---- replays
async function checkReplay(page, tag, { player }) {
  await page.waitForSelector('[data-testid="replay-svg"][data-load="ready"]', { timeout: 20000 })
  const read = () => page.evaluate(() => { const s = document.querySelector('[data-testid="replay-svg"]'); return { frame: Number(s.getAttribute('data-frame')), index: Number(s.getAttribute('data-index')) } })
  const a = await read()
  await page.waitForTimeout(1300)
  const b = await read()
  eq(`${tag} frames advance while playing`, b.frame > a.frame, true)
  const status = await text(page, 'replay-status')
  eq(`${tag} status shows clock and cameras`, /^Q\d .*players on screen: \d+ of 10/.test(status ?? ''), true)
  await page.click('[data-testid="replay-play"]')                       // pause
  await settle(page, 150)
  const c = await read()
  await page.click('[data-testid="replay-fwd"]')
  await settle(page, 150)
  const d2 = await read()
  eq(`${tag} one frame forward moves the frame`, d2.frame > c.frame, true)
  await page.click('[data-testid="replay-back"]')
  await settle(page, 150)
  eq(`${tag} one frame back returns to the frame it left`, (await read()).index, c.index)
  await page.fill('[data-testid="replay-range"]', '0').catch(() => {})
  eq(`${tag} ten players drawn`, await count(page, '[data-testid="replay-dot"]'), 10)
  const hl = await count(page, '[data-testid="replay-dot"][data-highlight="1"]')
  eq(`${tag} highlighted player`, hl, player ? 1 : 0)
  eq(`${tag} the highlighted player has the ring`, await count(page, '[data-testid="replay-ring"]'), player ? 1 : 0)
  eq(`${tag} the ball is drawn`, await count(page, '[data-testid="replay-ball"]'), 1)
  eq(`${tag} predicted-ball note`, /Ball position is predicted, not detected\./.test((await text(page, 'replay-ball-note')) ?? ''), true)
  const mine = await count(page, '[data-testid="replay-dot"][data-mine="1"]')
  eq(`${tag} five a side`, mine, 5)
  await page.click('[data-testid="replay-names"]')
  await settle(page)
  const fit = await page.evaluate(() => {
    const r = (e) => { const q = e.getBoundingClientRect(); return { x0: q.left, y0: q.top, x1: q.right, y1: q.bottom } }
    const dlg = r(document.querySelector('[data-testid="replay-dialog"]')), svg = r(document.querySelector('[data-testid="replay-svg"]'))
    const labels = [...document.querySelectorAll('.rp-name')].map((t) => ({ text: t.textContent, ...r(t) }))
    return { dlg, svg, labels, w: window.innerWidth, h: window.innerHeight, sideways: document.documentElement.scrollWidth > document.documentElement.clientWidth }
  })
  if (fit.dlg.x0 < -0.5 || fit.dlg.y0 < -0.5 || fit.dlg.x1 > fit.w + 0.5 || fit.dlg.y1 > fit.h + 0.5) fails.push(`${tag}: the replay dialog leaves the window`)
  if (fit.sideways) fails.push(`${tag}: the replay makes the page scroll sideways`)
  for (let i = 0; i < fit.labels.length; i++) {
    const p = fit.labels[i]
    if (p.x0 < fit.svg.x0 - 0.5 || p.x1 > fit.svg.x1 + 0.5 || p.y0 < fit.svg.y0 - 0.5 || p.y1 > fit.svg.y1 + 0.5) fails.push(`${tag}: replay name ${p.text} leaves the stage`)
    for (let j = i + 1; j < fit.labels.length; j++) { const q = fit.labels[j]; if (p.x0 < q.x1 && q.x0 < p.x1 && p.y0 < q.y1 && q.y0 < p.y1) fails.push(`${tag}: replay names ${p.text} and ${q.text} overlap`) }
  }
  compared += 2 + fit.labels.length
  for (const t of await smallText(page)) fails.push(`${tag} replay text under 12 px: ${t}`)
  const view0 = await page.getAttribute('[data-testid="replay-svg"]', 'data-view-half')
  await page.click('[data-testid="replay-zoom"]')
  await settle(page)
  eq(`${tag} the zoom button flips the view`, await page.getAttribute('[data-testid="replay-svg"]', 'data-view-half'), view0 === '1' ? '0' : '1')
  await page.click('[data-testid="replay-zoom"]')
  await settle(page)
  eq(`${tag} and back again, with ten players`, `${await page.getAttribute('[data-testid="replay-svg"]', 'data-view-half')}/${await count(page, '[data-testid="replay-dot"]')}`, `${view0}/10`)
  await page.keyboard.press('Escape')
  await settle(page, 150)
  eq(`${tag} Escape closes the replay`, await count(page, '[data-testid="replay-dialog"]'), 0)
}

async function run() {
  const server = await startPreview()
  const browser = await launch()
  const shown = {}
  let labelSelfTest = false, replays = 0
  try {
    // the three players, by a fixed rule
    const P = ldocPlayers()
    for (const [w, h] of VIEWPORTS) {
      const ctx = await browser.newContext({ viewport: { width: w, height: h } })
      const page = await ctx.newPage()
      page.on('console', (m) => { if (m.type() === 'error') problems.push(`console error @${w}x${h}: ${m.text()}`) })
      page.on('pageerror', (e) => problems.push(`page error @${w}x${h}: ${e.message}`))
      page.on('response', (r) => { if (r.status() >= 400) problems.push(`HTTP ${r.status()} ${r.url()}`) })
      if (PLANT) await page.route('**/data/layers_*.json', async (route) => {
        const j = await (await route.fetch()).json()
        const s = j.events.shots.find((e) => e.loc); s.loc = null                      // one shot loses its location: the page draws one fewer than the data file says
        await route.fulfill({ json: j })
      })
      const full = w === VIEWPORTS[0][0]
      const f0 = { game: null, play: 'all' }
      // whole team
      await openPage(page, server.url, `team=${TEAM}&tab=off`)
      await checkSelection(page, D[TEAM], null, f0, `@${w} team`)
      let boxes = await checkLayout(page, `@${w} team, all layers`)
      shown.teamStats = boxes.stats.length
      if (full) {
        const planted = { ...boxes, stats: [{ ...boxes.stats[0], x0: boxes.labels[0].x0, x1: boxes.labels[0].x1, y0: boxes.labels[0].y0, y1: boxes.labels[0].y1 }], zoneNames: [] }
        labelSelfTest = labelProblems(planted).some((p) => /zone stat .* overlaps label/.test(p))
          && labelProblems({ ...boxes, stats: [{ ...boxes.stats[0], x0: boxes.floor.x1 + 2, x1: boxes.floor.x1 + 30 }] }).some((p) => /leaves the court/.test(p))
        if (!labelSelfTest) fails.push('zone-stat overlap check did not fire on a planted overlap')
      }
      const ov = await overflow(page)
      if (ov.length) fails.push(`@${w} team: ${ov.join('; ')}`)
      // players
      const list = full ? P : [P[0]]
      for (const [role, id] of list) {
        await openPage(page, server.url, `team=${TEAM}&tab=off&p=${id}`)
        const tag = `@${w} ${D[TEAM].players[id].name} (${role})`
        await checkSelection(page, D[TEAM], id, f0, tag)
        boxes = await checkLayout(page, `${tag}, all layers`)
        const ovp = await overflow(page)
        if (ovp.length) fails.push(`${tag}: ${ovp.join('; ')}`)
        // each layer alone, then cleared
        if (full) {
          for (const k of ALL_LAYERS) await checkSelection(page, D[TEAM], id, f0, `${tag} ${k} alone`, [k])
          await page.click('[data-testid="layers-clear"]')
          await settle(page)
          eq(`${tag} nothing drawn after Clear all`, await count(page, '[data-layer]'), 0)
          eq(`${tag} Clear all leaves the spots`, await count(page, '[data-testid^="label-"]'), Object.keys(scouting.offense.players).filter((p) => scouting.offense.players[p].usual_spot.frames).length)
        }
      }
      // arrows one at a time / overlay, the patch, the highlight from the legend, a chip and one arrow
      if (full) await checkInteractions(page, server.url, D[TEAM], P[0][1], `@${w} ${D[TEAM].players[P[0][1]].name} interactions`)
      // filters: every game and play type, all layers on, the busiest shooter
      if (full) {
        const id = P[0][1]
        await openPage(page, server.url, `team=${TEAM}&tab=off&p=${id}`)
        for (const g of [null, ...D[TEAM].meta.games]) for (const play of ['all', 'half', 'trans']) {
          await page.click(g === null ? '[data-testid="filter-game-both"]' : `[data-testid="filter-game-${g}"]`)
          await page.click(`[data-testid="filter-play-${play}"]`)
          await checkSelection(page, D[TEAM], id, { game: g, play }, `@${w} filter game ${g ?? 'both'} / ${play}`, EVENT_LAYERS)
        }
        await page.click('[data-testid="filter-game-both"]'); await page.click('[data-testid="filter-play-all"]')
        // the team view under a filter
        await openPage(page, server.url, `team=${TEAM}&tab=off&game=${D[TEAM].meta.games[0]}&play=half`)
        await checkSelection(page, D[TEAM], null, { game: D[TEAM].meta.games[0], play: 'half' }, `@${w} team filtered`, EVENT_LAYERS)
        // the other two teams, whole-team counts from meta.counts
        for (const t of manifest.teams.filter((x) => x.id !== TEAM)) {
          await openPage(page, server.url, `team=${t.id}&tab=off`)
          await checkSelection(page, D[t.id], null, f0, `@${w} team ${t.short}`)
          const bx = await checkLayout(page, `@${w} ${t.short} team, all layers`)
          shown[t.short] = { stats: bx.stats.length }
        }
        // the defence tab has no layers
        await openPage(page, server.url, `team=${TEAM}&tab=def&layers=shots`)
        eq(`@${w} defence tab draws no layer`, await count(page, '[data-layer]'), 0)
        eq(`@${w} defence tab has no layer chips`, await count(page, '[data-testid="layers"]'), 0)
      }
      // replays, at every viewport (fit) and three of them at the full size (content)
      const p1 = P[0][1]
      await openPage(page, server.url, `team=${TEAM}&tab=off&p=${p1}&side=log`)
      const nRows = await count(page, '[data-testid="log-row"]')
      eq(`@${w} log rows`, nRows, D[TEAM].players[p1].chances.length)
      await page.locator('[data-testid="log-row"]').first().click()
      await checkReplay(page, `@${w} replay from the log`, { player: p1 }); replays++
      if (full) {
        await openPage(page, server.url, `team=${TEAM}&tab=off&layers=shots`)                       // a drawn shot of the team
        await page.locator('[data-layer="shots"]').nth(5).dispatchEvent('click')
        await checkReplay(page, `@${w} replay from a drawn shot`, { player: true }); replays++
        await openPage(page, server.url, `team=${TEAM}&tab=off&p=${P[2][1]}&layers=passes`)         // a drawn pass of the busiest passer
        await page.locator('[data-layer="passes"]').nth(3).dispatchEvent('click')
        await checkReplay(page, `@${w} replay from a drawn pass`, { player: true }); replays++
        // the team log: newest first, a row opens a replay
        await openPage(page, server.url, `team=${TEAM}&tab=off&side=log`)
        eq(`@${w} team log rows`, await count(page, '[data-testid="log-row"]'), D[TEAM].meta.counts.chances.events)
      }
      await ctx.close()
    }
  } finally { await browser.close(); server.stop() }
  return { labelSelfTest, replays, shown }
}

function ldocPlayers() {
  const d = D[TEAM], ids = Object.keys(d.players)
  const by = (f) => [...ids].sort((a, b) => f(b) - f(a) || a.localeCompare(b))
  const shooter = by((i) => d.players[i].shots.length)[0]
  const noDrives = by((i) => d.players[i].chances.length).find((i) => d.players[i].drives.length === 0)
  const passer = by((i) => d.players[i].passes.length).find((i) => i !== shooter)
  if (!noDrives) throw new Error('no player with 0 tracked drives on the featured team')
  return [['busiest shooter', shooter], ['0 tracked drives', noDrives], ['busiest passer', passer]]
}

const { labelSelfTest, replays, shown } = await run()
console.log(`featured team ${TEAM}; whole-team meta.counts: ${JSON.stringify(Object.fromEntries(['shots', 'drives', 'passes', 'picks'].map((k) => [k, D[TEAM].meta.counts[k]])))}`)
console.log(`pass arrows by team (meta.counts.passes.non_self_arrows): ${manifest.teams.map((t) => `${t.short} ${D[t.id].meta.counts.passes.non_self_arrows}`).join(' / ')}`)
console.log(`players checked: ${ldocPlayers().map(([r, i]) => `${D[TEAM].players[i].name} (${r})`).join(', ')}`)
console.log(`values compared with the JSON: ${compared}; replays opened and played: ${replays}; zone texts placed: ${shown.teamStats}`)
console.log(`zone-stat overlap check fires on a planted overlap and a text off the court: ${labelSelfTest ? 'yes' : 'NO'}`)
for (const f of fails.slice(0, 40)) console.log('FAIL  ' + f)
if (fails.length > 40) console.log(`... and ${fails.length - 40} more mismatches`)
for (const p of problems) console.log('PROBLEM  ' + p)
console.log(`mismatches ${fails.length}; console/network problems ${problems.length}`)
const bad = fails.length + problems.length > 0
if (PLANT) { console.log(bad ? 'planted failure caught (expected)' : 'PLANTED FAILURE NOT CAUGHT'); process.exit(bad ? 1 : 2) }
if (bad) process.exit(1)
if (!args.includes('--no-selftest')) {
  const self = spawnSync(process.execPath, [fileURLToPath(import.meta.url), '--plant'], { encoding: 'utf8' })
  const caught = self.status === 1 && /planted failure caught/.test(self.stdout)
  console.log(`self-test (a shot loses its location in the served data): ${caught ? 'caught, the check can fail' : 'NOT CAUGHT'}`)
  if (!caught) process.exit(1)
}
console.log('OK')
