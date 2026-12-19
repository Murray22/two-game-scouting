import { useEffect, useMemo, useState } from 'react'
import { Court, type Marker } from './Court'
import { DefenderCard, Mark, OffenceCard, TeamPanel } from './Cards'
import { browserFetcher, loadShared, loadTeam, type Scouting, type Shared, type Spot } from './data'
import { LayerChips, LayerFilters, LayerKeys, type LayerViews } from './LayerRail'
import { EventLayers, EvidenceDraw, ZoneShading, type Focus } from './LayerDraw'
import { EvidencePanel } from './EvidencePanel'
import { drawnIds, evidenceFor, familyEvents, loadEvidence, refKey, targetForRow, type EvCtx, type EvDoc, type EvRow, type LinkRef } from './evidence'
import {
  LAYER_KEYS, NO_FILTER, layerView, loadLayers, marksFor, oneArrowLayer, shotNote, toggleLayer, targetForEvent, zoneView, type EventLayer, type Filters, type Item, type LayerKey, type LayersDoc,
  type PlayFilter, type ReplayTarget, type Shot,
} from './layers'
import { fmtNum, fmtPct, groupStacks, isHollow, labels, offenceSections } from './model'
import { PossessionLog } from './PossessionLog'
import { ReplayDialog } from './ReplayDialog'
import { SOLID_MIN_POSSESSIONS } from './rules'

type Tab = 'off' | 'def'
type SideTab = 'profile' | 'log'

interface UrlState { team: number | null; tab: Tab; p: string | null; layers: LayerKey[]; game: number | null; play: PlayFilter; side: SideTab; spots: boolean; overlay: boolean }
function readUrl(): UrlState {
  const q = new URLSearchParams(window.location.search)
  const team = q.get('team'), game = q.get('game'), play = q.get('play')
  const layers = (q.get('layers') ?? '').split(',').filter((k): k is LayerKey => (LAYER_KEYS as string[]).includes(k))
  return {
    team: team ? Number(team) : null, tab: q.get('tab') === 'def' ? 'def' : 'off', p: q.get('p'), layers,
    overlay: q.get('arrows') === 'overlay' || (layers.includes('drives') && layers.includes('passes')),     // a link naming both arrow layers draws both
    game: game ? Number(game) : null, play: play === 'half' || play === 'trans' ? play : 'all', side: q.get('side') === 'log' ? 'log' : 'profile', spots: q.get('spots') !== '0',
  }
}

function writeUrl(team: number, tab: Tab, p: string | null, u: { layers: LayerKey[]; filters: Filters; side: SideTab; spots: boolean; overlay: boolean }): void {
  const q = new URLSearchParams({ team: String(team), tab })
  if (p) q.set('p', p)
  if (u.layers.length) q.set('layers', u.layers.join(','))
  if (u.filters.game !== null) q.set('game', String(u.filters.game))
  if (u.filters.play !== 'all') q.set('play', u.filters.play)
  if (u.side === 'log') q.set('side', 'log')
  if (!u.spots) q.set('spots', '0')
  if (u.overlay) q.set('arrows', 'overlay')
  window.history.replaceState(null, '', `?${q.toString()}`)
}

function markerOf(id: string, name: string, label: string, spot: Spot, possessions: number): Marker | null {
  if (!spot.frames || spot.peak_x === undefined || spot.peak_y === undefined) return null
  return {
    id, label, name, possessions, x: spot.peak_x, y: spot.peak_y,
    hollow: isHollow(possessions, SOLID_MIN_POSSESSIONS), core: spot.core_region ?? null,
  }
}

const dateText = (d: string) => new Date(d).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' })

export function App() {
  const init = useMemo(readUrl, [])
  const [shared, setShared] = useState<Shared | null>(null)
  const [team, setTeam] = useState<number | null>(init.team)
  const [docs, setDocs] = useState<Record<number, Scouting>>({})
  const [tab, setTab] = useState<Tab>(init.tab)
  const [sel, setSel] = useState<string | null>(init.p)
  const [err, setErr] = useState<string | null>(null)
  const [zoneNames, setZoneNames] = useState(false)
  const [layerDocs, setLayerDocs] = useState<Record<number, LayersDoc>>({})
  const [active, setActive] = useState<Set<LayerKey>>(() => new Set(init.layers))
  const [filters, setFilters] = useState<Filters>({ game: init.game, play: init.play })
  const [sideTab, setSideTab] = useState<SideTab>(init.side)
  const [spots, setSpots] = useState(init.spots)
  const [replay, setReplay] = useState<ReplayTarget | null>(null)
  const [overlay, setOverlay] = useState(init.overlay)          // drives and passes together; off: one arrow layer at a time (the default)
  const [focus, setFocus] = useState<Focus | null>(null)        // the legend entry or chip under the pointer: that class stays, the rest fades
  const [evDocs, setEvDocs] = useState<Record<number, EvDoc>>({})
  const [evOpen, setEvOpen] = useState<{ ref: LinkRef; view: 'items' | 'exceptions' } | null>(null)   // a clicked number: its plays on the court and in the list

  useEffect(() => { loadShared().then(setShared).catch((e: Error) => setErr(e.message)) }, [])
  const teamId = team ?? shared?.manifest.featured ?? null
  useEffect(() => {
    if (teamId === null || docs[teamId]) return
    loadTeam(teamId).then((d) => setDocs((o) => ({ ...o, [teamId]: d }))).catch((e: Error) => setErr(e.message))
  }, [teamId, docs])
  useEffect(() => {
    if (teamId === null || layerDocs[teamId]) return
    loadLayers(teamId, browserFetcher).then((d) => setLayerDocs((o) => ({ ...o, [teamId]: d }))).catch((e: Error) => setErr(e.message))
  }, [teamId, layerDocs])
  useEffect(() => {
    if (teamId === null || evDocs[teamId]) return
    loadEvidence(teamId, browserFetcher).then((d) => setEvDocs((o) => ({ ...o, [teamId]: d }))).catch((e: Error) => setErr(e.message))
  }, [teamId, evDocs])
  const doc = teamId !== null ? docs[teamId] : undefined
  const ldoc = teamId !== null ? layerDocs[teamId] : undefined
  const edoc = teamId !== null ? evDocs[teamId] : undefined
  useEffect(() => {
    if (teamId !== null && doc) writeUrl(teamId, tab, sel, { layers: LAYER_KEYS.filter((k) => active.has(k)), filters, side: sideTab, spots, overlay })
  }, [teamId, tab, sel, doc, active, filters, sideTab, spots, overlay])
  useEffect(() => { setFocus(null) }, [active, sel, tab, teamId, filters])
  useEffect(() => { setEvOpen(null) }, [sel, tab, teamId])          // a number's plays belong to one player on one tab

  const lab = useMemo(() => (doc ? labels(Object.fromEntries(Object.entries(doc.offense.players).map(([k, p]) => [k, p.name]))) : {}), [doc])
  const markers = useMemo<Marker[]>(() => {
    if (!doc) return []
    return Object.entries(doc.offense.players).flatMap(([id, p]) => {
      const m = tab === 'off'
        ? markerOf(id, p.name, lab[id], p.usual_spot, p.possessions.offense)
        : markerOf(id, p.name, lab[id], doc.defense.players[id].spot, doc.defense.players[id].possessions)
      return m ? [m] : []
    })
  }, [doc, tab, lab])

  const selected = sel && markers.some((m) => m.id === sel) ? sel : null
  const layersOn = tab === 'off' ? LAYER_KEYS.filter((k) => active.has(k)) : []
  const views = useMemo<LayerViews>(() => {
    if (!ldoc) return {}
    const o: LayerViews = {}
    for (const k of layersOn) if (k !== 'zones') o[k as EventLayer] = layerView(ldoc, k as EventLayer, selected, filters)
    return o
  }, [ldoc, layersOn.join(','), selected, filters]) // eslint-disable-line react-hooks/exhaustive-deps
  const zones = useMemo(() => (ldoc ? zoneView(ldoc, selected) : null), [ldoc, selected])
  const games = useMemo(() => (doc ? [...doc.meta.games].sort((a, b) => a.date.localeCompare(b.date)) : []), [doc])
  const evCtx = useMemo<EvCtx | null>(() => (doc && ldoc && edoc && shared ? { doc, ldoc, edoc, names: shared.names, gameOrder: games.map((g) => g.game_id) } : null), [doc, ldoc, edoc, shared, games])
  const evidence = useMemo(() => (evOpen && selected && evCtx ? evidenceFor(evOpen.ref, selected, evCtx) : null), [evOpen, selected, evCtx])
  const evHighlight = useMemo(() => (evidence && evOpen ? drawnIds(evidence, evOpen.view) : null), [evidence, evOpen])
  const evDrawn = useMemo(() => (evidence && evOpen && evCtx && evHighlight && (evidence.family === 'iso' || evidence.family === 'dpicks' || evidence.family === 'closeouts')
    ? { family: evidence.family, events: familyEvents(evidence, evCtx), ids: evHighlight } : null), [evidence, evOpen, evCtx, evHighlight])

  if (err) return <div className="boot err" role="alert">Could not load the data: {err}</div>
  if (!shared || !doc || !ldoc || !edoc || teamId === null) return <div className="boot">Loading the scouting report</div>
  const featured = shared.manifest.featured
  const pick = (id: string | null) => setSel(id)
  const gameLabel = (id: number) => { const g = doc.meta.games.find((x) => x.game_id === id); return g ? `${g.home ? 'vs' : 'at'} ${g.opponent_name}, ${new Date(g.date).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' })}` : `game ${id}` }
  const closeEv = () => setEvOpen(null)
  const toggle = (k: LayerKey) => { closeEv(); setActive((a) => toggleLayer(a, k, overlay)) }      // one arrow layer at a time unless Overlay
  const setArrows = (v: boolean) => { closeEv(); setOverlay(v); if (!v) setActive(oneArrowLayer) }
  const changeFilters = (f: Filters) => { closeEv(); setFilters(f) }
  const printsN = (r: LinkRef) => r.k === 'metric' || r.k === 'shot' || r.k === 'end' || r.k === 'switch'
  /** A number was clicked: its plays go on the court (the matching layer on, the filters off so the court holds exactly the number's events) and into the list; a second click closes them. */
  const openLink = (ref: LinkRef) => {
    if (!selected || !evCtx) return
    if (evOpen && refKey(evOpen.ref) === refKey(ref)) { setEvOpen(null); return }
    const e = evidenceFor(ref, selected, evCtx)
    if (tab === 'off') { setActive(new Set(e.layer ? [e.layer] : [])); setFilters(NO_FILTER) }
    setReplay(null)
    setEvOpen({ ref, view: 'items' })
  }
  const openRow = (r: EvRow) => { if (selected) setReplay(targetForRow(r, selected, doc.offense.players[selected].name)) }
  const cardRow = (ref: LinkRef) => (ref.k === 'metric' && selected ? offenceSections(doc.offense.players[selected], shared.m, shared.manifest).flatMap((x) => x.rows).find((r) => r.id === ref.key) : undefined)
  const openEvent = (kind: 'shot' | 'drive' | 'pass' | 'pick', it: Item) => setReplay(targetForEvent(it.ev, kind, selected ?? String(it.ev.player), { names: shared.names }))
  const playerName = selected ? doc.offense.players[selected].name : null
  const replayPath = replay ? ldoc.meta.replay[String(replay.game)] : null
  const linking = { openKey: evOpen ? refKey(evOpen.ref) : null, onOpen: openLink }
  const hollowN = markers.filter((m) => m.hollow).length
  const stackN = groupStacks(markers.map((m) => ({ id: m.id, x: m.x, y: m.y, possessions: m.possessions }))).filter((s) => s.ids.length > 1).length
  const sp = doc.meta.spot_peak
  const agree = shared.zones.agreement
  const side = tab === 'off' ? 'offensive' : 'defensive'

  return (
    <div className="app">
      <header className="banner card" data-testid="banner">
        <div className="brand">
          <h1>Two-game scouting report</h1>
          <p className="team-line"><i className={`team-dot ${tab}`} aria-hidden="true" /><span data-testid="team-name">{doc.meta.team_name}</span></p>
          <p className="how" data-testid="how-to-read">
            How to read this: each dot is where a player stood most often in set half-court play over two tracked games; click one for his profile.
          </p>
          <p className="credit">
            {doc.meta.games.map((g) => `${g.home ? 'vs' : 'at'} ${g.opponent_name}, ${dateText(g.date)}`).join(' · ')} · Data: SkillCorner Open Data
          </p>
        </div>
        <div className="controls">
          <div>
            <div className="ctl-label" id="view-label">View</div>
            <div className="seg" role="tablist" aria-labelledby="view-label">
              <button role="tab" aria-selected={tab === 'off'} onClick={() => { setTab('off'); setSel(null); setReplay(null) }} data-testid="tab-off">Offence</button>
              <button role="tab" aria-selected={tab === 'def'} onClick={() => { setTab('def'); setSel(null); setReplay(null); setSideTab('profile') }} data-testid="tab-def">Defence</button>
            </div>
          </div>
          <div>
            <div className="ctl-label" id="team-label">Team</div>
            <div className="seg" role="group" aria-labelledby="team-label">
              {shared.manifest.teams.map((t) => (
                <button key={t.id} aria-pressed={t.id === teamId} onClick={() => { setTeam(t.id); setSel(null); setReplay(null); setFilters((f) => ({ ...f, game: null })) }} data-testid={`team-${t.id}`}
                  title={t.id === featured ? `Chosen by the pre-registered rule: ${t.cells} cells with tracked n at or above m_T` : `${t.cells} cells with tracked n at or above m_T`}>
                  {t.short}{t.id === featured && <i aria-label="featured team">{' ★'}</i>}
                </button>
              ))}
            </div>
          </div>
        </div>
      </header>
      <main className="main">
        <section className="stage card" aria-label="Court">
          <div className="stage-head">
            <h2 className="kit-h">{tab === 'off' ? 'Offence' : 'Defence'} · most common spots · {markers.length} players</h2>
            <p className="stage-meta" data-testid="strap">
              {tab === 'off' ? 'Set half-court possessions, own ball' : 'Opponent set half-court possessions'}{tab === 'def' && '; season data covers offence only'}
            </p>
          </div>
          <div className="stage-body">
            <div className="court-wrap">
              <Court markers={markers} zones={shared.zones} selected={selected} mode={tab} onSelect={pick} showZoneNames={zoneNames} possWord={side}
                showSpots={spots || tab === 'def'} showPatch={layersOn.length === 0 && !evDrawn} dim={(layersOn.length > 0 || !!evDrawn) && selected !== null} deepR={shared.zones.geometry.FAR_R}
                zoneStats={layersOn.includes('zones') && zones ? zones.zones.map((z) => ({ zone: z.zone, text: `${z.x}/${z.n}` })) : undefined}
                under={layersOn.includes('zones') && zones ? <ZoneShading view={zones} deepR={shared.zones.geometry.FAR_R} /> : undefined}
                over={Object.keys(views).length || evDrawn ? (scale: number) => (
                  <>
                    {Object.keys(views).length > 0 && <EventLayers doc={ldoc} names={shared.names} views={views} note={(sh: Shot) => shotNote(ldoc, sh, shared.names)} onOpen={openEvent} scale={scale} focus={focus}
                      evidence={evidence && evidence.layer && evHighlight ? { layer: evidence.layer, ids: evHighlight } : null} />}
                    {evDrawn && <EvidenceDraw drawn={evDrawn} names={shared.names} scale={scale} onOpen={openRow} />}
                  </>
                ) : undefined} />
            </div>
            <aside className="rail" aria-label="Legend" data-testid="legend">
              {tab === 'off' && (
                <>
                  <LayerChips doc={ldoc} names={shared.names} player={selected} playerName={playerName} active={active} onToggle={toggle} onClear={() => { closeEv(); setActive(new Set()) }}
                    spots={spots} onSpots={() => setSpots((v) => !v)} spotCount={markers.length} filters={filters} onFilters={changeFilters}
                    games={games.map((g) => ({ id: g.game_id, label: gameLabel(g.game_id) }))} views={views} zones={zones} overlay={overlay} onOverlay={setArrows} onFocus={setFocus} />
                  <LayerKeys doc={ldoc} names={shared.names} active={new Set(layersOn)} views={views} zones={zones} playerName={playerName} onFocus={setFocus} />
                  <LayerFilters filters={filters} onFilters={changeFilters} games={games.map((g) => ({ id: g.game_id, label: gameLabel(g.game_id) }))} />
                </>
              )}
              <h3 className="kit-h">Markers</h3>
              <ul className="keys">
                <li><svg viewBox="-8 -8 16 16" aria-hidden="true"><circle className={`k-dot ${tab}`} r="6" /></svg>
                  <span><b>Most common spot</b><small data-testid="legend-solid">{markers.length - hollowN} players with {SOLID_MIN_POSSESSIONS} or more</small></span></li>
                <li><svg viewBox="-8 -8 16 16" aria-hidden="true"><circle className={`k-dot hollow ${tab}`} r="5.5" /></svg>
                  <span><b>Hollow: fewer than {SOLID_MIN_POSSESSIONS} tracked possessions</b><small data-testid="legend-hollow">{hollowN} {hollowN === 1 ? 'player' : 'players'}</small></span></li>
                {stackN > 0 && <li><svg viewBox="-8 -8 16 16" aria-hidden="true"><circle className={`k-dot ${tab}`} r="5" cx="-1" cy="1" /><circle className="k-badge" r="4" cx="3.5" cy="-3.5" /></svg>
                  <span><b>Players sharing one spot</b><small data-testid="legend-stacks">{stackN} {stackN === 1 ? 'spot' : 'spots'}; click for the list</small></span></li>}
                <li><svg viewBox="-8 -8 16 16" aria-hidden="true"><path className={`k-patch ${tab}`} d="M-6 -2 Q-5 -7 1 -6 Q7 -5 6 1 Q5 7 -1 6 Q-7 5 -6 -2Z" /></svg>
                  <span><b>Where he spends half his time</b><small data-testid="legend-patch">{layersOn.length ? 'hidden while a layer is drawn' : 'hover or pick a player'}</small></span></li>
              </ul>
              <p className="note" data-testid="legend-method">
                The dot is the peak of a smoothed map of all his tracked frames ({fmtNum(sp.bin_ft)} ft cells, {fmtNum(sp.sigma_ft)} ft smoothing), not an average position.
              </p>
              <div className="rail-row">
                <h3 className="kit-h">Zones</h3>
                <button className="chip" aria-pressed={zoneNames} onClick={() => setZoneNames((v) => !v)} data-testid="zone-names">Zone names</button>
              </div>
              <ul className="keys">
                <li><svg viewBox="-8 -8 16 16" aria-hidden="true"><path className="k-zone" d="M-7 5L7 -5" /></svg>
                  <span><b>SkillCorner's regions</b><small data-testid="legend-zones">straight lines fitted to its labels; {fmtPct(agree.x / agree.n)} agree</small></span></li>
              </ul>
            </aside>
          </div>
        </section>
        <aside className="side" data-testid="side">
          {tab === 'off' && (
            <div className="seg side-tabs" role="tablist" aria-label="Side panel">
              <button role="tab" aria-selected={sideTab === 'profile'} onClick={() => setSideTab('profile')} data-testid="side-profile">{selected ? 'Profile' : 'Team'}</button>
              <button role="tab" aria-selected={sideTab === 'log'} onClick={() => { closeEv(); setSideTab('log') }} data-testid="side-log">Possession log</button>
            </div>
          )}
          {tab === 'off' && sideTab === 'log'
            ? <PossessionLog doc={ldoc} player={selected} playerName={playerName} filters={filters} gameOrder={games.map((g) => g.game_id)} gameLabel={gameLabel} codes={shared.chanceCodes}
              names={shared.names} onOpen={setReplay} openChance={replay?.chance ?? null} />
            : selected
            ? (
              <>
                {evidence && evOpen && (() => {
                  const row = cardRow(evidence.ref)
                  const shown = row ? row.tracked.count : printsN(evidence.ref) && evidence.n !== null ? `${evidence.x}/${evidence.n}` : String(evidence.x)
                  const blend = row && row.tracked.blended && row.tracked.headline ? { headline: row.tracked.headline, mark: <Mark id={`panel-${row.id}`} tip={row.tracked.tip ?? ''} /> } : null
                  return <EvidencePanel ev={evidence} view={evOpen.view} onView={(v) => setEvOpen({ ref: evOpen.ref, view: v })} onClose={closeEv} onOpen={openRow} openId={replay?.marks?.[0]?.id ?? replay?.poss ?? null}
                    gameLabel={gameLabel} shown={shown} blend={blend} />
                })()}
                {tab === 'off'
                  ? <OffenceCard key={`o${selected}`} id={selected} doc={doc} md={shared.m} manifest={shared.manifest} outcomes={shared.outcomes.codes} onClose={() => pick(null)} link={linking} />
                  : <DefenderCard key={`d${selected}`} id={selected} doc={doc} names={shared.names} onClose={() => pick(null)} link={linking} />}
              </>
            )
            : <TeamPanel doc={doc} mode={tab} onPick={pick} />}
        </aside>
      </main>
      {replay && replayPath && (
        <ReplayDialog target={replay} replayPath={replayPath} teamId={teamId} marks={replay.marks ?? marksFor(ldoc, replay.poss, replay.player)} onClose={() => setReplay(null)} />
      )}
    </div>
  )
}
