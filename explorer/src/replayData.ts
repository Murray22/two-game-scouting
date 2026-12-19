// Lazy loading of one game's replay export (public/data/replay/<game>/game.json, then track_p<N>.json for each period the first time a
// possession of that period is opened). Nothing is fetched until a replay opens.
import type { Fetcher } from './data'
import { browserFetcher } from './data'
import type { ReplayGame } from './replay'
import { Tracks, type PackedPeriod } from './track'

export interface Loaded { game: ReplayGame; tracks: Tracks }
const games = new Map<string, Promise<Loaded>>()
const periods = new Map<string, Promise<void>>()

export function loadReplayGame(path: string, get: Fetcher = browserFetcher): Promise<Loaded> {
  let p = games.get(path)
  if (!p) {
    p = get(path).then((g) => {
      const game = g as ReplayGame
      if (!game?.possessions?.length || !game.lineups?.length) throw new Error(`${path} has no possessions or lineups`)
      return { game, tracks: new Tracks(game.lineups) }
    })
    p.catch(() => games.delete(path))
    games.set(path, p)
  }
  return p
}

export function loadReplayPeriod(path: string, loaded: Loaded, period: number, get: Fetcher = browserFetcher): Promise<void> {
  if (loaded.tracks.ready(period)) return Promise.resolve()
  const dir = path.replace(/game\.json$/, '')
  const key = `${dir}${period}`
  let p = periods.get(key)
  if (!p) {
    p = get(`${dir}track_p${period}.json`).then((t) => {
      const pk = t as PackedPeriod
      if (typeof pk?.b64 !== 'string' || !pk.n) throw new Error(`${dir}track_p${period}.json is not a packed period`)
      loaded.tracks.register(period, pk)
    })
    p.catch(() => periods.delete(key))
    periods.set(key, p)
  }
  return p
}
