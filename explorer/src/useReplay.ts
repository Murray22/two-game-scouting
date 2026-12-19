// The replay's state: load the game and the period's tracking, build the clip for the possession, and play it (a frame clock at 25 fps x speed,
// a pause at each substitution or dead ball). The pure parts are in replay.ts; this is the glue. Ported from the GameVibe site's basketball
// explorer (site/src/basketball/explorer/useReplay.ts), the author's own code, reused under this repository's MIT licence. Changes: opens a
// possession at a frame (no event objects, no banner), loads this build's lazy replay files.
import { useCallback, useEffect, useRef, useState } from 'react'
import type { ReplayTarget } from './layers'
import { buildClip, entryIdx, idxOf, inAttackingHalf, stepPlayback, type Clip, type Hold, type ReplayGame } from './replay'
import { loadReplayGame, loadReplayPeriod, type Loaded } from './replayData'
import type { TrackFrame } from './track'

export type LoadState = 'loading' | 'ready' | 'error' | 'none' | 'noposs'
export const prefersReducedMotion = (): boolean => typeof window !== 'undefined' && !!window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches

export interface ReplayApi {
  load: LoadState; error: string; loaded: Loaded | null; game: ReplayGame | null; clip: Clip | null; cur: number; frame: TrackFrame | null; saw: number | null
  playing: boolean; speed: number; hold: Hold | null; oneHalf: boolean; index: number; atEnd: boolean
  play: () => void; pause: () => void; toggle: () => void; seekIndex: (i: number) => void; stepFrames: (d: number) => void; toStart: () => void
  setSpeed: (s: number) => void
}

export function useReplay(target: ReplayTarget, replayPath: string): ReplayApi {
  const [load, setLoad] = useState<LoadState>('loading')
  const [error, setError] = useState('')
  const [loaded, setLoaded] = useState<Loaded | null>(null)
  const [clip, setClip] = useState<Clip | null>(null)
  const [cur, setCur] = useState(target.frame)
  const [playing, setPlaying] = useState(false)
  const [speed, setSpeedState] = useState(1)
  const [hold, setHold] = useState<Hold | null>(null)
  const [oneHalf, setOneHalf] = useState(false)
  const clipRef = useRef<Clip | null>(null)
  const raf = useRef(0)
  const run = useRef({ cur: target.frame, hold: null as Hold | null, last: 0, speed: 1, playing: false })
  const token = useRef(0)

  const sync = () => { setCur(run.current.cur); setHold(run.current.hold) }
  const stop = useCallback(() => { run.current.playing = false; run.current.hold = null; cancelAnimationFrame(raf.current); raf.current = 0; setPlaying(false); setHold(null) }, [])
  const tick = useCallback((ts: number) => {
    raf.current = 0
    const r = run.current, c = clipRef.current
    if (!r.playing || !c) return
    const res = stepPlayback({ cur: r.cur, hold: r.hold, last: r.last, speed: r.speed }, ts, c)
    r.cur = res.cur; r.hold = res.hold; r.last = res.last
    sync()
    if (res.ended) { r.playing = false; setPlaying(false); return }
    raf.current = requestAnimationFrame(tick)
  }, [])
  const start = useCallback(() => {
    run.current.playing = true; run.current.last = 0; setPlaying(true)
    if (!raf.current) raf.current = requestAnimationFrame(tick)
  }, [tick])
  const seek = useCallback((i: number) => {
    const c = clipRef.current; if (!c) return
    const k = Math.max(0, Math.min(c.live.length - 1, Math.round(i)))
    run.current.hold = null; run.current.cur = c.live[k]; sync()
  }, [])

  useEffect(() => {
    const t = ++token.current
    stop(); clipRef.current = null; setClip(null); setLoaded(null); setError(''); setLoad('loading')
    run.current.cur = target.frame; setCur(target.frame)
    loadReplayGame(replayPath).then(async (ld) => {
      if (t !== token.current) return
      const poss = ld.game.possessions.find((p) => p.id === target.poss)
      if (!poss) { setLoaded(ld); setLoad('noposs'); return }
      await loadReplayPeriod(replayPath, ld, poss.period)
      if (t !== token.current) return
      const c = buildClip(ld.tracks, poss)
      setLoaded(ld)
      if (!c || c.live.length < 2) { setLoad('none'); return }
      clipRef.current = c; setClip(c); setLoad('ready')
      // half-court view only when every player stays in the attacking half for the whole clip (a player crossing the line would vanish from the stage)
      setOneHalf(c.live.every((f) => { const fr = ld.tracks.frameAt(poss.period, f); return !!fr && inAttackingHalf(fr.players.map((p) => ({ x: poss.leftHoop ? p.x : -p.x }))) }))
      seek(entryIdx(c, target.frame, target.lead))
      if (!prefersReducedMotion()) start()
    }).catch((e: Error) => { if (t === token.current) { setError(e.message); setLoad('error') } })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [target.poss, target.frame, target.lead, replayPath])
  useEffect(() => () => { cancelAnimationFrame(raf.current); token.current++ }, [])

  const play = useCallback(() => { const c = clipRef.current; if (!c) return; if (run.current.cur >= c.live[c.live.length - 1]) seek(0); start() }, [seek, start])
  const frame = load === 'ready' && loaded && clip ? loaded.tracks.frameAt(clip.poss.period, hold ? hold.a : cur) : null
  const saw = load === 'ready' && loaded && clip ? loaded.tracks.cameraSaw(clip.poss.period, cur) : null
  return {
    load, error, loaded, game: loaded?.game ?? null, clip, cur, frame, saw, playing, speed, hold, oneHalf, index: clip ? idxOf(clip.live, cur) : 0,
    atEnd: !!clip && cur >= clip.live[clip.live.length - 1],
    play, pause: stop, toggle: () => { if (run.current.playing) stop(); else play() },
    seekIndex: (i) => { stop(); seek(i) },
    stepFrames: (d) => { const c = clipRef.current; if (!c) return; const i = idxOf(c.live, run.current.cur); stop(); seek(i + d) },
    toStart: () => { stop(); seek(0) },
    setSpeed: (s) => { run.current.speed = s; setSpeedState(s) },
  }
}
