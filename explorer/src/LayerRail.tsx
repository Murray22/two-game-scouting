// The layers part of the legend rail: one chip per layer with its count (the chip is the number of things drawn; the key under it says how many
// of what and why any are not drawn), the filters, and a key for every layer that is on. Counts come from layers.ts (meta.counts for the whole
// team with nothing filtered); nothing is counted here.
import type { ReactNode } from 'react'
import {
  DRIVE_END_ORDER, DRIVE_END_WORDS, HANDLER_COVERS, HIDDEN_WORDS, LAYER_KEYS, LAYER_LABEL, SCREENER_COVERS, ZONE_WORDS, chipCount, shotNote,
  type Filters, type LayerKey, type LayerView, type LayersDoc, type PlayFilter, type Shot, type ZoneView, type EventLayer,
} from './layers'
import { prettify } from './model'
import type { Focus } from './LayerDraw'

export type LayerViews = Partial<Record<EventLayer, LayerView>>

const Sym = ({ cls, children }: { cls: string; children: ReactNode }) => (
  <svg className="lg-sym" viewBox="-1.3 -1.3 2.6 2.6" width="16" height="16" aria-hidden="true"><g className={cls}>{children}</g></svg>
)
const Arrow = ({ cls }: { cls: string }) => (
  <svg className="lg-sym wide" viewBox="-1.6 -1.3 3.2 2.6" width="22" height="16" aria-hidden="true">
    <g className={`ev ${cls}`}><path className="shaft" d="M-1.5 0L0.5 0" /><path className="head" d="M1.5 0L0.5 -0.44L0.5 0.44Z" /></g>
  </svg>
)
// A legend entry. With `focus`, pointing at it (or focusing it with the keyboard) highlights that class on the court and fades the rest.
type OnFocus = (f: Focus | null) => void
const Lg = ({ sym, word, n, focus, onFocus }: { sym: ReactNode; word: string; n?: number; focus?: Focus; onFocus?: OnFocus }) => {
  const on = focus && onFocus ? () => onFocus(focus) : undefined, off = focus && onFocus ? () => onFocus(null) : undefined
  return (
    <span className={`lg${on ? ' live' : ''}`} tabIndex={on ? 0 : undefined} data-testid={focus ? `lg-${focus.layer}-${focus.cls}` : undefined}
      onMouseEnter={on} onMouseLeave={off} onFocus={on} onBlur={off}>
      {sym}<span>{word}{n !== undefined && <b data-role="lg-n"> {n}</b>}</span>
    </span>
  )
}

interface Props {
  doc: LayersDoc; names: Record<string, string>
  player: string | null; playerName: string | null
  active: Set<LayerKey>; onToggle: (k: LayerKey) => void; onClear: () => void
  spots: boolean; onSpots: () => void; spotCount: number
  filters: Filters; onFilters: (f: Filters) => void
  games: { id: number; label: string }[]
  views: LayerViews; zones: ZoneView | null
  overlay: boolean; onOverlay: (v: boolean) => void   // drives and passes together (off: one arrow layer at a time)
  onFocus: OnFocus
}

export function LayerChips({ doc, player, active, onToggle, onClear, spots, onSpots, spotCount, filters, playerName, overlay, onOverlay, onFocus }: Props) {
  return (
    <div className="layers" data-testid="layers">
      <div className="rail-row"><h3 className="kit-h">Layers</h3>
        <button className="chip" onClick={onClear} disabled={!active.size} data-testid="layers-clear">Clear all</button>
      </div>
      <p className="note" data-testid="layers-for">{playerName ? `Drawn for ${playerName}.` : 'Drawn for the whole team. Pick a player for his own.'}</p>
      <div className="chips layer-chips">
        <button className="chip" aria-pressed={spots} onClick={onSpots} data-testid="chip-spots" title="The players' most common spots and names"><span>Spots</span> <i data-testid="chip-count-spots">{spotCount}</i></button>
        {LAYER_KEYS.map((k) => {
          const c = chipCount(doc, k, player, filters)
          const tip = k === 'zones' ? 'His season attempts (the whole season file, not the two tracked games); the game and play filters do not apply.'
            : k === 'drives' || k === 'passes' ? `The number drawn. ${overlay ? 'Drives and passes can be on together.' : 'One arrow layer at a time; Arrows: Overlay draws both.'}` : 'The number drawn.'
          const hover = k !== 'zones' && active.has(k) ? { onMouseEnter: () => onFocus({ layer: k }), onMouseLeave: () => onFocus(null) } : {}
          return (
            <button key={k} className="chip" aria-pressed={active.has(k)} onClick={() => onToggle(k)} {...hover} data-testid={`chip-${k}`} data-count={c.n} data-tracked={c.tracked ? '1' : '0'} title={tip}>
              <span>{LAYER_LABEL[k]}</span> <i data-testid={`chip-count-${k}`}>{c.tracked ? c.n : '0 tracked'}</i>
            </button>
          )
        })}
      </div>
      <div className="rail-row arrows-row"><div className="ctl-label" id="fa-label">Arrows</div>
        <div className="seg" role="group" aria-labelledby="fa-label">
          <button aria-pressed={!overlay} onClick={() => onOverlay(false)} data-testid="arrows-one" title="Drives or passes: one arrow layer at a time">One</button>
          <button aria-pressed={overlay} onClick={() => onOverlay(true)} data-testid="arrows-overlay" title="Drives and passes drawn together">Overlay</button>
        </div>
      </div>
    </div>
  )
}

/** The game and play-type filters (they narrow every event layer and the possession log). */
export function LayerFilters({ filters, onFilters, games }: Pick<Props, 'filters' | 'onFilters' | 'games'>) {
  const setGame = (g: number | null) => onFilters({ ...filters, game: g })
  const setPlay = (p: PlayFilter) => onFilters({ ...filters, play: p })
  return (
    <div className="filters" data-testid="filters">
      <div className="frow"><div className="ctl-label" id="fg-label">Game</div>
        <div className="seg" role="group" aria-labelledby="fg-label">
          <button aria-pressed={filters.game === null} onClick={() => setGame(null)} data-testid="filter-game-both">Both</button>
          {games.map((g) => <button key={g.id} aria-pressed={filters.game === g.id} onClick={() => setGame(g.id)} data-testid={`filter-game-${g.id}`} title={g.label}>{g.label.split(' ').slice(0, 2).join(' ')}</button>)}
        </div>
      </div>
      <div className="frow"><div className="ctl-label" id="fp-label">Play</div>
        <div className="seg" role="group" aria-labelledby="fp-label">
          <button aria-pressed={filters.play === 'all'} onClick={() => setPlay('all')} data-testid="filter-play-all">All</button>
          <button aria-pressed={filters.play === 'half'} onClick={() => setPlay('half')} data-testid="filter-play-half" title="Half-court plays only" aria-label="Half-court">Half</button>
          <button aria-pressed={filters.play === 'trans'} onClick={() => setPlay('trans')} data-testid="filter-play-trans" title="Transition plays only">Transition</button>
        </div>
      </div>
    </div>
  )
}

const hiddenLines = (v: LayerView): string[] => v.hidden.map((h) => `${h.n} ${HIDDEN_WORDS[h.key] ?? h.key}`)
const ZONE_SHORT: Record<string, string> = { restricted_area: 'Restricted area', paint_non_ra: 'Paint (not RA)', mid_range: 'Mid-range', corner_3: 'Corner three', above_break_3: 'Above-break three' }

function KeyBox({ id, title, children }: { id: string; title: string; children: ReactNode }) {
  return <li data-testid={`key-${id}`}><span className="kb"><b>{title}</b>{children}</span></li>
}

type KeyProps = Pick<Props, 'doc' | 'names' | 'active' | 'views' | 'zones' | 'playerName' | 'onFocus'>
export function LayerKeys({ doc, names, active, views, zones, playerName, onFocus }: KeyProps) {
  const out: ReactNode[] = []
  const f = (layer: EventLayer, cls: string) => ({ focus: { layer, cls }, onFocus })
  if (active.has('shots') && views.shots) {
    const v = views.shots
    const notes = v.items.map((i) => shotNote(doc, i.ev as Shot, names))
    const assisted = notes.filter((n) => n.assisted).length, noPass = notes.filter((n) => n.noPassRecorded).length
    const made = v.items.filter((i) => i.ev.made).length, threes = v.items.filter((i) => i.ev.three).length
    out.push(
      <KeyBox key="shots" id="shots" title="Shots">
        <small data-testid="key-shots-text">{v.total === 0 ? '0 tracked shots in these games.' : `${v.drawn} of ${v.total} shots drawn.`}</small>
        <span className="lgs">
          <Lg sym={<Sym cls="ev shot made"><circle className="sym" r="0.55" /></Sym>} word="made" n={made} {...f('shots', 'made')} />
          <Lg sym={<Sym cls="ev shot miss"><circle className="sym" r="0.55" /></Sym>} word="missed" n={v.drawn - made} {...f('shots', 'miss')} />
          <Lg sym={<Sym cls="ev shot made three"><path className="sym" d="M0 -0.78L0.72 0.5L-0.72 0.5Z" /></Sym>} word="three" n={threes} {...f('shots', 'three')} />
          <Lg sym={<Sym cls="ev shot made assisted"><circle className="ring" r="0.95" /><circle className="sym" r="0.55" /></Sym>} word="assisted" n={assisted} {...f('shots', 'assisted')} />
        </span>
        {noPass > 0 && <small data-testid="key-shots-nopass">{noPass} assisted {noPass === 1 ? 'shot has' : 'shots have'} no pass recorded.</small>}
        {hiddenLines(v).map((t) => <small key={t} data-testid="key-shots-hidden">{t}.</small>)}
      </KeyBox>,
    )
  }
  if (active.has('zones')) {
    out.push(
      <KeyBox key="zones" id="zones" title="Season zones">
        {!zones ? <small data-testid="key-zones-text">No season row.</small> : (
          <>
            <small data-testid="key-zones-text">{zones.attempts.x} made of {zones.attempts.n} season attempts{playerName ? '' : ` (${zones.players} players)`}; darker = more attempts.</small>
            <ul className="zlist" data-testid="zone-list">
              {zones.zones.map((z) => <li key={z.zone} data-testid={`zone-line-${z.zone}`} title={ZONE_WORDS[z.zone]}><span>{ZONE_SHORT[z.zone] ?? ZONE_WORDS[z.zone]}</span><b>{z.x}/{z.n}</b></li>)}
            </ul>
            <small data-testid="key-zones-other">{zones.otherAttempts} attempts outside these zones (deep, backcourt, other) are not shaded. Season totals: the filters do not apply.</small>
          </>
        )}
      </KeyBox>,
    )
  }
  if (active.has('drives') && views.drives) {
    const v = views.drives
    const by = new Map<string, number>()
    for (const i of v.items) by.set(i.ev.endClass ?? 'other', (by.get(i.ev.endClass ?? 'other') ?? 0) + 1)
    out.push(
      <KeyBox key="drives" id="drives" title="Drives">
        <small data-testid="key-drives-text">{v.total === 0 ? '0 tracked drives in these games.' : `${v.drawn} of ${v.total} drives drawn; dot = start, colour = how it ended.`}</small>
        <span className="lgs">
          {DRIVE_END_ORDER.filter((c) => by.has(c)).map((c) => <Lg key={c} sym={<Arrow cls={`drive c-${c}`} />} word={DRIVE_END_WORDS[c].replace(/ \(.*\)/, '')} n={by.get(c)} {...f('drives', c)} />)}
        </span>
        {hiddenLines(v).map((t) => <small key={t}>{t}.</small>)}
      </KeyBox>,
    )
  }
  if (active.has('passes') && views.passes) {
    const v = views.passes
    const assists = v.items.filter((i) => i.ev.assist).length, chances = v.items.filter((i) => !i.ev.assist && i.ev.assistOpp).length
    out.push(
      <KeyBox key="passes" id="passes" title="Passes">
        <small data-testid="key-passes-text">{v.total === 0 ? '0 tracked passes in these games.' : `${v.drawn} of ${v.total} passes drawn, passer to the receiver's tracked spot.`}</small>
        <span className="lgs">
          <Lg sym={<Arrow cls="pass plain" />} word="pass" n={v.drawn - assists - chances} {...f('passes', 'plain')} />
          <Lg sym={<Arrow cls="pass assist" />} word="assist" n={assists} {...f('passes', 'assist')} />
          <Lg sym={<Arrow cls="pass chance" />} word="assist chance" n={chances} {...f('passes', 'chance')} />
        </span>
        {hiddenLines(v).map((t) => <small key={t} data-testid="key-passes-hidden">{t}.</small>)}
        <small data-testid="key-passes-self">{v.selfPasses} self-passes (split touches, not passes) not counted or drawn.</small>
      </KeyBox>,
    )
  }
  if (active.has('picks') && views.picks) {
    const v = views.picks
    const count = (role: string, cover: string) => v.items.filter((i) => (i.role ?? 'handler') === role && ((role === 'handler' ? i.ev.handlerCover : i.ev.screenerCover) ?? 'none') === cover).length
    const asH = v.items.filter((i) => (i.role ?? 'handler') === 'handler').length
    out.push(
      <KeyBox key="picks" id="picks" title="Picks">
        <small data-testid="key-picks-text">{v.total === 0 ? '0 tracked picks in these games.' : `${v.drawn} of ${v.total} picks drawn${playerName ? `: ${asH} as handler (circle), ${v.drawn - asH} as screener (diamond)` : ', each once, by the handler\'s coverage'}. The spot is between the two players.`}</small>
        {asH > 0 && <span className="lgs"><span className="lg-head">Ball handler faced</span>
          {HANDLER_COVERS.filter((c) => count('handler', c) > 0).map((c) => <Lg key={c} sym={<Sym cls={`ev pick handler cv-${c}`}><circle className="sym" r="0.62" /></Sym>} word={prettify(c)} n={count('handler', c)} {...f('picks', `handler:${c}`)} />)}
        </span>}
        {playerName && v.drawn > asH && (
          <span className="lgs"><span className="lg-head">Screener's defender</span>
            {SCREENER_COVERS.filter((c) => count('screener', c) > 0).map((c) => <Lg key={c} sym={<Sym cls={`ev pick screener cv-${c}`}><path className="sym" d="M0 -0.85L0.85 0L0 0.85L-0.85 0Z" /></Sym>} word={c === 'none' ? 'not tagged' : prettify(c)} n={count('screener', c)} {...f('picks', `screener:${c}`)} />)}
          </span>
        )}
        {hiddenLines(v).map((t) => <small key={t}>{t}.</small>)}
      </KeyBox>,
    )
  }
  if (!out.length) return null
  return <ul className="keys layer-keys" data-testid="layer-keys">{out}</ul>
}
