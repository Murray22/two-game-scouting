// The replay's court: the full court (or the attacking half) drawn in screen pixels from tracking, ten players, the ball and its trail.
// A filled dot was seen on screen; a dashed, faint one is an estimated position. The highlighted player has a navy ring. The ball is drawn
// dashed because its position is predicted, not detected (a solid one is a frame where the camera saw it).
// Ported from the GameVibe site's basketball explorer (site/src/basketball/explorer/ReplayStage.tsx and CourtLines.tsx), the author's own
// code, reused under this repository's MIT licence. Changes: plain CSS classes instead of Tailwind tokens, possessions normalised to
// attack the left basket, team colours by team (the page's team is the deep blue), the highlighted player instead of event participants.
import { useLayoutEffect, useMemo, useRef, useState } from 'react'
import { DASHED, FULL_ENDS, HALF, HOOP_X, KEY_FILL, SOLID, WIDTH } from './court'
import { surname } from './model'
import { PAD, chooseView, normalise, placeLabels, project, scaleFor, stageSize, type Dot, type View } from './replay'
import type { ReplayApi } from './useReplay'
import type { Side } from './track'

function CourtLines({ view, s }: { view: View; s: number }) {
  return (
    <g transform={`translate(${-view.x0 * s} ${(WIDTH / 2 + PAD) * s}) scale(${s})`}>
      <rect x={-HALF} y={-WIDTH / 2} width={2 * HALF} height={WIDTH} className="rp-floor" />
      {FULL_ENDS.map((e, i) => (
        <g key={i} transform={e.transform}>
          <path d={KEY_FILL} className="rp-key" />
          {SOLID.map((d, j) => <path key={j} d={d} className="rp-line" vectorEffect="non-scaling-stroke" />)}
          {DASHED.map((d, j) => <path key={'d' + j} d={d} className="rp-line rp-dash" vectorEffect="non-scaling-stroke" />)}
        </g>
      ))}
      <path d={`M0 ${-WIDTH / 2}V${WIDTH / 2}`} className="rp-line" vectorEffect="non-scaling-stroke" />
      <circle cx="0" cy="0" r="5.91" className="rp-line" vectorEffect="non-scaling-stroke" />
      <rect x={-HALF} y={-WIDTH / 2} width={2 * HALF} height={WIDTH} className="rp-line" vectorEffect="non-scaling-stroke" />
    </g>
  )
}

export interface StageProps {
  api: ReplayApi; myTeam: Side; highlight: number | null; maxHeight: number; names: boolean; zoom: 'half' | 'full' | null
  onView: (half: boolean) => void; overlay: string
}

export function ReplayStage({ api, myTeam, highlight, maxHeight, names, zoom, onView, overlay }: StageProps) {
  const boxRef = useRef<HTMLDivElement>(null)
  const [avail, setAvail] = useState(600)
  const [tip, setTip] = useState<number | null>(null)
  useLayoutEffect(() => {
    const el = boxRef.current; if (!el) return
    const read = () => setAvail(el.clientWidth || 300)
    read()
    const ro = new ResizeObserver(read); ro.observe(el)
    return () => ro.disconnect()
  }, [])
  const view = chooseView(avail, api.oneHalf, zoom)
  useLayoutEffect(() => { onView(view.half) }, [view.half]) // eslint-disable-line react-hooks/exhaustive-deps
  const { w, h } = stageSize(view, avail, maxHeight)
  const s = scaleFor(view, w)
  const fr = api.frame, clip = api.clip, game = api.game
  const left = clip ? clip.poss.leftHoop : true
  const r = Math.max(5, 1.9 * s), fs = Math.max(12, Math.min(14, r * 0.95))
  const norm = (x: number, y: number): [number, number] => { const [nx, ny] = normalise(x, y, left); return project(view, w, nx, ny) }

  const dots: Dot[] = useMemo(() => (fr && game ? fr.players.flatMap((p) => {
    const q = norm(p.x, p.y)
    return [{ x: q[0], y: q[1], r, label: game.players[String(p.id)]?.name ?? `player ${p.id}`, id: p.id, inv: p.id === highlight, stub: false }]
  }) : []), [fr, view, w, r, game, left, highlight]) // eslint-disable-line react-hooks/exhaustive-deps
  const measure = useMemo(() => { const c = typeof document !== 'undefined' ? document.createElement('canvas').getContext('2d') : null; if (c) c.font = '600 12px DM Sans, sans-serif'; return (t: string) => (c ? c.measureText(t).width : t.length * 6.5) }, [])
  const labels = useMemo(() => placeLabels(dots, names, w, h, (id) => surname(game?.players[String(id)]?.name ?? `player ${id}`), measure), [dots, names, w, h, game, measure])

  const trail: [number, number][] = []
  if (fr && api.loaded && clip) for (let i = 8; i >= 0; i--) { const tf = api.loaded.tracks.frameAt(clip.poss.period, api.cur - i * 3); if (tf && !tf.gap && tf.ball) trail.push(norm(tf.ball.x, tf.ball.y)) }
  const bq = fr && fr.ball ? norm(fr.ball.x, fr.ball.y) : null
  const hoops = [{ k: 'off', x: -HOOP_X }, { k: 'def', x: HOOP_X }].map((hp) => ({ k: hp.k, q: project(view, w, hp.x, 0) }))
  const tipDot = tip !== null ? dots.find((d) => d.id === tip) : null

  return (
    <div ref={boxRef} className="rp-box" data-testid="replay-box">
      <div className="rp-stage" style={{ width: Math.round(w) }} data-testid="replay-stage">
        <svg width={Math.round(w)} height={h} viewBox={`0 0 ${Math.round(w)} ${h}`} role="img" data-testid="replay-svg"
          aria-label="Replay of the possession: players and ball from tracking. The ball position is predicted, not detected."
          data-view-half={view.half ? '1' : '0'} data-frame={api.cur.toFixed(2)} data-index={api.index} data-load={api.load}>
          <CourtLines view={view} s={s} />
          {hoops.map((hp) => <circle key={hp.k} cx={hp.q[0]} cy={hp.q[1]} r={2.1 * s} fill="none" strokeWidth={Math.max(2, 0.5 * s)} className={`rp-hoop ${hp.k}`} />)}
          {fr && trail.length > 1 && trail.slice(1).map((q, k) => <line key={k} x1={trail[k][0]} y1={trail[k][1]} x2={q[0]} y2={q[1]} strokeWidth="2" strokeLinecap="round" opacity={0.15 + 0.5 * (k + 1) / trail.length} className="rp-trail" />)}
          {fr && game && fr.players.map((p) => {
            const q = norm(p.x, p.y)
            const mine = p.team === myTeam, pl = game.players[String(p.id)]
            const cls = mine ? 'mine' : 'theirs'
            return (
              <g key={p.id} data-testid="replay-dot" data-player-id={p.id} data-mine={mine ? '1' : '0'} data-detected={p.detected ? '1' : '0'} data-highlight={p.id === highlight ? '1' : '0'}
                onPointerEnter={() => setTip(p.id)} onPointerLeave={() => setTip(null)} onClick={() => setTip(p.id)}>
                {p.id === highlight && <circle cx={q[0]} cy={q[1]} r={r + 3} fill="none" strokeWidth="2.4" className="rp-ring" data-testid="replay-ring" />}
                {p.detected
                  ? <circle cx={q[0]} cy={q[1]} r={r} strokeWidth="1.5" className={`rp-dot seen ${cls}`} />
                  : <circle cx={q[0]} cy={q[1]} r={r} strokeWidth="2" strokeDasharray="4 3" className={`rp-dot est ${cls}`} />}
                {pl && r >= 8 && <text x={q[0]} y={q[1] + 0.5} textAnchor="middle" dominantBaseline="central" fontSize={fs} className={`rp-num ${p.detected ? cls : 'est'}`}>{pl.jersey}</text>}
              </g>
            )
          })}
          {labels.map((l) => <text key={l.id} x={l.cx} y={l.cy} textAnchor="middle" dominantBaseline="central" fontSize="12" className="rp-name">{l.text}</text>)}
          {fr && bq && fr.ball && <circle cx={bq[0]} cy={bq[1]} r={Math.max(3.5, (0.75 + fr.ball.z / 16) * s)} strokeWidth="1.6" className={`rp-ball${fr.ball.seen ? ' seen' : ''}`} data-testid="replay-ball" data-seen={fr.ball.seen ? '1' : '0'} />}
        </svg>
        {overlay && <div role="status" data-testid="replay-overlay" className="rp-overlay">{overlay}</div>}
        {tipDot && <div role="presentation" className="rp-tip" style={{ left: Math.min(w - 130, Math.max(4, tipDot.x - 50)), top: tipDot.y - tipDot.r - 30 < 2 ? tipDot.y + tipDot.r + 6 : tipDot.y - tipDot.r - 30 }}>{tipDot.label}</div>}
      </div>
    </div>
  )
}
