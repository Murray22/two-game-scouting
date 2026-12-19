// Browser check of "every number opens its plays" against `vite preview`. For the featured team, every player on both tabs: every number that links to its
// plays is read out of the page's own text (the button's "11/18", "n 20" or "35"), clicked, and held to what opens: the rows in the profile column equal the
// displayed x, the exceptions (one click more) equal n - x (a share's own n; for the counts printed without an n, the total the card names elsewhere:
// his picks as handler, his isolations, picks defended as ball handler or screener, his defensive possessions), and the events on the court are exactly
// the located rows: at full strength, the rest of his events of that family drawn faded. The expected sides are read from the JSON files by code of this
// file (it does not import src/). Also: no number on the cards without a link (every printed count is inside a button, or says 0), every season number
// answers "season total: no tracked plays" in place, a replay opens from a row of every kind of number, 0 console errors, and at 1440x900, 1701x947 and
// 1280x720 the open panel causes no sideways overflow and no text under 12 px. Then the planted failures: the served evidence data loses one play
// (a closeout; a catch-and-shoot flag; a defended pick) or gains one, and the check must report that number.
//   node checks/evidence_check.mjs [--team <id>] [--players <n>]
import { VIEWPORTS, launch, overflow, readData, smallText, startPreview } from './lib.mjs'

const args = process.argv.slice(2)
const argv = (k) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : null }
const manifest = readData('manifest.json')
const TEAM = Number(argv('--team') ?? manifest.featured)
const LIMIT = argv('--players') ? Number(argv('--players')) : Infinity
const SC = readData(`scouting_${TEAM}.json`), LY = readData(`layers_${TEAM}.json`), EV = readData(`evidence_${TEAM}.json`)
const SEASON_NOTE = 'season total: no tracked plays'

// ---- the expected side, from the JSON only
const located = {
  shots: (id) => (LY.players[id]?.shots ?? []).map((i) => LY.events.shots[i]).filter((e) => e.loc),
  drives: (id) => (LY.players[id]?.drives ?? []).map((i) => LY.events.drives[i]).filter((e) => e.loc && e.end),
  picks: (id) => [...(LY.players[id]?.picks ?? []), ...(LY.players[id]?.screens ?? [])].map((i) => LY.events.picks[i]).filter((e) => e.loc),
  iso: (id) => (EV.players[id]?.isolations ?? []).map((i) => EV.isolations[i]).filter((e) => e.loc && e.end),
  dpicks: (id) => [...(EV.players[id]?.dpicks_ball ?? []), ...(EV.players[id]?.dpicks_screen ?? [])].map((i) => EV.defence.picks[i]).filter((e) => e.loc),
  closeouts: (id) => (EV.players[id]?.closeouts ?? []).map((i) => EV.defence.closeouts[i]).filter((e) => e.start && e.end),
}
const familyOf = (ref) => {
  const [k, v] = ref.split(':')
  if (k === 'metric') return v === 'T1' ? 'shots' : v === 'T6_direct' ? 'picks' : 'drives'
  if (k === 'shot') return 'shots'
  if (k === 'end') return 'drives'
  if (k === 'cover') return 'picks'
  if (k === 'iso') return 'iso'
  if (k === 'dball' || k === 'dscr') return 'dpicks'
  if (k === 'closeouts') return 'closeouts'
  return null                                   // offposs, defposs, match, switch: whole possessions, nothing at one spot
}
const layerChip = { shots: 'shots', drives: 'drives', picks: 'picks' }

let checked = 0, rowsOpened = 0, drawnChecked = 0, replays = 0, seasonNotes = 0
const fails = []
const eq = (label, got, want) => { if (String(got) !== String(want)) fails.push(`${label}: page "${got}" vs data "${want}"`) }

// ---- reading the page
const parseShown = (t) => {
  let m = /^(\d+)\/(\d+)$/.exec(t); if (m) return { x: Number(m[1]), n: Number(m[2]) }
  m = /^n (\d+)$/.exec(t); if (m) return { x: Number(m[1]), n: null }
  m = /^(\d+)$/.exec(t); if (m) return { x: Number(m[1]), n: null }
  return null
}
const cardLinks = (page) => page.evaluate(() => [...document.querySelectorAll('[data-testid="card"] button.num:not(.season)')].map((b) => ({ ref: b.getAttribute('data-ref'), text: b.querySelector('[data-role="count"]')?.textContent.trim() ?? '' })))
const domText = (page, sel) => page.evaluate((s) => document.querySelector(s)?.textContent.trim() ?? null, sel)

/** The denominator the card names for a count it prints without an n (read from the page or the scouting JSON), or null when the plays have no exceptions. */
async function otherTotal(page, ref, id, tab) {
  const [k, v] = ref.split(':')
  if (k === 'cover') return SC.offense.players[id].actions.picks_as_handler.n
  if (k === 'iso' && v) return Number(await domText(page, '[data-testid="iso-n"] [data-role="count"]'))
  if (k === 'dball' && v) return Number(await domText(page, '[data-testid="ball-n"]'))
  if (k === 'dscr' && v) return Number(await domText(page, '[data-testid="scr-n"]'))
  if (k === 'match') return Number(await domText(page, '[data-testid="def-poss"] [data-role="count"]'))
  return null
}
const t6Possessions = (id) => new Set((LY.players[id]?.picks ?? []).map((i) => LY.events.picks[i]).filter((k) => k.direct).map((k) => k.poss)).size

async function readPanel(page) {
  return page.evaluate(() => {
    const p = document.querySelector('[data-testid="evidence"]')
    if (!p) return null
    return {
      ref: p.getAttribute('data-ref'), view: p.getAttribute('data-view'),
      rows: [...p.querySelectorAll('[data-testid="evidence-row"]')].map((r) => ({ id: r.getAttribute('data-id'), kind: r.getAttribute('data-kind'), located: r.getAttribute('data-located') === '1' })),
      hasExceptionsTab: !!p.querySelector('[data-testid="evidence-view-exceptions"]'),
      blend: !!p.querySelector('[data-testid="evidence-blend"]'), blendMark: !!p.querySelector('[data-testid="evidence-blend"] .mark'),
    }
  })
}
const readCourt = (page) => page.evaluate(() => [...document.querySelectorAll('[data-layer]')].map((e) => ({ layer: e.getAttribute('data-layer'), id: e.getAttribute('data-id'), faded: e.getAttribute('data-faded') })))

async function waitPanel(page, ref, view) {
  await page.waitForFunction(([r, v]) => { const p = document.querySelector('[data-testid="evidence"]'); return !!p && p.getAttribute('data-ref') === r && p.getAttribute('data-view') === v }, [ref, view], { timeout: 5000 })
}

/** Click one number and hold what opens to the number printed. `ctx` = { tab, id, tag }. Returns the number of problems found for it. */
async function checkNumber(page, ctx, link) {
  const { tab, id, tag } = ctx
  const before = fails.length
  const shown = parseShown(link.text)
  if (!shown) { fails.push(`${tag} ${link.ref}: cannot read the printed number "${link.text}"`); return 1 }
  await page.click(`[data-testid="card"] button.num[data-ref="${link.ref}"]`)
  await waitPanel(page, link.ref, 'items')
  const panel = await readPanel(page)
  const fam = familyOf(link.ref)
  checked++
  eq(`${tag} ${link.ref} (shows ${link.text}) plays listed`, panel.rows.length, shown.x)
  rowsOpened += panel.rows.length
  // the card's pressed state and the court
  eq(`${tag} ${link.ref} button pressed`, await page.getAttribute(`[data-testid="card"] button.num[data-ref="${link.ref}"]`, 'aria-pressed'), 'true')
  const court = await readCourt(page)
  let hi = []
  const layers = [...new Set(court.map((e) => e.layer))]
  if (fam === null) { eq(`${tag} ${link.ref} nothing drawn at one spot`, layers.join(','), '') }
  else {
    eq(`${tag} ${link.ref} only the ${fam} family is drawn`, layers.join(','), court.length ? fam : '')
    const fullSet = located[fam](id)
    eq(`${tag} ${link.ref} every ${fam} event of his is on the court`, court.length, fullSet.length)
    const rowsLocated = panel.rows.filter((r) => r.located)
    hi = court.filter((e) => e.faded === '0').map((e) => e.id).sort()
    eq(`${tag} ${link.ref} highlighted on the court = located rows`, hi.join('|'), rowsLocated.map((r) => r.id).sort().join('|'))
    const known = new Set(fullSet.map((e) => e.id))
    for (const r of rowsLocated) if (!known.has(r.id)) fails.push(`${tag} ${link.ref}: row ${r.id} is not one of his located ${fam} events in the data`)
    drawnChecked += hi.length
    if (tab === 'off' && layerChip[fam]) eq(`${tag} ${link.ref} ${fam} chip on`, await page.getAttribute(`[data-testid="chip-${fam}"]`, 'aria-pressed'), 'true')
  }
  if (link.ref.startsWith('metric:') && panel.blend !== (await page.evaluate((r) => !!document.querySelector(`[data-testid="card"] [data-testid="tracked-${r}"] .mark`), link.ref.slice(7))))
    fails.push(`${tag} ${link.ref}: the blend's mark is not kept in the panel exactly when the card shows it`)
  // the exceptions
  let wantEx
  if (link.ref === 'metric:T6_direct') wantEx = shown.n - t6Possessions(id)
  else if (shown.n !== null) wantEx = shown.n - shown.x
  else { const tot = await otherTotal(page, link.ref, id, tab); wantEx = tot === null ? 0 : tot - shown.x }
  eq(`${tag} ${link.ref} exceptions tab offered`, panel.hasExceptionsTab, wantEx > 0)
  if (wantEx > 0 && panel.hasExceptionsTab) {
    await page.click('[data-testid="evidence-view-exceptions"]')
    await waitPanel(page, link.ref, 'exceptions')
    const ex = await readPanel(page)
    eq(`${tag} ${link.ref} exceptions listed`, ex.rows.length, wantEx)
    rowsOpened += ex.rows.length
    if (fam !== null) {
      const c2 = await readCourt(page)
      const hi2 = c2.filter((e) => e.faded === '0').map((e) => e.id).sort()
      eq(`${tag} ${link.ref} exceptions on the court = located rows`, hi2.join('|'), ex.rows.filter((r) => r.located).map((r) => r.id).sort().join('|'))
      const overlap = hi2.filter((i) => hi.includes(i))
      eq(`${tag} ${link.ref} no play is both a fit and an exception`, overlap.length, 0)
      drawnChecked += hi2.length
    }
    await page.click('[data-testid="evidence-view-items"]')
    await waitPanel(page, link.ref, 'items')
  }
  return fails.length - before
}

async function openReplay(page, tag, ref) {
  const row = page.locator('[data-testid="evidence-row"]').first()
  if (!(await row.count())) return
  await row.click()
  await page.waitForSelector('[data-testid="replay-svg"][data-load="ready"]', { timeout: 15000 })
  eq(`${tag} ${ref} replay ringed player named`, (await page.locator('[data-testid="replay-key"] .sw.ring').count()), 1)
  const f0 = await domText(page, '[data-testid="replay-status"]')
  await page.waitForTimeout(500)
  await page.keyboard.press('Escape')
  await page.waitForSelector('[data-testid="replay-dialog"]', { state: 'detached' })
  replays++
  void f0
}

async function everyCountHasALink(page, tag) {
  const bad = await page.evaluate(() => [...document.querySelectorAll('[data-testid="card"] [data-role="count"]')]
    .filter((e) => !e.closest('button.num') && !/^(n )?0(\/0)?$/.test(e.textContent.trim()))
    .map((e) => `${e.closest('[data-testid]')?.getAttribute('data-testid')} "${e.textContent.trim()}"`))
  for (const b of bad) fails.push(`${tag}: a printed number with no link and not 0: ${b}`)
}
async function seasonAnswers(page, tag) {
  const ids = await page.evaluate(() => [...document.querySelectorAll('[data-testid="card"] button.num.season')].map((b) => b.getAttribute('data-testid')))
  for (const t of ids) {
    await page.click(`[data-testid="${t}"]`)
    eq(`${tag} ${t} note`, await domText(page, '[data-testid="season-note"]'), SEASON_NOTE)
    await page.click(`[data-testid="${t}"]`)
    eq(`${tag} ${t} note hides again`, await page.locator('[data-testid="season-note"]').count(), 0)
    seasonNotes++
  }
}

async function checkPlayer(page, tab, id, name, opts = {}) {
  const tag = `${tab} ${name}`
  await page.goto(`${opts.url}?team=${TEAM}&tab=${tab}&p=${id}`)
  await page.waitForSelector('[data-testid="card"]')
  await page.waitForTimeout(150)
  const links = await cardLinks(page)
  if (opts.only) { for (const l of links.filter((x) => opts.only.includes(x.ref))) await checkNumber(page, { tab, id, tag }, l); return links.length }
  for (const l of links) await checkNumber(page, { tab, id, tag }, l)
  await everyCountHasALink(page, tag)
  await seasonAnswers(page, tag)
  if (opts.replays) { // one replay per kind of number, from the first row of each
    const seen = new Set()
    for (const l of links) {
      const kind = l.ref.split(':')[0]
      if (seen.has(kind)) continue
      seen.add(kind)
      await page.click(`[data-testid="card"] button.num[data-ref="${l.ref}"]`)
      await waitPanel(page, l.ref, 'items')
      await openReplay(page, tag, l.ref)
    }
  }
  return links.length
}

const server = await startPreview(4181)
const browser = await launch()
const errors = []
try {
  const ids = Object.keys(SC.offense.players)
  const byPoss = (f) => [...ids].sort((a, b) => f(b) - f(a) || a.localeCompare(b))
  const offIds = byPoss((i) => SC.offense.players[i].possessions.offense).filter((i) => SC.offense.players[i].possessions.offense > 0).slice(0, LIMIT)
  const defIds = byPoss((i) => SC.defense.players[i].possessions).filter((i) => SC.defense.players[i].possessions > 0).slice(0, LIMIT)
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } })
  const page = await ctx.newPage()
  page.setDefaultTimeout(60000)
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()) })
  page.on('pageerror', (e) => errors.push(String(e)))
  let numbers = 0
  for (const [tab, list] of [['off', offIds], ['def', defIds]]) {
    for (const [n, id] of list.entries()) {
      numbers += await checkPlayer(page, tab, id, SC.offense.players[id].name, { url: server.url, replays: n === 0 })
    }
  }
  console.log(`numbers on the cards that link to plays: ${numbers} (${offIds.length} offence cards, ${defIds.length} defender cards); numbers clicked and held to their plays: ${checked}`)
  console.log(`plays listed (fits and exceptions): ${rowsOpened}; events checked on the court: ${drawnChecked}; replays opened from rows: ${replays}; season numbers answered "${SEASON_NOTE}": ${seasonNotes}`)
  const realFails = fails.length
  console.log(`mismatches: ${realFails}`)
  for (const f of fails.slice(0, 25)) console.log('FAIL', f)

  // ---- layout with a number's plays open, at three window sizes
  const top = offIds[0], topDef = defIds[0]
  for (const [w, h] of VIEWPORTS) {
    const c = await browser.newContext({ viewport: { width: w, height: h } })
    const p = await c.newPage()
    p.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()) })
    for (const [tab, id, ref] of [['off', top, 'metric:T2'], ['def', topDef, 'dball']]) {
      await p.goto(`${server.url}?team=${TEAM}&tab=${tab}&p=${id}`)
      await p.waitForSelector('[data-testid="card"]')
      await p.click(`[data-testid="card"] button.num[data-ref="${ref}"]`)
      await waitPanel(p, ref, 'items')
      await p.evaluate(() => document.fonts.ready)
      const o = await overflow(p); const s = await smallText(p)
      for (const t of [...o, ...s]) fails.push(`${w}x${h} ${tab} panel open: ${t}`)
      const box = await p.evaluate(() => { const r = document.querySelector('[data-testid="evidence"]').getBoundingClientRect(); return { top: r.top, bottom: r.bottom, right: r.right } })
      if (box.top < -1 || box.bottom > h + 1 || box.right > w + 1) fails.push(`${w}x${h} ${tab}: the plays panel leaves the window (${JSON.stringify(box)})`)
    }
    await c.close()
  }
  console.log(`layout with the panel open at ${VIEWPORTS.map((v) => v.join('x')).join(', ')}: ${fails.length - realFails} problems`)
  const real = fails.length
  if (errors.length) { console.log(`console errors: ${errors.length}`); fails.push(...errors.map((e) => `console error: ${e}`)) }
  else console.log('console errors: 0')

  // ---- planted failures: the served data loses (or gains) one play; the check must report that number
  const planted = []
  const plant = async (name, ref, tab, id, mutate) => {
    const c = await browser.newContext({ viewport: { width: 1440, height: 900 } })
    const p = await c.newPage()
    p.setDefaultTimeout(60000)
    await p.route(`**/data/evidence_${TEAM}.json`, async (route) => {
      const r = await route.fetch(); const j = await r.json(); mutate(j)
      await route.fulfill({ response: r, body: JSON.stringify(j) })
    })
    const saved = fails.length
    await checkPlayer(p, tab, id, 'planted', { url: server.url, only: [ref] })
    const caught = fails.splice(saved)
    planted.push(`${name}: ${caught.length ? 'caught' : 'MISSED'} (${caught[0] ?? 'nothing reported'})`)
    if (!caught.length) fails.push(`planted failure not caught: ${name}`)
    await c.close()
  }
  const shooter = byPoss((i) => LY.players[i].shots.length)[0]
  const closer = byPoss((i) => EV.players[i]?.closeouts.length ?? 0)[0]
  const guard = byPoss((i) => EV.players[i]?.dpicks_ball.length ?? 0)[0]
  await plant('a catch-and-shoot flag dropped (off by one)', 'shot:catch', 'off', shooter, (j) => { const own = new Set(LY.players[shooter].shots.map((i) => LY.events.shots[i].id)); const k = j.shot_catch.findIndex((s) => own.has(s)); j.shot_catch.splice(k, 1) })
  await plant('a closeout dropped from the defender (off by one)', 'closeouts', 'def', closer, (j) => { j.players[closer].closeouts.pop() })
  await plant('a defended pick added to the ball defender (off by one)', 'dball', 'def', guard, (j) => { const other = j.players[guard].dpicks_screen[0] ?? 0; j.players[guard].dpicks_ball.push(other) })
  for (const p of planted) console.log(`planted: ${p}`)
  console.log(`planted failures caught: ${planted.filter((x) => x.includes(': caught')).length} of ${planted.length}`)
  if (fails.length) { console.log(`FAILED: ${fails.length} problems`); for (const f of fails.slice(0, 25)) console.log('  ', f); process.exitCode = 1 }
  else console.log('evidence check passed')
  void real
} finally { await browser.close(); server.stop() }
