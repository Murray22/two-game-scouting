# TWO_GAME_RECOVERY: how much of a player's season tendency do two tracked games recover?

Pre-registered 2026-11-18 by the orchestrator, before any analysis code exists. Part of the scouting entry
(`SCOUTING_SCOPE.md`). The spec below is frozen. Results go in a dated "Result" section; a flaw found after the run goes
in a "Spec flaw" note before any alternative is computed, and any alternative is labelled post hoc.

## Why
A scouting report built from a few tracked games shows small-sample numbers. The report needs a rule for when to show
a player's tracked number, the league average, or a blend. This test sets that rule from data and says how much it helps.

## Disclosure of what has already been seen (orchestrator probes, 2026-11-18)
- Counts only, no rates compared across sources: per player, tracked counts against season totals for handler picks,
  drives, drive direction and field-goal attempts. Every player with tracked actions is in the season files. Tracked >
  season for 3 of 124 pick handlers (one: 14 tracked against 8 season, game 188630; season row shows 3 games), 1 of 191
  shooters, 0 of 138 drivers. Season files cover about 293 of 327 games, so a tracked game may be missing from a player's
  season total.
- Label vocabularies: drive `endType` and `category` values match the season files' `end_type_*` / `category_*` names;
  season `end_type_*_count` sums to `total_drives` for every row; left + right equals `total_drives` for 99.0% of rows.
- Not seen: any agreement, error or correlation between tracked and season rates, in any form.

## Data
- Tracked: `data/raw/source/data/matches/*/_dynamic_events.json`, all 10 games. Player IDs mapped to canonical IDs with
  `player_id_aliases.csv` everywhere (both sources).
- Season: `aggregates/acb_{shots,drives,picks}aggregates_20252026.csv`. Players traded mid-season have several rows
  (team rows and "total" rows); use the "total" row when one exists, else the single team row. Record how many players
  this affects.

## Metrics (six; each is x successes out of n trials per player)
| Id | Tendency | Tracked x / n | Season x / n |
|---|---|---|---|
| T1 | Three-point share of attempts | shots with `three` / shots (`shooterId`) | `three_attempts` / `attempts` |
| T2 | Drives to the left | `direction == 'left'` / drives with direction left or right | `direction_left_count` / (`direction_left_count` + `direction_right_count`) |
| T3 | Drive ends in a kick-out | `endType == 'kickout'` / drives | `end_type_kickout_count` / `total_drives` |
| T4 | Drive ends in a shot at the rim | `endType == 'shotNearBasket'` / drives | `end_type_shot_near_basket_count` / `total_drives` |
| T5 | Drive comes off a pick | `category == 'pick'` / drives | `category_pick_count` / `total_drives` |
| T6 | Pick-and-roll handler rate | picks as `ballhandlerId` / offensive possessions with the player in `offPlayerIds` | `handler_total_picks` / `possessions_played` (picks file) |

T6 is a rate per possession and may exceed 1; it uses the same formulas.

## Target and subtraction
- Target for player p and metric T: the "other games" rate, (season x - tracked x) / (season n - tracked n).
- A player-metric pair is **consistent** if season x >= tracked x and season n >= tracked n. Only consistent pairs with
  tracked n >= 1 and other-games n >= 20 enter the primary sample. Report the sample chain per metric: pairs with any
  tracked trial, inconsistent (dropped), other-games n < 20 (dropped), kept.
- If T6's denominators are inconsistent for more than 20% of players with tracked possessions, T6 is dropped from the
  primary and reported separately (the season `possessions_played` may count something other than offensive
  possessions). This is decided by that count alone, before any rate is compared.

## Estimators (for each kept pair)
- **R (raw):** tracked x / tracked n.
- **L (league):** the league average of T, computed from season totals of players who appear in **no** tracked game
  (sum x / sum n over those players). Not leave-one-out over tracked players, so no target data leaks in.
- **S (shrunk):** (tracked x + m_T * L_T) / (tracked n + m_T). m_T is the beta-binomial prior strength, fitted by method
  of moments on the season totals of players in no tracked game with season n >= 20:
  m_T = L(1-L) / V_between - 1, where V_between = variance of their season rates minus the mean of r(1-r)/n.
  If V_between <= 0, m_T = 1000 (the league average dominates). Report every m_T.

## Primary
- Loss per pair: squared error against the target. Per metric, the mean loss over kept pairs for R, L and S.
- **Primary estimate:** D = mean over metrics of [MSE(S) - min(MSE(R), MSE(L))], each metric weighted equally (T6 out
  if dropped by the rule above). Negative D = shrinking beats both the raw two-game number and the league average.
- **Inference:** player bootstrap, 2,000 resamples, seed 20261118: resample players with replacement, keeping all of a
  player's pairs together, recompute D (the min is taken inside each resample). 95% percentile CI. MDE = 2.8 x bootstrap SE.
- Detected: CI excludes 0. Not detected: CI spans 0 (give the MDE).

## Secondaries (descriptive, no inference claims beyond their CIs)
1. Per metric: MSE of R, L and S, with player-bootstrap CIs, and how often S beats R and L.
2. **Crossover:** per metric, the tracked n at which R's expected error equals L's, from m_T (the n where the raw estimate's
   weight n / (n + m_T) passes 0.5 is n = m_T). Report m_T as "actions needed before a two-game number is worth as much as
   the league average".
3. **Sensitivity (no subtraction):** repeat the primary with the full season rate as target and all pairs with season
   n >= 20 (inconsistent pairs kept). The gap between the two D values bounds how much the inclusion question moves the
   result.
4. Game-level check: recompute D leaving out one game at a time (10 values); report min and max.

## Team choice for the report (Steve: "let the study decide")
For each of Breogán (1322), Zaragoza (1331) and Dreamland (1328), count player-metric cells with tracked n >= m_T,
over that team's players in its two tracked games and the metrics in the primary. Most cells wins. Tie: Dreamland.
Report the three counts.

## Stop rules
- If fewer than 100 kept pairs in total, or fewer than 2 metrics with 20+ kept pairs: stop and report the sample chain.
- If any fact above is wrong (a label value, a column, the alias file's shape): stop and report it.
- No causal language. This is about estimating tendencies, nothing more.

## Outputs
`scripts/two_game_recovery.py` (writes stdout to `reports/two_game_recovery_output.txt`), `reports/two_game_recovery.md`
(Resolutions first, sample chain, primary with CI and MDE, secondaries, team choice, caveats), `figures/fig_recovery.png`
(per metric: MSE of R, L and S, with CIs), and `outputs/two_game_recovery_m.json` (m_T and L_T per metric, used by the
report page). Tests in `tests/test_two_game_recovery.py`, including a synthetic case where shrinking must win and one
where the raw estimate must win.

## Spec flaw (orchestrator, 2026-11-18, after the run 5bfb769 and blind verification 3c887f8/6833128)

T6's tracked numerator counts every row of `picks`; the season `handler_total_picks` matches **direct** picks only.
Pooled over players in both sources: season 0.0971 handler picks per possession played; tracked 0.1877 with all picks,
0.1017 with `direct == True`, 0.0952 with direct and not `handoffPick`. Possessions agree (35.2 tracked vs 35.6 season
per player-game), so the denominator is fine. Found because T6's S was worse than L (130% of the best naive baseline,
blind skeptic check 1). The pre-registered primary stands as run (T6 included; dropping it makes D more negative).
Any T6 recomputed with direct picks is **post hoc** and reported beside the primary, never in place of it.
