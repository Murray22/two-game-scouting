// The replay dialog: one whole possession played back from tracking, with the selected player highlighted. A modal on the page (Escape closes,
// focus returns to where it was). Controls follow the GameVibe explorer's replay card (site/src/basketball/explorer/ReplayCard.tsx, the
// author's own code, reused under this repository's MIT licence): play/pause, frame steps, a scrubber over the live frames with dead-ball
// and event ticks, speed, Names, zoom between the attacking half and the full court.
import { useEffect, useMemo, useRef, useState } from 'react'
import { clockText, periodText, type Mark, type ReplayTarget } from './layers'
import { cameraText, shotClockText, tickPositions } from './replay'
import { ReplayStage } from './ReplayStage'
import { useReplay } from './useReplay'
import type { Side } from './track'

export const BALL_WORDS = 'Ball position is predicted, not detected.'

interface Props { target: ReplayTarget; replayPath: string; teamId: number; marks: Mark[]; onClose: () => void }

export function ReplayDialog({ target, replayPath, teamId, marks, onClose }: Props) {
  const api = useReplay(target, replayPath)
  const [names, setNames] = useState(false)
  const [zoom, setZoom] = useState<'half' | 'full' | null>(null)
  const [half, setHalf] = useState(false)
  const closeRef = useRef<HTMLButtonElement>(null)
  useEffect(() => {
    const was = document.activeElement as HTMLElement | null
    closeRef.current?.focus()
    return () => { was?.focus?.() }
  }, [])
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') { e.preventDefault(); onClose() }
      else if (e.key === ' ' && (e.target as HTMLElement | null)?.tagName !== 'BUTTON' && (e.target as HTMLElement | null)?.tagName !== 'INPUT') { e.preventDefault(); api.toggle() }
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  })
  const game = api.game, clip = api.clip
  const myTeam: Side = game ? (game.home.id === teamId ? 'H' : 'A') : 'H'
  const me = game ? (myTeam === 'H' ? game.home : game.away) : null, other = game ? (myTeam === 'H' ? game.away : game.home) : null
  const offName = game && clip ? (clip.poss.offTeamId === game.home.id ? game.home.name : game.away.name) : ''
  const highlight = target.player !== null ? Number(target.player) : null
  const hlName = highlight !== null && game ? game.players[String(highlight)]?.name ?? null : null
  const overlay = api.load === 'loading' ? 'Loading tracking' : api.load === 'noposs' ? 'No possession for this event' : api.load === 'none' ? 'No tracking for this possession'
    : api.load === 'error' ? `Tracking could not be loaded: ${api.error}` : api.hold ? (api.hold.kind === 'sub' ? 'Substitution' : 'Dead ball') : api.frame && api.frame.gap ? 'Dead ball, no tracking for these frames' : ''
  const frame = api.frame
  const status = api.load === 'ready' && frame && clip
    ? [`${periodText(clip.poss.period)} ${clockText(frame.clock)}`, shotClockText(frame.shotClock, frame.clock), api.saw === null ? '' : cameraText(api.saw)].filter(Boolean).join(' · ')
    : `${periodText(1)}`
  const ticks = useMemo(() => (clip ? tickPositions(clip, marks) : null), [clip, marks])
  const maxH = Math.max(110, (typeof window !== 'undefined' ? window.innerHeight : 800) * 0.9 - 300)
  const atEvent = clip && api.load === 'ready' ? marks.some((m) => Math.abs(api.cur - m.frame) <= 8) : false

  return (
    <div className="modal-back" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose() }} data-testid="replay-backdrop">
      <div className="modal card" role="dialog" aria-modal="true" aria-label={target.title} data-testid="replay-dialog">
        <header className="modal-head">
          <div>
            <h2 data-testid="replay-head">{target.title}</h2>
            <p className="sub-line" data-testid="replay-sub">{target.sub}</p>
            {target.noFrames && <p className="sub-line warn" data-testid="replay-noframes">The tracking has no frames inside this chance, so the whole possession plays.</p>}
          </div>
          <button ref={closeRef} className="close" onClick={onClose} data-testid="replay-close" aria-label="Close replay">Close</button>
        </header>
        <p className="rp-key-line" data-testid="replay-key">
          {me && <span><i className="sw mine" aria-hidden="true" />{me.name}</span>}
          {other && <span><i className="sw theirs" aria-hidden="true" />{other.name}</span>}
          {hlName && <span><i className="sw ring" aria-hidden="true" />{hlName}</span>}
          {offName && <span className="muted-inline">{offName} have the ball</span>}
        </p>
        <ReplayStage api={api} myTeam={myTeam} highlight={highlight} maxHeight={maxH} names={names} zoom={zoom} onView={setHalf} overlay={overlay} />
        <div className="rp-controls" role="toolbar" aria-label="Replay controls" data-testid="replay-controls">
          <div className="rp-readout" data-testid="replay-readout">
            <span data-testid="replay-status">{status}</span>
            {atEvent && <span className="tag" data-testid="replay-at">event</span>}
          </div>
          <div className="rp-row">
            <button className="rp-play" onClick={api.toggle} disabled={api.load !== 'ready'} data-testid="replay-play" aria-label={api.playing ? 'Pause' : api.atEnd ? 'Replay' : 'Play'}>
              {api.playing ? 'Pause' : api.atEnd ? 'Replay' : 'Play'}
            </button>
            <div className="rp-scrub">
              {ticks && (
                <div className="rp-ticks" aria-hidden="true">
                  {ticks.dead.map((p, i) => <span key={'d' + i} className="tk dead" style={{ left: `${p * 100}%` }} title="Dead ball" />)}
                  {ticks.events.map((t) => <span key={t.id} className="tk ev" data-testid="replay-tick" style={{ left: `${t.p * 100}%` }} title={marks.find((m) => m.id === t.id)?.label} />)}
                </div>
              )}
              <input type="range" min={0} max={Math.max(1, (clip?.live.length ?? 2) - 1)} step={1} value={api.index} className="rp-range" aria-label="Replay position, live play only"
                data-testid="replay-range" aria-valuetext={status} disabled={api.load !== 'ready'} onChange={(e) => api.seekIndex(Number(e.target.value))} />
            </div>
          </div>
          <div className="rp-row rp-tools">
            <div className="seg" role="group" aria-label="Step">
              <button aria-label="Step back one frame" title="One frame back" onClick={() => api.stepFrames(-1)} disabled={api.load !== 'ready'} data-testid="replay-back">{'\u25C0'} Frame</button>
              <button aria-label="Step forward one frame" title="One frame forward" onClick={() => api.stepFrames(1)} disabled={api.load !== 'ready'} data-testid="replay-fwd">Frame {'\u25B6'}</button>
              <button onClick={api.toStart} disabled={api.load !== 'ready'} data-testid="replay-start">Start of possession</button>
            </div>
            <div className="seg" role="group" aria-label="Speed">
              {[0.5, 1, 2].map((sp) => <button key={sp} aria-pressed={api.speed === sp} onClick={() => api.setSpeed(sp)} data-testid={`replay-speed-${sp}`}>{sp}x</button>)}
            </div>
            <div className="seg rp-view" role="group" aria-label="View">
              <button aria-pressed={names} onClick={() => setNames((v) => !v)} data-testid="replay-names">Names</button>
              <button onClick={() => setZoom(half ? 'full' : 'half')} data-testid="replay-zoom">{half ? 'Full court' : 'Attacking half'}</button>
            </div>
          </div>
        </div>
        <div className="rp-notes">
          <p className="note" data-testid="replay-ball-note" title={game?.ballNote}>
            <b>{BALL_WORDS}</b> A solid ball marks a frame where the camera saw it.
          </p>
          <p className="note">Filled dot: seen on screen. Dashed, faint dot: position estimated. Ring: the selected player. The attacked basket is on the left in every possession; the rings mark the baskets.{' '}
            Tracking is drawn at {game ? (game.fps).toFixed(1) : ''} frames a second and played smoothly.
          </p>
        </div>
      </div>
    </div>
  )
}
