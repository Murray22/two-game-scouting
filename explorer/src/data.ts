// Data shapes and loading. The browser only displays what scripts/scouting_export.py wrote into public/data/;
// nothing here (or anywhere in src/) holds a number from the study.

export interface XN { x: number; n: number }
export type Counts = Record<string, number>

export interface Spot {
  frames: number
  detected_frames: number
  zones: Record<string, XN>
  median_x?: number; median_y?: number
  p25_x?: number; p75_x?: number; p25_y?: number; p75_y?: number
  cov_xx?: number; cov_xy?: number; cov_yy?: number
  peak_x?: number; peak_y?: number           // most common spot: peak of the smoothed density (scripts/scouting.py)
  peak_share?: XN                            // frames within meta.spot_peak.radius_ft of the peak / frames
  core_region?: number[][][]                 // polygons of [x, y] feet: the densest half of his frames
}

export const T_KEYS = ['T1', 'T2', 'T3', 'T4', 'T5', 'T6', 'T6_direct'] as const
export type TKey = (typeof T_KEYS)[number]

export interface CoverageResult extends Counts { n: number }

export interface Season {
  present: boolean
  games_played?: Record<string, number>
  metrics?: Partial<Record<TKey, XN>>
  drives?: { direction: { left: XN; right: XN }; end_type: Record<string, XN>; category: Record<string, XN>; total: number; [k: string]: unknown }
  shots?: { catch_and_shoot: XN; catch_and_shoot_attempt_mix: XN; off_dribble: XN; off_dribble_attempt_mix: XN; field_goals: XN; [k: string]: unknown }
  picks?: { handler: { picks: number; vs_coverage: Record<string, CoverageResult> } }
}

export interface OffencePlayer {
  name: string
  possessions: { offense: number; defense: number }
  tracked: Record<TKey, XN>
  tracked_games: number[]
  usual_spot: Spot
  season: Season
  actions: {
    drives: { n: number; by_endType: Counts; by_category: Counts; by_direction: Counts }
    picks_as_handler: { n: number; by_bhrDefType: Counts }
    isolations: { n: number; by_outcome: Counts }
    shots: { field_goals: XN; catch_and_shoot: XN; not_catch_and_shoot: XN }
  }
}

export interface Closeouts { n: number; start_distance?: Dist; touch_distance?: Dist; end_distance?: Dist }
export interface Dist { n: number; mean?: number; median?: number }

export interface Scouting {
  meta: {
    team_id: number; team_name: string; tracked_game_ids: number[]
    offensive_possessions: number; defensive_possessions: number; usable_halfcourt_chances: number
    games: { game_id: number; date: string; home: boolean; opponent_name: string; offensive_possessions: number; usable_halfcourt_chances: number }[]
    spot_peak: { bin_ft: number; sigma_ft: number; radius_ft: number; core_mass: XN }
  }
  offense: { players: Record<string, OffencePlayer> }
  defense: {
    players: Record<string, { possessions: number; spot: Spot }>
    picks_defended: {
      n: number
      by_coverage: Counts
      by_defender: Record<string, { n?: number; as_ball_defender: { n: number; by_bhrDefType: Counts }; as_screener_defender: { n: number; by_scrDefType: Counts } }>
      pick_label_switch: XN
    }
    matchups: { pairs: Record<string, { possessions: number; frames: number }>; by_defender_switch_pairs: Record<string, XN>; switch_pairs: XN; defender_changes: XN }
    closeouts: { by_defender: Record<string, Closeouts>; team: Closeouts }
    opponent_shots_allowed: { three: XN; all: XN }
    scope_note: string
  }
  definitions: Record<string, unknown>
}

export interface Manifest {
  featured: number
  teams: { id: number; name: string; short: string; cells: number }[]
  team_choice_rule: string
  t6_direct: { m: number; L: number; note: string }
  metrics_in_primary: string[]
  /** POST HOC bootstrap interval on each m_T (scripts/scouting_export.py, from reports/two_game_m_intervals_and_fouled_output.txt). */
  m_intervals: { by: Record<string, MInterval>; source: string; note: string }
}
export interface MInterval { m: number; lo: number; hi: number }
export const M_INTERVAL_KEYS = ['T1', 'T2', 'T3', 'T4', 'T5', 'T6'] as const

/** Problems with the manifest's m intervals: one missing, one not holding its m, or one whose m is not the study's m_T at one
 *  decimal (it would belong to another fit). Empty when they are sound; loadShared stops on any. */
export function intervalProblems(manifest: Manifest, md: MDoc): string[] {
  const out: string[] = []
  const by = manifest?.m_intervals?.by
  if (!by) return ['manifest.json has no m_intervals (rerun scripts/scouting_export.py)']
  for (const k of M_INTERVAL_KEYS) {
    const c = by[k]
    if (!c || ![c.m, c.lo, c.hi].every((v) => typeof v === 'number' && Number.isFinite(v))) { out.push(`${k}: no m interval`); continue }
    if (!(c.lo <= c.m && c.m <= c.hi)) out.push(`${k}: interval ${c.lo} to ${c.hi} does not hold m ${c.m}`)
    if (Math.abs(Math.round(md.m[k] * 10) / 10 - c.m) > 1e-9) out.push(`${k}: interval m ${c.m} is not the study's m_T ${md.m[k]}`)
  }
  return out
}
export interface MDoc { m: Record<string, number>; L: Record<string, number> }
export interface Zones {
  path: string; labels: { region: string; sx: number; sy: number }[]; source: string
  geometry: Record<string, number>; agreement: XN
}
export interface OutcomeCodes { source: string; codes: Record<string, string> }

export type Fetcher = (path: string) => Promise<unknown>

export const browserFetcher: Fetcher = async (path) => {
  const r = await fetch(`data/${path}`)
  if (!r.ok) throw new Error(`HTTP ${r.status} for data/${path}`)
  return r.json()
}

export interface ChanceCodes { source: string; startType: Record<string, string>; outcome: Record<string, string> }
export interface Shared { manifest: Manifest; m: MDoc; names: Record<string, string>; zones: Zones; outcomes: OutcomeCodes; chanceCodes: ChanceCodes }

export async function loadShared(get: Fetcher = browserFetcher): Promise<Shared> {
  const [manifest, m, names, zones, outcomes, chanceCodes] = await Promise.all([
    get('manifest.json'), get('two_game_recovery_m.json'), get('names.json'), get('zones.json'), get('outcome_codes.json'), get('chance_codes.json'),
  ]) as [Manifest, MDoc, Record<string, string>, Zones, OutcomeCodes, ChanceCodes]
  if (!manifest?.teams?.length) throw new Error('manifest.json has no teams')
  for (const k of ['T1', 'T2', 'T3', 'T4', 'T5', 'T6']) {
    if (typeof m?.m?.[k] !== 'number' || typeof m?.L?.[k] !== 'number') throw new Error(`two_game_recovery_m.json lacks m or L for ${k}`)
  }
  const ci = intervalProblems(manifest, m)
  if (ci.length) throw new Error(`manifest.json m intervals: ${ci.join('; ')}`)
  if (!outcomes?.codes || !Object.keys(outcomes.codes).length) throw new Error('outcome_codes.json has no codes')
  if (!chanceCodes?.startType || !chanceCodes?.outcome) throw new Error('chance_codes.json has no startType or outcome codes (rerun the export)')
  return { manifest, m, names, zones, outcomes, chanceCodes }
}

export async function loadTeam(id: number, get: Fetcher = browserFetcher): Promise<Scouting> {
  const doc = await get(`scouting_${id}.json`) as Scouting
  if (doc?.meta?.team_id !== id) throw new Error(`scouting_${id}.json is for team ${doc?.meta?.team_id}`)
  const first = Object.values(doc.offense?.players ?? {})[0]
  if (!first || !first.tracked?.T6_direct) throw new Error(`scouting_${id}.json has no T6_direct (rerun scripts/scouting.py and the export)`)
  if (!doc.meta.spot_peak) throw new Error(`scouting_${id}.json has no most-common-spot fields (rerun scripts/scouting.py and the export)`)
  return doc
}
