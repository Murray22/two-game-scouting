// Browser check against `vite preview`: for the featured team, click every player on both tabs and assert that every number the
// card prints equals the value derived from the exported JSON (read from the DOM, never a screenshot); zero console errors; no
// horizontal scroll at 1440x900, 1701x947 and 1280x720; markers drawn at each player's most common spot (players sharing a spot in one
// stacked marker whose chooser lists them), hollow exactly when the player has fewer tracked possessions than src/rules.ts says; and
// no name label overlapping another label, a marker or a badge, or leaving the court (bounding boxes from the DOM).  The expected values
// are computed here from the JSON, independently of src/model.ts.
//
//   node checks/dom_check.mjs               run the check, then prove it can fail (a planted wrong count must be caught)
//   node checks/dom_check.mjs --no-selftest run the check only
//   node checks/dom_check.mjs --plant       serve the first player's T2 count one too high; EXPECT a failure (exit 1)
import { spawnSync } from 'node:child_process'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { ROOT, VIEWPORTS, labelBoxes, labelProblems, launch, overflow, readData, smallText, startPreview } from './lib.mjs'

const args = process.argv.slice(2)
const PLANT = args.includes('--plant')
const HALF = 45.93

const manifest = readData('manifest.json')
const md = readData('two_game_recovery_m.json')
const names = readData('names.json')
const zones = readData('zones.json')
const codes = readData('outcome_codes.json').codes
const MIN_SOLID = Number(/SOLID_MIN_POSSESSIONS\s*=\s*(\d+)/.exec(readFileSync(resolve(ROOT, 'src/rules.ts'), 'utf8'))[1])
const RADIUS = readData(`scouting_${manifest.featured}.json`).meta.spot_peak.radius_ft
const doc = readData(`scouting_${manifest.featured}.json`)
const players = doc.offense.players
const plantedId = Object.keys(players)[0]
if (PLANT) players[plantedId].tracked.T2 = { x: players[plantedId].tracked.T2.x, n: players[plantedId].tracked.T2.n } // expected side stays true

let compared = 0
const fails = []
const eq = (label, got, want) => { compared++; if (got !== want) fails.push(`${label}: page "${got}" vs data "${want}"`) }
const pct = (r) => `${Math.round(r * 100)}%`
const per100 = (r) => (r * 100).toFixed(1)
const snakeToCamel = (s) => s.replace(/_([a-z])/g, (_, c) => c.toUpperCase())
const xn = (c) => `${c.x}/${c.n}`
const ZONE_NAMES = { far: 'Deep (well beyond the arc)', backcourt: 'Backcourt', ra: 'restricted area' }
const peakText = (sp) => `Most common spot: ${pct(sp.peak_share.x / sp.peak_share.n)} of his half-court time within ${Number.isInteger(RADIUS) ? RADIUS : RADIUS.toFixed(1)} ft of it (${xn(sp.peak_share)} frames)`
const zoneName = (r) => ZONE_NAMES[r] ?? r
let zeroCells = 0

const METRICS = [
  ['T1', 'T1', 'shots', pct], ['T2', 'T2', 'drives', pct], ['T3', 'T3', 'drives', pct], ['T4', 'T4', 'drives', pct], ['T5', 'T5', 'drives', pct],
  ['T6_direct', 'T6', 'possessions', per100],
]
// the trust verdict, rebuilt here from the JSON: split at n = m (his own number gets half the weight), W = round(100 n / (n + m))
const verdictWant = (n, m, unit, ci) => {
  const w = Math.round((100 * n) / (n + m))
  return {
    text: n < m ? `Leans on the league: his games carry ${w}%` : `Leans on his games: ${w}%`,
    tip: `Weight on his own tracked games in the blend, n/(n+m); half at m = ${ci.m.toFixed(1)} ${unit} (post hoc 95% range ${ci.lo.toFixed(1)} to ${ci.hi.toFixed(1)}).`,
  }
}
const readVerdict = (page, id) => page.evaluate((i) => {
  const e = document.querySelector(`[data-testid="verdict-${i}"]`)
  return e ? { text: e.textContent, tip: e.getAttribute('data-tip') } : null
}, id)
let verdicts = 0
const prior = (key, mKey) => (key === 'T6_direct' ? { m: manifest.t6_direct.m, L: manifest.t6_direct.L } : { m: md.m[mKey], L: md.L[mKey] })

// ---- what the page's DOM holds for one card
const readCell = (page, testid) => page.evaluate((id) => {
  const td = document.querySelector(`[data-testid="${id}"]`)
  if (!td) return null
  const t = (sel) => td.querySelector(sel)?.textContent ?? null
  return { rate: t('[data-role="rate"]'), headline: t('[data-role="headline"]'), count: t('[data-role="count"]'), raw: t('[data-role="raw"]'), mark: !!td.querySelector('.mark'), tip: td.querySelector('.mark')?.getAttribute('data-tip') ?? null }
}, testid)
const readText = (page, testid) => page.evaluate((id) => document.querySelector(`[data-testid="${id}"]`)?.textContent ?? null, testid)
const exists = (page, testid) => page.evaluate((id) => !!document.querySelector(`[data-testid="${id}"]`), testid)

async function checkOffenceCard(page, id) {
  const p = players[id]
  const tag = `${p.name} (offence)`
  eq(`${tag} name`, await readText(page, 'card-name'), p.name)
  const g = p.season.games_played
  const vals = g ? Object.values(g) : []
  const gtxt = !p.season.present || !g ? 'no season row' : vals.every((v) => v === vals[0]) ? `${vals[0]}` : Object.entries(g).map(([k, v]) => `${v} ${k}`).join(' / ')
  eq(`${tag} season games`, await readText(page, 'season-games'), `Season games: ${gtxt}`)
  eq(`${tag} tracked possessions`, await readText(page, 'tracked-poss'), `${p.possessions.offense} tracked offensive possessions`)
  const z = Object.entries(p.usual_spot.zones).sort((a, b) => b[1].x - a[1].x || a[0].localeCompare(b[0]))[0]
  if (z) eq(`${tag} usual zone`, await readText(page, 'usual-zone'), `Usual zone: ${zoneName(z[0])} (${xn(z[1])} frames)`)
  eq(`${tag} most common spot`, await readText(page, 'most-common'), peakText(p.usual_spot))
  const games = p.tracked_games.length
  for (const [key, mKey, unit, fmt] of METRICS) {
    const t = p.tracked[key], s = p.season.metrics?.[key]
    const { m, L } = prior(key, mKey)
    const sc = await readCell(page, `season-${key}`), tc = await readCell(page, `tracked-${key}`)
    if (s) {
      eq(`${tag} ${key} season count`, sc.count, xn(s))
      eq(`${tag} ${key} season rate`, sc.rate, s.n > 0 ? fmt(s.x / s.n) : null)
    } else eq(`${tag} ${key} season cell`, sc.count, null)
    if (t.n === 0) {                                              // explicit "0 tracked": no rate, no blend, no mark
      zeroCells++
      eq(`${tag} ${key} zero state text`, await page.evaluate((id) => document.querySelector(`[data-testid="${id}"] [data-role="zero"]`)?.textContent ?? null, `tracked-${key}`), '0 tracked')
      eq(`${tag} ${key} zero state has no headline`, tc.headline, null)
      eq(`${tag} ${key} zero state has no mark`, tc.mark, false)
      eq(`${tag} ${key} zero state has no verdict`, await readVerdict(page, key), null)
      continue
    }
    eq(`${tag} ${key} tracked count`, tc.count, xn(t))
    // the blend never stops at m_T: every tracked tendency with n > 0 shows the blend, its mark and tooltip, and the raw rate beside the count
    eq(`${tag} ${key} tracked headline (blended, n = ${t.n}, m_T = ${m})`, tc.headline, fmt((t.x + m * L) / (t.n + m)))
    eq(`${tag} ${key} raw rate beside the count`, tc.raw, `raw ${fmt(t.x / t.n)}`)
    eq(`${tag} ${key} mark shown for every tracked n > 0`, tc.mark, true)
    const vw = verdictWant(t.n, m, unit, manifest.m_intervals.by[mKey]), vg = await readVerdict(page, key)
    eq(`${tag} ${key} verdict`, vg?.text ?? null, vw.text)
    eq(`${tag} ${key} verdict tooltip`, vg?.tip ?? null, vw.tip)
    verdicts++
    eq(`${tag} ${key} tooltip`, tc.tip, `${games} games of tracking, blended toward the league average; his own number counts as much as the league's at about ${Math.round(m)} ${unit}.`)
  }
  const plain = []
  if (p.season.shots) {
    const tsh = p.actions.shots
    plain.push(['catch', p.season.shots.catch_and_shoot_attempt_mix, { x: tsh.catch_and_shoot.n, n: tsh.field_goals.n }])
    plain.push(['dribble', p.season.shots.off_dribble_attempt_mix, { x: tsh.not_catch_and_shoot.n, n: tsh.field_goals.n }])
  }
  if (p.season.drives) for (const k of ['pullup', 'interior_pass', 'pullout', 'turnover', 'stoppage']) {
    plain.push([`end-${k}`, p.season.drives.end_type[k], { x: p.actions.drives.by_endType[snakeToCamel(k)] ?? 0, n: p.actions.drives.n }])
  }
  for (const [rid, s, t] of plain) {
    const sc = await readCell(page, `season-${rid}`), tc = await readCell(page, `tracked-${rid}`)
    eq(`${tag} ${rid} season count`, sc?.count, xn(s))
    eq(`${tag} ${rid} season rate`, sc?.rate, s.n > 0 ? pct(s.x / s.n) : null)
    if (t.n === 0) {
      zeroCells++
      eq(`${tag} ${rid} zero state text`, await page.evaluate((id) => document.querySelector(`[data-testid="${id}"] [data-role="zero"]`)?.textContent ?? null, `tracked-${rid}`), '0 tracked')
    } else eq(`${tag} ${rid} tracked count`, tc?.count, xn(t))
    eq(`${tag} ${rid} has no tracked rate`, tc?.rate ?? null, null)
    eq(`${tag} ${rid} has no verdict (no m)`, await readVerdict(page, rid), null)
  }
  // isolations: counts only
  const iso = p.actions.isolations
  if (iso.n === 0) eq(`${tag} isolations none`, await exists(page, 'iso-none'), true)
  else {
    eq(`${tag} isolations n`, await readText(page, 'iso-n'), `${iso.n} isolations; outcomes recorded (an isolation can have several):`)
    const got = await page.evaluate(() => [...document.querySelectorAll('[data-testid^="iso-outcome-"]')].map((e) => [e.getAttribute('data-testid').slice(12), e.querySelector('b').textContent]))
    const want = Object.entries(iso.by_outcome).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).map(([k, v]) => [k, String(v)])
    eq(`${tag} isolation outcome counts`, JSON.stringify(got), JSON.stringify(want))
    const words = await page.evaluate(() => [...document.querySelectorAll('[data-testid^="iso-code-"]')].map((e) => [e.querySelector('dt').textContent, e.querySelector('dd').textContent]))
    eq(`${tag} outcome code words`, JSON.stringify(words), JSON.stringify(want.map(([k]) => [k, codes[k] ?? 'SkillCorner outcome code'])))
  }
  // coverage table
  const vs = p.season.picks?.handler.vs_coverage ?? {}
  const tr = p.actions.picks_as_handler.by_bhrDefType
  const wantCov = ['over', 'under', 'switch', 'ice', 'blitz'].filter((c) => (vs[c]?.n ?? 0) > 0 || (tr[c] ?? 0) > 0)
  const gotCov = await page.evaluate(() => [...document.querySelectorAll('[data-testid^="cov-"]')].map((e) => e.getAttribute('data-testid')).filter((t) => /^cov-[a-z]+$/.test(t)).map((t) => t.slice(4)))
  eq(`${tag} coverage rows`, gotCov.join(','), wantCov.join(','))
  for (const c of wantCov) {
    const s = vs[c]
    eq(`${tag} ${c} season picks`, (await readCell(page, `cov-${c}-picks`))?.count, s ? String(s.n) : null)
    for (const [col, key] of [['shot', 'shot_taken'], ['pass', 'pass'], ['turnover', 'turnover']]) {
      const cell = await readCell(page, `cov-${c}-${col}`)
      if (s && !cell) { fails.push(`${tag} ${c} ${col}: cell missing`); compared++; continue }
      if (s) {
        eq(`${tag} ${c} ${col} count`, cell.count, `${s[key] ?? 0}/${s.n}`)
        eq(`${tag} ${c} ${col} rate`, cell.rate, s.n > 0 ? pct((s[key] ?? 0) / s.n) : null)
      }
    }
    eq(`${tag} ${c} tracked picks`, (await readCell(page, `cov-${c}-tracked`))?.count, String(tr[c] ?? 0))
  }
}

async function checkDefenderCard(page, id) {
  const p = players[id], d = doc.defense
  const tag = `${p.name} (defence)`
  eq(`${tag} name`, await readText(page, 'card-name'), p.name)
  eq(`${tag} possessions`, await readText(page, 'def-poss'), `${d.players[id].possessions} tracked defensive possessions`)
  eq(`${tag} scope line`, await readText(page, 'def-scope'), 'Two tracked games; season data covers offence only.')
  const z = Object.entries(d.players[id].spot.zones).sort((a, b) => b[1].x - a[1].x || a[0].localeCompare(b[0]))[0]
  if (z) eq(`${tag} usual zone`, await readText(page, 'usual-zone'), `Usual zone: ${zoneName(z[0])} (${xn(z[1])} frames)`)
  eq(`${tag} most common spot`, await readText(page, 'most-common'), peakText(d.players[id].spot))
  const pk = d.picks_defended.by_defender[id]
  eq(`${tag} ball-defender n`, await readText(page, 'ball-n'), String(pk?.as_ball_defender.n ?? 0))
  eq(`${tag} screener-defender n`, await readText(page, 'scr-n'), String(pk?.as_screener_defender.n ?? 0))
  for (const [list, obj] of [['ball-cov', pk?.as_ball_defender.by_bhrDefType ?? {}], ['scr-cov', pk?.as_screener_defender.by_scrDefType ?? {}]]) {
    const got = await page.evaluate((l) => [...document.querySelectorAll(`[data-testid^="${l}-"]`)].map((e) => [e.getAttribute('data-testid').slice(l.length + 1), e.querySelector('b').textContent]), list)
    const want = Object.entries(obj).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).map(([k, v]) => [k, String(v)])
    eq(`${tag} ${list} items`, JSON.stringify(got), JSON.stringify(want))
  }
  const matchups = Object.entries(d.matchups.pairs).filter(([k]) => k.split('|')[0] === id).map(([k, v]) => [k.split('|')[1], v.possessions])
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).slice(0, 8)
  const gotM = await page.evaluate(() => [...document.querySelectorAll('[data-testid^="matchup-"]')].map((e) => [e.getAttribute('data-testid').slice(8), e.querySelector('span').textContent, e.querySelector('b').textContent]))
  eq(`${tag} matchups`, JSON.stringify(gotM), JSON.stringify(matchups.map(([oid, n]) => [oid, names[oid], String(n)])))
  const sw = d.matchups.by_defender_switch_pairs[id]
  const swc = await readCell(page, 'switch-pairs')
  if (sw) { eq(`${tag} switch pairs count`, swc.count, xn(sw)); eq(`${tag} switch pairs rate`, swc.rate, sw.n > 0 ? pct(sw.x / sw.n) : null) }
  const co = d.closeouts.by_defender[id] ?? { n: 0 }
  eq(`${tag} closeouts n`, (await readCell(page, 'closeouts-n')).count, String(co.n))
  for (const [k, field] of [['start', 'start_distance'], ['touch', 'touch_distance'], ['end', 'end_distance']]) {
    const c = await readCell(page, `closeout-${k}`)
    eq(`${tag} closeout ${k} median`, c.rate, co[field]?.median === undefined ? 'n/a' : `${co[field].median.toFixed(1)} ft`)
    eq(`${tag} closeout ${k} n`, c.count, `n ${co[field]?.n ?? 0}`)
  }
}

async function checkTeamPanel(page, tab) {
  if (tab !== 'def') return
  const d = doc.defense
  const got = await page.evaluate(() => [...document.querySelectorAll('[data-testid^="team-cov-"]')].map((e) => [e.getAttribute('data-testid').slice(9), e.querySelector('b').textContent]))
  const want = Object.entries(d.picks_defended.by_coverage).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).map(([k, v]) => [k.replace('|', ' / ') && k, String(v)])
  eq('team coverage mix', JSON.stringify(got), JSON.stringify(want))
  const sw = d.matchups.switch_pairs
  const c = await readCell(page, 'team-switch')
  eq('team switch count', c.count, xn(sw)); eq('team switch rate', c.rate, pct(sw.x / sw.n))
}

// ---- geometry: marker centres sit at the most common spot; coinciding spots share one stacked marker; hollow by the possession rule
async function checkMarkers(page, tab, ids) {
  const g = await page.evaluate(() => {
    const svg = document.querySelector('[data-testid="court"]'), r = svg.getBoundingClientRect()
    const vb = svg.viewBox.baseVal
    const s = Math.min(r.width / vb.width, r.height / vb.height)
    const ox = r.left + (r.width - vb.width * s) / 2 - vb.x * s, oy = r.top + (r.height - vb.height * s) / 2 - vb.y * s
    const out = []
    for (const m of document.querySelectorAll('[data-testid^="marker-"], [data-testid^="stack-"]')) {
      const b = m.querySelector('.dot').getBoundingClientRect()
      const cx = (b.left + b.right) / 2, cy = (b.top + b.bottom) / 2
      out.push({ testid: m.getAttribute('data-testid'), members: m.getAttribute('data-members').split(','), hollow: m.getAttribute('data-hollow') === '1',
        badge: m.querySelector('.badge text')?.textContent ?? null, sx: (cx - ox) / s, sy: (cy - oy) / s, cx, cy })
    }
    return out
  })
  const spot = (id) => (tab === 'off' ? players[id].usual_spot : doc.defense.players[id].spot)
  const poss = (id) => (tab === 'off' ? players[id].possessions.offense : doc.defense.players[id].possessions)
  const want = ids.filter((id) => spot(id).frames)
  const drawn = g.flatMap((m) => m.members)
  eq(`${tab} every player with frames drawn once`, [...drawn].sort().join(','), [...want].sort().join(','))
  const where = {}
  for (const m of g) {
    const stacked = m.members.length > 1
    eq(`${tab} ${m.testid} kind`, m.testid.startsWith(stacked ? 'stack-' : 'marker-'), true)
    if (stacked) eq(`${tab} ${m.testid} badge`, m.badge, String(m.members.length))
    eq(`${tab} ${m.testid} hollow`, m.hollow, m.members.every((id) => poss(id) < MIN_SOLID))
    for (const id of m.members) {
      const sp = spot(id), w = { sx: -sp.peak_y, sy: sp.peak_x + HALF }
      compared += 2
      if (Math.abs(m.sx - w.sx) > 0.06 || Math.abs(m.sy - w.sy) > 0.06) fails.push(`${tab} marker ${players[id].name}: drawn (${m.sx.toFixed(2)}, ${m.sy.toFixed(2)}) vs most common spot (${w.sx.toFixed(2)}, ${w.sy.toFixed(2)}) in half-court feet`)
      where[id] = { cx: m.cx, cy: m.cy, stacked, testid: m.testid }
    }
  }
  // players at the same spot are exactly the stack's members
  const key = (id) => `${spot(id).peak_x}|${spot(id).peak_y}`
  for (const m of g) for (const id of want) if (!m.members.includes(id) && key(id) === key(m.members[0])) fails.push(`${tab} ${players[id].name} shares a spot with ${m.testid} but is not in it`)
  // legend counts
  const hollowN = want.filter((id) => poss(id) < MIN_SOLID).length
  eq(`${tab} legend hollow count`, await readText(page, 'legend-hollow'), `${hollowN} ${hollowN === 1 ? 'player' : 'players'}`)
  eq(`${tab} legend solid count`, await readText(page, 'legend-solid'), `${want.length - hollowN} players with ${MIN_SOLID} or more`)
  return where
}

async function checkLabels(page, tag, nWant) {
  const boxes = await labelBoxes(page)
  eq(`${tag} one label per drawn player`, String(boxes.labels.length), String(nWant))
  compared++
  for (const p of labelProblems(boxes)) fails.push(`${tag}: ${p}`)
  return boxes
}

async function run() {
  const server = await startPreview()
  const browser = await launch()
  const problems = [], overflowReport = []
  let clicked = 0
  let labelSelfTest = false
  const stacked = new Set()
  try {
    for (const [w, h] of VIEWPORTS) {
      const ctx = await browser.newContext({ viewport: { width: w, height: h } })
      const page = await ctx.newPage()
      page.on('console', (m) => { if (m.type() === 'error') problems.push(`console error @${w}x${h}: ${m.text()}`) })
      page.on('pageerror', (e) => problems.push(`page error @${w}x${h}: ${e.message}`))
      page.on('response', (r) => { if (r.status() >= 400) problems.push(`HTTP ${r.status()} ${r.url()}`) })
      if (PLANT) await page.route('**/data/scouting_*.json', async (route) => {
        const j = await (await route.fetch()).json()
        j.offense.players[plantedId].tracked.T2.x += 1
        await route.fulfill({ json: j })
      })
      const full = w === VIEWPORTS[0][0]
      for (const tab of ['off', 'def']) {
        await page.goto(`${server.url}?team=${manifest.featured}&tab=${tab}`)
        await page.waitForSelector('[data-testid="court"]')
        await page.evaluate(() => document.fonts.ready)               // positions are read once the web fonts have settled the layout
        await page.waitForTimeout(200)
        eq(`@${w} team name`, await readText(page, 'team-name'), doc.meta.team_name)
        const ids = Object.keys(players)
        const g = await checkMarkers(page, tab, ids)
        const boxes = await checkLabels(page, `@${w} ${tab}`, Object.keys(g).length)
        if (full && tab === 'off') {                                   // the overlap check can fail: put one label on another's box
          const planted = { ...boxes, labels: boxes.labels.map((l, i) => (i === 1 ? { ...l, x0: boxes.labels[0].x0, x1: boxes.labels[0].x1, y0: boxes.labels[0].y0, y1: boxes.labels[0].y1 } : l)) }
          labelSelfTest = labelProblems(planted).some((p) => /overlaps label/.test(p)) && labelProblems({ ...boxes, labels: [{ ...boxes.labels[0], x0: boxes.floor.x1 + 5, x1: boxes.floor.x1 + 50 }] }).some((p) => /leaves the court/.test(p))
          if (!labelSelfTest) fails.push('label overlap check did not fire on a planted overlap')
        }
        await checkTeamPanel(page, tab)
        for (const b of await smallText(page)) fails.push(`@${w} ${tab} text under 12 px: ${b}`)
        {                                                              // the Zone names chip adds the region labels, each at least 12 px, clear of names
          await page.click('[data-testid="zone-names"]')
          eq('zone label count', String(await page.locator('[data-testid="zone-label"]').count()), String(zones.labels.length))
          await page.waitForTimeout(100)
          for (const p of labelProblems(await labelBoxes(page))) fails.push(`@${w} zone names on: ${p}`)
          for (const b of await smallText(page)) fails.push(`@${w} zone labels text under 12 px: ${b}`)
          await page.click('[data-testid="zone-names"]')
        }
        const ovTeam = await overflow(page)
        if (ovTeam.length) overflowReport.push(`@${w}x${h} ${tab} team panel: ${ovTeam.join('; ')}`)
        const clickable = ids.filter((i) => g[i])
        const firstStacked = clickable.find((i) => g[i].stacked)
        const list = full ? clickable : [...new Set(clickable.slice(0, 2).concat(clickable.slice(-1), firstStacked ? [firstStacked] : []))]   // every player at 1440x900; sample elsewhere
        for (const id of list) {
          await page.mouse.click(g[id].cx, g[id].cy)
          if (g[id].stacked) {                                            // a stack opens its chooser, which lists exactly its members
            stacked.add(`${tab} ${players[id].name}`)
            const opened = await page.waitForSelector('[data-testid="chooser"]', { timeout: 5000 }).then(() => true, () => false)
            if (!opened) {
              const top = await page.evaluate(([x, y]) => document.elementFromPoint(x, y)?.closest('[data-testid]')?.getAttribute('data-testid'), [g[id].cx, g[id].cy])
              fails.push(`@${w} ${tab} ${players[id].name}: clicking ${g[id].testid} did not open the chooser (top element there: ${top})`)
              continue
            }
            const listed = await page.evaluate(() => [...document.querySelectorAll('[data-testid^="choose-"]')].map((b) => b.getAttribute('data-testid').slice(7)))
            const members = await page.evaluate((t) => document.querySelector(`[data-testid="${t}"]`).getAttribute('data-members'), g[id].testid)
            eq(`${tab} chooser lists the stack`, listed.join(','), members)
            await page.click(`[data-testid="choose-${id}"]`)
          }
          const shown = await page.waitForSelector('[data-testid="card"]', { timeout: 5000 }).then(() => true, () => false)
          if (!shown) {
            const top = await page.evaluate(([x, y]) => { const e = document.elementFromPoint(x, y); return `${e?.tagName}.${e?.getAttribute('class')} in ${e?.closest('[data-testid]')?.getAttribute('data-testid')}` }, [g[id].cx, g[id].cy])
            fails.push(`@${w} ${tab} ${players[id].name}: clicking ${g[id].testid} opened no card (top element there: ${top})`)
            continue
          }
          if ((await readText(page, 'card-name')) !== players[id].name) fails.push(`${tab} ${players[id].name}: could not be reached by clicking its marker`)
          compared++
          if (await page.locator(`[data-testid="patch-${id}"]`).count() !== (((tab === 'off' ? players[id].usual_spot : doc.defense.players[id].spot).core_region?.length ?? 0) > 0 ? 1 : 0)) fails.push(`${tab} ${players[id].name}: core-region patch not shown for the selected player (patches: ${await page.evaluate(() => [...document.querySelectorAll('[data-testid^="patch-"]')].map((e) => e.getAttribute('data-testid')).join(','))})`)
          const patches = await page.locator('[data-testid^="patch-"]').count()
          if (patches > 1) fails.push(`${tab} ${players[id].name}: ${patches} patches drawn, expected only the selected player's`)
          compared += 2
          clicked++
          if (full) {
            if (tab === 'off') await checkOffenceCard(page, id); else await checkDefenderCard(page, id)
          }
          for (const b of await smallText(page)) fails.push(`@${w} ${tab} ${players[id].name} text under 12 px: ${b}`)
          const ov = await overflow(page)
          if (ov.length) overflowReport.push(`@${w}x${h} ${tab} ${players[id].name}: ${ov.join('; ')}`)
          await page.click('[data-testid="card-close"]')
        }
      }
      await ctx.close()
    }
    // the team switcher: each team opens and its own markers and name show
    const page = await (await browser.newContext({ viewport: { width: 1440, height: 900 } })).newPage()
    page.on('console', (m) => { if (m.type() === 'error') problems.push(`console error (switcher): ${m.text()}`) })
    await page.goto(`${server.url}?team=${manifest.featured}`)
    for (const t of manifest.teams) {
      await page.click(`[data-testid="team-${t.id}"]`)
      await page.waitForFunction((n) => document.querySelector('[data-testid="team-name"]')?.textContent === n, t.name)
      await page.evaluate(() => document.fonts.ready)
      await page.waitForTimeout(200)
      const other = readData(`scouting_${t.id}.json`)
      const withSpot = Object.values(other.offense.players).filter((p) => p.usual_spot.frames).length
      eq(`switcher ${t.short} labels`, String(await page.locator('[data-testid^="label-"]').count()), String(withSpot))
      const spots = new Set(Object.values(other.offense.players).filter((p) => p.usual_spot.frames).map((p) => `${p.usual_spot.peak_x}|${p.usual_spot.peak_y}`))
      eq(`switcher ${t.short} markers and stacks`, String(await page.locator('[data-testid^="marker-"], [data-testid^="stack-"]').count()), String(spots.size))
      const tb = await labelBoxes(page)
      for (const p of labelProblems(tb)) fails.push(`switcher ${t.short}: ${p}`)
    }
  } finally { await browser.close(); server.stop() }
  return { problems, overflowReport, clicked, stacked, labelSelfTest }
}

const { problems, overflowReport, clicked, stacked, labelSelfTest } = await run()
console.log(`players clicked: ${clicked}; values compared with the JSON: ${compared}`)
console.log(`tracked cells with n = 0 checked for the "0 tracked" state (no headline, no mark): ${zeroCells}`)
console.log(`trust verdicts compared with the rule rebuilt from the JSON (text and tooltip): ${verdicts}; counts-only and "0 tracked" rows checked for no verdict`)
console.log(`players reached through a stacked marker's chooser: ${stacked.size}`)
console.log(`label overlap check fires on a planted overlap and a label off the court: ${labelSelfTest ? 'yes' : 'NO'}`)
for (const f of fails.slice(0, 40)) console.log('FAIL  ' + f)
if (fails.length > 40) console.log(`... and ${fails.length - 40} more mismatches`)
for (const p of problems) console.log('PROBLEM  ' + p)
for (const o of overflowReport) console.log('OVERFLOW  ' + o)
console.log(`mismatches ${fails.length}; console/network problems ${problems.length}; overflow findings ${overflowReport.length}`)
const bad = fails.length + problems.length + overflowReport.length > 0
if (PLANT) { console.log(bad ? 'planted failure caught (expected)' : 'PLANTED FAILURE NOT CAUGHT'); process.exit(bad ? 1 : 2) }
if (bad) process.exit(1)
if (!args.includes('--no-selftest')) {
  const self = spawnSync(process.execPath, [fileURLToPath(import.meta.url), '--plant'], { encoding: 'utf8' })
  const caught = self.status === 1 && /planted failure caught/.test(self.stdout)
  console.log(`self-test (planted wrong T2 count): ${caught ? 'caught, the check can fail' : 'NOT CAUGHT'}`)
  if (!caught) process.exit(1)
}
console.log('OK')
