// The plays behind a clicked number, in the profile column: what the number is, how many plays it opens (and, when it is a share, how many exceptions),
// the plays as a list (each row opens its replay), and one click to the exceptions (design rules 1 and 2). A blended value keeps its mark and says the
// plays are the raw tracked ones (rule 3). Nothing is counted here: every figure comes from the evidence object (evidence.ts).
import type { ReactNode } from 'react'
import { clockText, periodText } from './layers'
import type { EvRow, Evidence } from './evidence'

const word = (n: number, one: string, many: string): string => `${n} ${n === 1 ? one : many}`

interface Props {
  ev: Evidence; view: 'items' | 'exceptions'; onView: (v: 'items' | 'exceptions') => void; onClose: () => void
  onOpen: (r: EvRow) => void; openId: string | null
  gameLabel: (game: number) => string
  shown: string                              // the number as the card prints it ("11/18")
  blend?: { headline: string; mark: ReactNode } | null   // the card's blended headline, kept visible beside the raw count
}

export function EvidencePanel({ ev, view, onView, onClose, onOpen, openId, gameLabel, shown, blend }: Props) {
  const rows = view === 'items' ? ev.items : ev.exceptions
  const noLoc = rows.filter((r) => !r.located && r.kind !== 'poss' && r.kind !== 'pair').length
  const placed = rows.length - noLoc
  const hasExceptions = ev.exceptions.length > 0
  return (
    <section className="card evp" data-testid="evidence" data-ref={ev.key} data-view={view} aria-label={`Plays behind ${ev.title}`}>
      <header className="evp-head">
        <div>
          <h2 data-testid="evidence-title">{ev.title}</h2>
          <p className="evp-num" data-testid="evidence-shown">The card says <b>{shown}</b>: {word(ev.items.length, 'play', 'plays')} fit{ev.items.length === 1 ? 's' : ''}
            {ev.exceptions.length > 0 && <>, {word(ev.exceptions.length, 'exception', 'exceptions')} ({ev.exceptionsWord})</>}</p>
        </div>
        <button className="close" onClick={onClose} aria-label="Close the plays" data-testid="evidence-close">Close</button>
      </header>
      {blend && <p className="evp-blend" data-testid="evidence-blend">{blend.mark} Shown on the card as <b>{blend.headline}</b>, blended toward the league average. These are the raw tracked plays: {shown}.</p>}
      {ev.note && <p className="evp-note" data-testid="evidence-note">{ev.note}</p>}
      {(hasExceptions || view === 'exceptions') && (
        <div className="seg evp-tabs" role="group" aria-label="Which plays">
          <button aria-pressed={view === 'items'} onClick={() => onView('items')} data-testid="evidence-view-items">The {ev.items.length} that fit</button>
          <button aria-pressed={view === 'exceptions'} onClick={() => onView('exceptions')} data-testid="evidence-view-exceptions">The {ev.exceptions.length} exceptions</button>
        </div>
      )}
      <p className="evp-num" data-testid="evidence-count">
        {view === 'items' ? word(rows.length, 'play', 'plays') : word(rows.length, 'exception', 'exceptions')} listed
        {rows.length > 0 && (ev.family === null ? '; not placed on the court, each opens in the replay.' : noLoc > 0 ? `; ${placed} drawn on the court, ${noLoc} not drawn: no location in the data.` : `; all ${placed} drawn on the court.`)}
      </p>
      {rows.length === 0 ? <p className="evp-empty" data-testid="evidence-empty">{view === 'items' ? '0 plays: none fits.' : 'No exceptions.'}</p> : (
        <ol className="evp-list" data-testid="evidence-list">
          {rows.map((r) => (
            <li key={`${r.kind}-${r.id}`}>
              <button className={`evp-row${openId === r.id ? ' on' : ''}`} onClick={() => onOpen(r)} data-testid="evidence-row" data-id={r.id} data-kind={r.kind} data-located={r.located ? '1' : '0'}>
                <b>{periodText(r.period)} {clockText(r.clock)}</b><span>{r.text}</span>
                <small>{gameLabel(r.game)}</small>
                {!r.located && r.kind !== 'poss' && r.kind !== 'pair' && <span className="tag" data-testid="evidence-nodraw">not drawn: no location in the data</span>}
              </button>
            </li>
          ))}
        </ol>
      )}
    </section>
  )
}
