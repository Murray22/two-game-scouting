import type { MDoc, Manifest, OffencePlayer, Scouting, Spot } from './data'
import {
  coverageRows, defenderModel, fmtFt, fmtInt, isolationModel, offenceSections, outcomeWords, peakLine, prettify, seasonGames, teamCoverageMix, usualZone,
  type Row, type SeasonCell, type TrackedCell,
} from './model'
import { countText } from './model'
import { MATCHUPS_SHOWN } from './cardLinks'
import { refKey, type LinkRef } from './evidence'
import { useState } from 'react'

/** How a card asks for the plays behind a number: which number is open now, and the click that opens one. */
export interface Linking { openKey: string | null; onOpen: (ref: LinkRef) => void }

/** A number that opens its plays. The text inside is the number as printed; the button says what it opens. */
function Num({ link, k, label, children, className }: { link: Linking; k: LinkRef; label: string; children: React.ReactNode; className?: string }) {
  const key = refKey(k)
  return (
    <button type="button" className={`num${className ? ` ${className}` : ''}`} aria-pressed={link.openKey === key} aria-label={label} title="Show the plays behind this number" data-testid={`link-${key}`} data-ref={key}
      onClick={() => link.onOpen(k)}>
      {children}
    </button>
  )
}
const SEASON_NOTE = 'season total: no tracked plays'
/** A season number: there are no tracked plays behind it (up to 34 games, the tracked ones are two), and the page says so where the number is. */
function SeasonNum({ id, shown, onShow, children }: { id: string; shown: string | null; onShow: (id: string | null) => void; children: React.ReactNode }) {
  return (
    <>
      <button type="button" className="num season" aria-pressed={shown === id} aria-label={`Season number: ${SEASON_NOTE}`} data-testid={`season-link-${id}`} onClick={() => onShow(shown === id ? null : id)}>{children}</button>
      {shown === id && <small className="noplay" data-testid="season-note" role="status">{SEASON_NOTE}</small>}
    </>
  )
}

export function Mark({ id, tip, inButton }: { id: string; tip: string; inButton?: boolean }) {
  return (
    <span className="mark" tabIndex={inButton ? undefined : 0} role="img" aria-label={tip} data-tip={tip} data-testid={`mark-${id}`}>
      <svg viewBox="0 0 12 12" width="11" height="11" aria-hidden="true">
        <circle cx="6" cy="6" r="4.6" fill="none" stroke="currentColor" strokeWidth="1.3" />
        <path d="M6 1.4a4.6 4.6 0 0 1 0 9.2z" fill="currentColor" />
      </svg>
    </span>
  )
}

function SeasonTd({ id, c, shown, onShow }: { id: string; c: SeasonCell | null; shown: string | null; onShow: (id: string | null) => void }) {
  if (!c) return <td data-testid={`season-${id}`} className="na">no season row</td>
  return (
    <td data-testid={`season-${id}`}>
      <SeasonNum id={id} shown={shown} onShow={onShow}>
        {c.rate !== null && <span className="rate" data-role="rate">{c.rate}</span>}
        <span className="count" data-role="count">{c.count}</span>
      </SeasonNum>
    </td>
  )
}

/** The verdict on two lines when it has a second clause ("Leans on the league:" / "his games carry 31%"), so its width stays
 *  that of the numbers above it and the card's columns do not move; the text content is unchanged. */
function VerdictText({ text }: { text: string }) {
  const k = text.indexOf(': his ')
  if (k < 0) return <>{text}</>
  return <>{text.slice(0, k + 1)}{' '}<span className="vrest">{text.slice(k + 2)}</span></>
}

function TrackedTd({ id, c, link, k, what }: { id: string; c: TrackedCell; link: Linking; k: LinkRef; what: string }) {
  return (
    <td data-testid={`tracked-${id}`} className={c.blended ? 'blended' : c.zero ? 'none' : ''}>
      {c.zero
        ? <span className="zero" data-role="zero">0 tracked</span>
        : <Num link={link} k={k} label={`Show the plays behind ${what}, ${c.count}${c.blended ? ', a blended value: the plays are the raw tracked ones' : ''}`}>
          {c.headline !== null && <span className="rate" data-role="headline">{c.headline}</span>}
          {c.blended && c.tip && <Mark id={id} tip={c.tip} inButton />}
          <span className="count" data-role="count">{c.count}</span>
          {c.raw !== undefined && <span className="rawrate" data-role="raw">raw {c.raw}</span>}
        </Num>}
      {c.verdict && (
        <span className={`verdict ${c.verdict.band}`} tabIndex={0} role="note" aria-label={`${c.verdict.text}. ${c.verdict.tip}`} data-tip={c.verdict.tip}
          data-testid={`verdict-${id}`} data-band={c.verdict.band}><VerdictText text={c.verdict.text} /></span>
      )}
    </td>
  )
}

function RowTr({ r, link, shown, onShow }: { r: Row; link: Linking; shown: string | null; onShow: (id: string | null) => void }) {
  return (
    <tr data-testid={`row-${r.id}`}>
      <th scope="row">
        {r.label}
        {r.note && <small>{r.note}</small>}
        {r.flag && <small className="warn" data-testid={`flag-${r.id}`}>{r.flag}</small>}
      </th>
      <SeasonTd id={r.id} c={r.season} shown={shown} onShow={onShow} />
      <TrackedTd id={r.id} c={r.tracked} link={link} k={r.link} what={r.label.toLowerCase()} />
    </tr>
  )
}

const pickRate = (c: SeasonCell | null, id: string, shown: string | null, onShow: (id: string | null) => void) => c && (
  <SeasonNum id={id} shown={shown} onShow={onShow}>
    {c.rate !== null && <span className="rate" data-role="rate">{c.rate}</span>}
    <span className="count" data-role="count">{c.count}</span>
  </SeasonNum>
)

interface CardProps { name: string; onClose: () => void; children: React.ReactNode; sub: React.ReactNode }
function CardShell({ name, onClose, children, sub }: CardProps) {
  return (
    <section className="card" data-testid="card" aria-label={`${name} profile`}>
      <header className="card-head">
        <div>
          <h2 data-testid="card-name">{name}</h2>
          <p className="sub">{sub}</p>
        </div>
        <button className="close" onClick={onClose} aria-label="Close profile" data-testid="card-close">Close</button>
      </header>
      {children}
    </section>
  )
}

function SpotLines({ spot, radius }: { spot: Spot; radius: number }) {
  const zone = usualZone(spot)
  const peak = peakLine(spot, radius)
  return (
    <>
      {peak && <span className="zone" data-testid="most-common">Most common spot: {peak.text} <span className="count">({peak.count})</span></span>}
      {zone && <span className="zone" data-testid="usual-zone">Usual zone: {zone.region} <span className="count">({zone.count} frames)</span></span>}
    </>
  )
}

export function OffenceCard({ id, doc, md, manifest, outcomes, onClose, link }: { id: string; doc: Scouting; md: MDoc; manifest: Manifest; outcomes: Record<string, string>; onClose: () => void; link: Linking }) {
  const [shown, onShow] = useState<string | null>(null)
  const p: OffencePlayer = doc.offense.players[id]
  const sections = offenceSections(p, md, manifest)
  const cov = coverageRows(p)
  const sg = seasonGames(p)
  const iso = isolationModel(p)
  const words = outcomeWords(iso.outcomes.map(([k]) => k), outcomes)
  return (
    <CardShell name={p.name} onClose={onClose} sub={
      <>
        <span data-testid="season-games">Season games: {sg.text}</span>
        <span data-testid="tracked-poss">{p.possessions.offense > 0
          ? <Num link={link} k={{ k: 'offposs' }} label={`Show the ${p.possessions.offense} offensive possessions`}><span data-role="count">{p.possessions.offense}</span></Num>
          : <span data-role="count">{p.possessions.offense}</span>} tracked offensive possessions</span>
        <SpotLines spot={p.usual_spot} radius={doc.meta.spot_peak.radius_ft} />
      </>
    }>
      <table className="grid">
        <thead>
          <tr><th scope="col" /><th scope="col">Season <small className="colnote">totals</small></th><th scope="col">Two tracked games <small className="colnote">click a number for its plays</small></th></tr>
        </thead>
        {sections.map((s) => (
          <tbody key={s.id} data-testid={`section-${s.id}`}>
            <tr className="section"><th colSpan={3}>{s.title}</th></tr>
            {s.rows.map((r) => <RowTr key={r.id} r={r} link={link} shown={shown} onShow={onShow} />)}
          </tbody>
        ))}
      </table>
      <h3 className="mini">Pick-and-roll results against each coverage</h3>
      {cov.length === 0 ? <p className="muted">No picks as ball handler against a labelled coverage.</p> : (
        <table className="grid cov" data-testid="coverage-table">
          <thead>
            <tr><th scope="col">Coverage</th><th scope="col">Season picks</th><th scope="col">Shot taken</th><th scope="col">Pass</th><th scope="col">Turnover</th><th scope="col">Tracked picks</th></tr>
          </thead>
          <tbody>
            {cov.map((c) => (
              <tr key={c.id} data-testid={`cov-${c.id}`}>
                <th scope="row">{c.coverage}</th>
                <td data-testid={`cov-${c.id}-picks`}>{c.season
                  ? <SeasonNum id={`cov-${c.id}-picks`} shown={shown} onShow={onShow}><span className="count" data-role="count">{c.season.n}</span></SeasonNum> : <span className="na">none</span>}</td>
                <td data-testid={`cov-${c.id}-shot`}>{pickRate(c.shot, `cov-${c.id}-shot`, shown, onShow)}</td>
                <td data-testid={`cov-${c.id}-pass`}>{pickRate(c.pass, `cov-${c.id}-pass`, shown, onShow)}</td>
                <td data-testid={`cov-${c.id}-turnover`}>{pickRate(c.turnover, `cov-${c.id}-turnover`, shown, onShow)}</td>
                <td data-testid={`cov-${c.id}-tracked`}>{c.tracked > 0
                  ? <Num link={link} k={c.link} label={`Show the ${c.tracked} picks as ball handler against ${prettify(c.coverage)}`}><span className="count" data-role="count">{c.tracked}</span></Num>
                  : <span className="count" data-role="count">{c.tracked}</span>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <h3 className="mini">Isolations <small>two tracked games, counts only</small></h3>
      {iso.n === 0 ? <p className="muted" data-testid="iso-none">0 tracked isolations.</p> : (
        <>
          <p className="iso" data-testid="iso-n"><Num link={link} k={{ k: 'iso' }} label={`Show the ${iso.n} isolations`}><b data-role="count">{iso.n}</b></Num> isolations; outcomes recorded (an isolation can have several):</p>
          <ul className="chips list" data-testid="iso-outcomes">
            {iso.outcomes.map(([k, v]) => (
              <li key={k} data-testid={`iso-outcome-${k}`} title={outcomes[k] ?? 'SkillCorner outcome code'}>
                <Num link={link} k={{ k: 'iso', outcome: k }} label={`Show the ${v} isolations with outcome ${k}`}><span>{k}</span><b data-role="count">{v}</b></Num>
              </li>
            ))}
          </ul>
          <dl className="codes" data-testid="iso-codes" aria-label="Outcome codes in SkillCorner's words">
            {words.map(([k, w]) => <div key={k} data-testid={`iso-code-${k}`}><dt>{k}</dt><dd>{w ?? 'SkillCorner outcome code'}</dd></div>)}
          </dl>
        </>
      )}
      <p className="foot">
        Event labels are SkillCorner model outputs. The tracked pick count includes picks the model marks indirect; the handler rate row counts direct picks only, as the season file does.
      </p>
    </CardShell>
  )
}

export function DefenderCard({ id, doc, names, onClose, link }: { id: string; doc: Scouting; names: Record<string, string>; onClose: () => void; link: Linking }) {
  const p = doc.offense.players[id]
  const d = defenderModel(doc, id)
  const co = d.closeouts
  const nm = (oid: string) => names[oid] ?? `player ${oid}`
  const dist = (label: string, v: { n: number; median?: number } | undefined, key: string, stat: 'start' | 'touch' | 'end') => (
    <tr data-testid={`closeout-${key}`}><th scope="row">{label}</th>
      <td>{v && v.n > 0
        ? <Num link={link} k={{ k: 'closeouts', stat }} label={`Show the ${v.n} closeouts behind this median`}><span className="rate" data-role="rate">{fmtFt(v.median)}</span><span className="count" data-role="count">n {v.n}</span></Num>
        : <><span className="rate" data-role="rate">{fmtFt(v?.median)}</span><span className="count" data-role="count">n {v?.n ?? 0}</span></>}</td></tr>
  )
  const list = (items: [string, number][], key: string, kind: 'dball' | 'dscr') => items.length === 0 ? <p className="muted">None recorded.</p> : (
    <ul className="chips list" data-testid={key}>
      {items.map(([k, v]) => (
        <li key={k} data-testid={`${key}-${k}`}>
          <Num link={link} k={{ k: kind, cover: k }} label={`Show the ${v} picks with coverage ${k}`}><span>{k}</span><b data-role="count">{v}</b></Num>
        </li>
      ))}
    </ul>
  )
  const total = (n: number, kind: 'dball' | 'dscr', testid: string) => n > 0
    ? <Num link={link} k={{ k: kind }} label={`Show all ${n} picks`} className="n"><span className="n" data-testid={testid} data-role="count">{n}</span></Num>
    : <span className="n" data-testid={testid} data-role="count">{n}</span>
  return (
    <CardShell name={p.name} onClose={onClose} sub={
      <>
        <span data-testid="def-poss">{d.possessions > 0
          ? <Num link={link} k={{ k: 'defposs' }} label={`Show the ${d.possessions} defensive possessions`}><span data-role="count">{d.possessions}</span></Num>
          : <span data-role="count">{d.possessions}</span>} tracked defensive possessions</span>
        <SpotLines spot={doc.defense.players[id].spot} radius={doc.meta.spot_peak.radius_ft} />
      </>
    }>
      <p className="scope" data-testid="def-scope">Two tracked games; season data covers offence only.</p>
      <h3 className="mini">Pick coverages used</h3>
      <div className="two">
        <div><h4>Guarding the ball handler {total(d.ballCoverages.n, 'dball', 'ball-n')}</h4>{list(d.ballCoverages.items, 'ball-cov', 'dball')}</div>
        <div><h4>Guarding the screener {total(d.screenerCoverages.n, 'dscr', 'scr-n')}</h4>{list(d.screenerCoverages.items, 'scr-cov', 'dscr')}</div>
      </div>
      <h3 className="mini">Who he guarded</h3>
      {d.matchups.length === 0 ? <p className="muted">No matchups recorded.</p> : (
        <ul className="match" data-testid="matchups">
          {d.matchups.slice(0, MATCHUPS_SHOWN).map((m) => (
            <li key={m.id} data-testid={`matchup-${m.id}`}><span>{nm(m.id)}</span>
              <Num link={link} k={{ k: 'match', opp: m.id }} label={`Show the ${m.possessions} possessions guarding ${nm(m.id)}`}><b data-role="count">{m.possessions}</b></Num><small>possessions</small></li>
          ))}
        </ul>
      )}
      {d.matchups.length > MATCHUPS_SHOWN && <p className="muted">Top {MATCHUPS_SHOWN} of {d.matchups.length} matched players.</p>}
      <h3 className="mini">Switches and closeouts</h3>
      <table className="grid small">
        <tbody>
          <tr data-testid="switch-pairs"><th scope="row">Switch pairs<small>matched pairs with two or more defenders</small></th>
            <td>{d.switchPairs && d.switchPairs.n > 0
              ? <Num link={link} k={{ k: 'switch' }} label={`Show the ${d.switchPairs.x} switch pairs of ${d.switchPairs.n}`}>
                {d.switchPairs.rate !== null && <span className="rate" data-role="rate">{d.switchPairs.rate}</span>}<span className="count" data-role="count">{d.switchPairs.count}</span></Num>
              : d.switchPairs ? <span className="count" data-role="count">{d.switchPairs.count}</span> : <span className="na">none</span>}</td></tr>
          <tr data-testid="closeouts-n"><th scope="row">Closeouts</th><td>{co.n > 0
            ? <Num link={link} k={{ k: 'closeouts' }} label={`Show the ${co.n} closeouts`}><span className="count" data-role="count">{co.n}</span></Num>
            : <span className="count" data-role="count">{co.n}</span>}</td></tr>
          {dist('Starts from (median)', co.start_distance, 'start', 'start')}
          {dist('Touch distance (median)', co.touch_distance, 'touch', 'touch')}
          {dist('Ends at (median)', co.end_distance, 'end', 'end')}
        </tbody>
      </table>
    </CardShell>
  )
}

export function TeamPanel({ doc, mode, onPick }: { doc: Scouting; mode: 'off' | 'def'; onPick: (id: string) => void }) {
  const m = doc.meta
  const ids = Object.keys(doc.offense.players)
  const poss = (id: string) => (mode === 'off' ? doc.offense.players[id].possessions.offense : doc.defense.players[id].possessions)
  const shown = ids.filter((i) => poss(i) > 0).sort((a, b) => poss(b) - poss(a) || a.localeCompare(b))
  const sw = doc.defense.matchups.switch_pairs
  return (
    <section className="card team" data-testid="team-panel">
      <h2>{m.team_name}</h2>
      <p className="sub">{mode === 'off' ? 'Click a player on the court for the profile.' : 'Defence tab: two tracked games; season data covers offence only.'}</p>
      <ul className="games">
        {m.games.map((g) => (
          <li key={g.game_id}>
            <b>{g.home ? 'vs' : 'at'} {g.opponent_name}</b>
            <span>{new Date(g.date).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' })}</span>
            <small>{mode === 'off' ? `${g.offensive_possessions} possessions, ${g.usable_halfcourt_chances} usable half-court chances` : `game ${g.game_id}`}</small>
          </li>
        ))}
      </ul>
      {mode === 'def' && (
        <>
          <h3 className="mini">Team coverage mix <small data-testid="cov-total">{doc.defense.picks_defended.n} picks defended</small></h3>
          <ul className="chips list" data-testid="team-coverage">
            {teamCoverageMix(doc).map(([k, v]) => <li key={k} data-testid={`team-cov-${k}`}><span>{k.replace('|', ' / ')}</span><b data-role="count">{v}</b></li>)}
          </ul>
          <table className="grid small"><tbody>
            <tr data-testid="team-switch"><th scope="row">Switch pairs, team<small>matched pairs with two or more defenders</small></th>
              <td><span className="rate" data-role="rate">{Math.round((100 * sw.x) / sw.n)}%</span><span className="count" data-role="count">{countText(sw)}</span></td></tr>
          </tbody></table>
        </>
      )}
      <h3 className="mini">{mode === 'off' ? 'Tracked possessions' : 'Tracked defensive possessions'}</h3>
      <ul className="roster">
        {shown.map((id) => (
          <li key={id}>
            <button onClick={() => onPick(id)} data-testid={`roster-${id}`}>
              <span>{doc.offense.players[id].name}</span><b>{fmtInt(poss(id))}</b>
            </button>
          </li>
        ))}
      </ul>
    </section>
  )
}

export { prettify }
