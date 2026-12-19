// The possession log: one row per chance (a team's offensive possession segment), newest first; for a picked player the chances he was on court
// for, with his own actions in each. Filters: the page's game and play filters, the result, and "where he acted". A row opens the possession's replay.
import { useMemo, useState } from 'react'
import type { ChanceCodes } from './data'
import { clockText, logRows, periodText, targetForChance, type Filters, type LayersDoc, type LogCounts, type ReplayTarget } from './layers'

const word = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`
const actions = (c: LogCounts, own: boolean): string => {
  const bits = [c.shots && word(c.shots, 'shot', 'shots'), c.drives && word(c.drives, 'drive', 'drives'), c.passes && word(c.passes, 'pass', 'passes'),
    c.picks && word(c.picks, 'pick', 'picks'), c.screens && word(c.screens, 'screen', 'screens')].filter(Boolean)
  return bits.length ? bits.join(', ') : (own ? 'no recorded action of his' : 'no shot, drive, pass or pick recorded')
}

interface Props {
  doc: LayersDoc; player: string | null; playerName: string | null; filters: Filters; gameOrder: number[]
  gameLabel: (id: number) => string; codes: ChanceCodes; names: Record<string, string>
  onOpen: (t: ReplayTarget) => void; openChance: string | null
}

export function PossessionLog({ doc, player, playerName, filters, gameOrder, gameLabel, codes, names, onOpen, openChance }: Props) {
  const [result, setResult] = useState<'all' | 'scored' | 'none'>('all')
  const [acted, setActed] = useState(false)
  const rows = useMemo(() => logRows(doc, player, filters, { gameOrder, result, actedOnly: acted }), [doc, player, filters, gameOrder, result, acted])
  const all = useMemo(() => logRows(doc, player, { game: null, play: 'all' }, { gameOrder }).length, [doc, player, gameOrder])
  const ctx = { names, codes }
  return (
    <section className="card log" data-testid="log" aria-label="Possession log">
      <header className="card-head">
        <div>
          <h2>Possession log</h2>
          <p className="sub"><span data-testid="log-count">{rows.length === all ? word(all, 'chance', 'chances') : `${rows.length} of ${all} chances`}</span>
            <span>{playerName ? `${playerName} on court` : doc.meta.team_name}</span><span>newest first</span></p>
        </div>
      </header>
      <div className="log-filters">
        <div className="seg" role="group" aria-label="Result">
          {([['all', 'All'], ['scored', 'Scored'], ['none', 'No points']] as const).map(([k, t]) => <button key={k} aria-pressed={result === k} onClick={() => setResult(k)} data-testid={`log-result-${k}`}>{t}</button>)}
        </div>
        {player !== null && <button className="chip" aria-pressed={acted} onClick={() => setActed((v) => !v)} data-testid="log-acted">Where he acted</button>}
      </div>
      <p className="muted">Each row is one chance. Click it to watch the possession from the tracking. A chance is one stretch of play; an offensive rebound starts a new one inside the same possession.</p>
      {rows.length === 0 ? <p className="muted" data-testid="log-empty">0 chances under these filters.</p> : (
        <ol className="log-list" data-testid="log-list">
          {rows.map((r) => {
            const c = r.chance
            return (
              <li key={c.id}>
                <button className={`log-row${openChance === c.id ? ' on' : ''}`} onClick={() => onOpen(targetForChance(doc, c, player, ctx))} data-testid="log-row" data-chance={c.id} data-poss={c.poss}>
                  <span className="lr-top"><b>{periodText(c.period)} {clockText(c.clock0)}</b><span>{gameLabel(c.game)}</span>
                    {c.transition && <span className="tag">transition</span>}<span className={`pts${c.pts ? ' scored' : ''}`}>{word(c.pts, 'pt', 'pts')}</span></span>
                  <span className="lr-mid">Began: {codes.startType[c.start] ?? c.start}. Ended: {codes.outcome[c.outcome] ?? c.outcome}.</span>
                  <span className="lr-low">{actions(r.counts, player !== null)}{c.frames === 0 ? ' · no tracked frames inside this chance' : ''}</span>
                </button>
              </li>
            )
          })}
        </ol>
      )}
    </section>
  )
}
