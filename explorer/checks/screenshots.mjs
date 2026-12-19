// Saves the review screenshots to checks/shots/ (gitignored): offence tab, one offence profile, defence tab, one defender profile, an open
// stack chooser and the zone names at 1440x900, the two tabs at 1701x947 and 1280x720, and, when the live reference shots exist in
// checks/shots/compare/ (ref_basketball_<w>x<h>.png, ref_soccer_<w>x<h>.png, taken from gamevibeanalytics.com), side-by-side images of ours beside them.
// The player shown is the featured team's player with the most tracked possessions on that side (a fixed rule).
//   node checks/screenshots.mjs            build, serve, shoot
import { existsSync, mkdirSync, readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { ROOT, launch, readData, startPreview } from './lib.mjs'

const OUT = resolve(ROOT, 'checks/shots'); mkdirSync(OUT, { recursive: true })
const CMP = resolve(OUT, 'compare'); mkdirSync(CMP, { recursive: true })
const manifest = readData('manifest.json')
const doc = readData(`scouting_${manifest.featured}.json`)
const top = (f) => Object.keys(doc.offense.players).sort((a, b) => f(b) - f(a) || a.localeCompare(b))[0]
const offId = top((i) => doc.offense.players[i].possessions.offense)
const defId = top((i) => doc.defense.players[i].possessions)

// the layers shots (checks/shots/layers/): players chosen by fixed rules from the layers file
const LD = readData(`layers_${manifest.featured}.json`)
const topBy = (f) => Object.keys(LD.players).sort((a, b) => f(LD.players[b]) - f(LD.players[a]) || a.localeCompare(b))[0]
const shooter = topBy((p) => p.shots.length), driver = topBy((p) => p.drives.length), picker = topBy((p) => p.picks.length + p.screens.length)
const LAY = resolve(OUT, 'layers'); mkdirSync(LAY, { recursive: true })

const server = await startPreview()
const browser = await launch()
try {
  const shootAt = async (w, h, list) => {
    const page = await (await browser.newContext({ viewport: { width: w, height: h } })).newPage()
    for (const [name, q, after] of list) {
      await page.goto(`${server.url}?team=${manifest.featured}&${q}`)
      await page.waitForSelector('[data-testid="court"]')
      await page.evaluate(() => document.fonts.ready)
      await page.waitForTimeout(300)
      if (after) await after(page)
      const file = resolve(OUT, name)
      await page.screenshot({ path: file })
      console.log(file)
    }
  }
  const openStack = async (page) => { const s = page.locator('[data-testid^="stack-"]').first(); if (await s.count()) { await s.click(); await page.waitForSelector('[data-testid="chooser"]') } }
  await shootAt(1440, 900, [
    ['1_offence_tab.png', 'tab=off'],
    ['2_offence_profile.png', `tab=off&p=${offId}`],
    ['3_defence_tab.png', 'tab=def'],
    ['4_defender_profile.png', `tab=def&p=${defId}`],
    ['5_stack_chooser.png', 'tab=off', openStack],
    ['10_zone_names.png', 'tab=def', (page) => page.click('[data-testid="zone-names"]')],
  ])
  await shootAt(1701, 947, [['6_offence_1701x947.png', `tab=off&p=${offId}`], ['7_defence_1701x947.png', 'tab=def']])
  await shootAt(1280, 720, [['8_offence_1280x720.png', 'tab=off'], ['9_defender_1280x720.png', `tab=def&p=${defId}`]])

  // the layers
  const shootLayers = async (w, h, list) => {
    const page = await (await browser.newContext({ viewport: { width: w, height: h } })).newPage()
    for (const [name, q, after] of list) {
      await page.goto(`${server.url}?team=${manifest.featured}&tab=off&${q}`)
      await page.waitForSelector('[data-testid="court"]')
      await page.evaluate(() => document.fonts.ready)
      await page.waitForTimeout(400)
      if (after) await after(page)
      const file = resolve(LAY, name)
      await page.screenshot({ path: file })
      console.log(file)
    }
  }
  const openLogRow = async (page) => {
    await page.locator('[data-testid="log-row"]').nth(2).click()
    await page.waitForSelector('[data-testid="replay-svg"][data-load="ready"]')
    await page.waitForTimeout(900)
    await page.click('[data-testid="replay-play"]')              // pause on a frame, so the shot is the same each time
  }
  const hoverLegend = (id) => async (page) => { await page.hover(`[data-testid="${id}"]`); await page.waitForTimeout(250) }
  const hoverArrow = async (page) => {                     // the pointer on one drive arrow, at a point where that arrow is the topmost thing
    const pt = await page.evaluate(() => {
      for (const g of document.querySelectorAll('[data-layer="drives"]')) {
        const hit = g.querySelector('.hit'), m = hit.getScreenCTM(), L = hit.getTotalLength()
        for (const t of [0.5, 0.4, 0.6, 0.3, 0.7]) {
          const p = hit.getPointAtLength(L * t), x = m.a * p.x + m.c * p.y + m.e, y = m.b * p.x + m.d * p.y + m.f
          if (document.elementFromPoint(x, y)?.closest('[data-layer]') === g) return { x, y }
        }
      }
      return null
    })
    if (pt) { await page.mouse.move(pt.x, pt.y); await page.waitForTimeout(250) }
  }
  await shootLayers(1440, 900, [
    ['1_shots_and_season_zones.png', `p=${shooter}&layers=shots,zones`],
    ['2_drives.png', `p=${driver}&layers=drives`],
    ['2b_passes.png', `p=${driver}&layers=passes`],
    ['2c_drives_and_passes_overlay.png', `p=${driver}&layers=drives,passes&arrows=overlay`],
    ['2d_legend_hover_rim_drives.png', `p=${driver}&layers=drives,passes&arrows=overlay`, hoverLegend('lg-drives-rim')],
    ['2e_arrow_hover.png', `p=${driver}&layers=drives,passes&arrows=overlay`, hoverArrow],
    ['3_pick_map.png', `p=${picker}&layers=picks`],
    ['4_possession_log_with_replay.png', `p=${driver}&side=log&layers=shots`, openLogRow],
    ['5_team_all_layers.png', 'layers=shots,zones,drives,passes,picks&arrows=overlay'],
    ['5b_team_shots_zones_drives.png', 'layers=shots,zones,drives'],
    ['6_possession_log.png', `p=${driver}&side=log`],
  ])
  await shootLayers(1701, 947, [
    ['7_shots_and_season_zones_1701x947.png', `p=${shooter}&layers=shots,zones`], ['8_replay_1701x947.png', `p=${driver}&side=log`, openLogRow],
    ['11_drives_and_passes_1701x947.png', `p=${driver}&layers=shots,drives,passes&arrows=overlay`],
  ])
  await shootLayers(1280, 720, [
    ['9_drives_and_passes_1280x720.png', `p=${driver}&layers=drives,passes&arrows=overlay`], ['10_replay_1280x720.png', `p=${driver}&side=log`, openLogRow],
    ['12_shots_zones_drives_1280x720.png', `p=${shooter}&layers=shots,zones,drives`],
  ])

  // the plays behind a number (checks/shots/evidence/): a number clicked with its plays on the court and in the list, the exceptions, a replay opened from the list,
  // a defender number and the closeouts; the players are chosen by fixed rules from the data (most drives; most picks defended as the ball handler's defender; most direct picks as the handler)
  const EVD = resolve(OUT, 'evidence'); mkdirSync(EVD, { recursive: true })
  const EV = readData(`evidence_${manifest.featured}.json`)
  const directPicks = (id) => LD.players[id].picks.filter((i) => LD.events.picks[i].direct).length
  const handler = Object.keys(LD.players).sort((a, b) => directPicks(b) - directPicks(a) || a.localeCompare(b))[0]
  const guard = Object.keys(EV.players).sort((a, b) => EV.players[b].dpicks_ball.length - EV.players[a].dpicks_ball.length || a.localeCompare(b))[0]
  const shootEv = async (w, h, list) => {
    const page = await (await browser.newContext({ viewport: { width: w, height: h } })).newPage()
    for (const [name, q, after] of list) {
      await page.goto(`${server.url}?team=${manifest.featured}&${q}`)
      await page.waitForSelector('[data-testid="card"]')
      await page.evaluate(() => document.fonts.ready)
      await page.waitForTimeout(300)
      if (after) await after(page)
      await page.waitForTimeout(250)
      const file = resolve(EVD, `${name}_${w}x${h}.png`)
      await page.screenshot({ path: file })
      console.log(file)
    }
  }
  const clickNum = (ref) => async (page) => { await page.click(`[data-testid="card"] button.num[data-ref="${ref}"]`); await page.waitForSelector(`[data-testid="evidence"][data-ref="${ref}"]`) }
  const thenExceptions = (ref) => async (page) => { await clickNum(ref)(page); await page.click('[data-testid="evidence-view-exceptions"]'); await page.waitForSelector('[data-testid="evidence"][data-view="exceptions"]') }
  const thenReplay = (ref) => async (page) => {
    await clickNum(ref)(page)
    await page.locator('[data-testid="evidence-row"]').nth(1).click()
    await page.waitForSelector('[data-testid="replay-svg"][data-load="ready"]')
    await page.waitForTimeout(900)
    await page.click('[data-testid="replay-play"]')              // pause on a frame, so the shot is the same each time
  }
  for (const [w, h] of [[1440, 900], [1701, 947]]) {
    await shootEv(w, h, [
      ['1_drives_left_plays', `tab=off&p=${driver}`, clickNum('metric:T2')],
      ['2_drives_left_exceptions', `tab=off&p=${driver}`, thenExceptions('metric:T2')],
      ['3_replay_from_the_list', `tab=off&p=${driver}`, thenReplay('metric:T2')],
      ['4_defender_coverage_plays', `tab=def&p=${guard}`, clickNum('dball')],
    ])
  }
  await shootEv(1440, 900, [
    ['5_three_point_share_plays', `tab=off&p=${shooter}`, clickNum('metric:T1')],
    ['6_pick_and_roll_handler_plays', `tab=off&p=${handler}`, clickNum('metric:T6_direct')],
    ['7_defender_closeouts', `tab=def&p=${guard}`, clickNum('closeouts')],
    ['8_season_number_says_no_plays', `tab=off&p=${driver}`, async (page) => { await page.click('[data-testid="season-link-T2"]') }],
    ['9_catch_and_shoot_note', `tab=off&p=${shooter}`, clickNum('shot:catch')],
    ['10_switch_pairs_replay_at_the_switch', `tab=def&p=${guard}`, thenReplay('switch')],
  ])

  // before / after: the first layers pass (commit cf408a4), saved in checks/shots/layers/compare/before/, beside this pass's shot of the same view
  const LCMP = resolve(LAY, 'compare')
  const lpairs = [
    ['1_shots_and_season_zones.png', '1_shots_and_season_zones.png'],
    ['2_drives_and_passes.png', '2c_drives_and_passes_overlay.png'],
    ['2_drives_and_passes.png', '2_drives.png', 'drives_one_at_a_time'],
    ['3_pick_map.png', '3_pick_map.png'],
    ['4_possession_log_with_replay.png', '4_possession_log_with_replay.png'],
    ['5_team_all_layers.png', '5_team_all_layers.png'],
    ['7_shots_and_season_zones_1701x947.png', '7_shots_and_season_zones_1701x947.png'],
    ['8_replay_1701x947.png', '8_replay_1701x947.png'],
    ['9_drives_and_passes_1280x720.png', '9_drives_and_passes_1280x720.png'],
    ['10_replay_1280x720.png', '10_replay_1280x720.png'],
  ]
  {
    const page = await (await browser.newContext({ viewport: { width: 1800, height: 600 } })).newPage()
    const img = (f) => `data:image/png;base64,${readFileSync(f).toString('base64')}`
    for (const [before, after, name] of lpairs) {
      const bf = resolve(LCMP, 'before', before)
      if (!existsSync(bf)) { console.log(`skip ${after}: no before shot ${before}`); continue }
      const out = resolve(LCMP, `before_after_${name ?? after.replace(/\.png$/, '')}.png`)
      await page.setContent(`<body style="margin:0;background:#1a2535;display:flex;gap:16px;padding:16px;font:700 14px monospace;color:#fff">
        <figure style="margin:0;flex:1"><figcaption>BEFORE (cf408a4) ${before}</figcaption><img style="width:100%" src="${img(bf)}"></figure>
        <figure style="margin:0;flex:1"><figcaption>AFTER ${after}</figcaption><img style="width:100%" src="${img(resolve(LAY, after))}"></figure></body>`)
      await page.waitForTimeout(100)
      await page.screenshot({ path: out, fullPage: true })
      console.log(out)
    }
  }

  // side by side with the live reference explorers
  const pairs = [
    ['1_offence_tab.png', 'ref_basketball_1440x900.png', 'compare_basketball_1440x900.png'],
    ['6_offence_1701x947.png', 'ref_basketball_1701x947.png', 'compare_basketball_1701x947.png'],
    ['2_offence_profile.png', 'ref_soccer_1440x900.png', 'compare_soccer_1440x900.png'],
    ['6_offence_1701x947.png', 'ref_soccer_1701x947.png', 'compare_soccer_1701x947.png'],
  ]
  const page = await (await browser.newContext({ viewport: { width: 1800, height: 600 } })).newPage()
  for (const [ours, ref, out] of pairs) {
    if (!existsSync(resolve(CMP, ref))) { console.log(`skip ${out}: no ${ref}`); continue }
    const img = (f) => `data:image/png;base64,${readFileSync(f).toString('base64')}`
    await page.setContent(`<body style="margin:0;background:#1a2535;display:flex;gap:16px;padding:16px;font:700 14px monospace;color:#fff">
      <figure style="margin:0;flex:1"><figcaption>OURS ${ours}</figcaption><img style="width:100%" src="${img(resolve(OUT, ours))}"></figure>
      <figure style="margin:0;flex:1"><figcaption>LIVE ${ref}</figcaption><img style="width:100%" src="${img(resolve(CMP, ref))}"></figure></body>`)
    await page.waitForTimeout(100)
    await page.screenshot({ path: resolve(CMP, out), fullPage: true })
    console.log(resolve(CMP, out))
  }
} finally { await browser.close(); server.stop() }
