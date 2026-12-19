# Scouting scope: a two-game court report, and how far two games go (draft 2026-11-18)

Candidate replacement for the basketball entry (`candidates/combined/`, whose closeout result was null). Target:
built, verified and README-drafted within 48 hours, so Steve can record the video Friday 11-20 or the week after.
Deadline 2026-12-18. Judged on relevance, methodology, originality, communication and open-source potential (20% each).

## The entry in one paragraph

A scouting report for one ACB team, built from what a club would actually have: two games of SkillCorner tracking and
the season-long player totals. Offence and defence on one court. Each player sits at their usual spot in the half court;
click a player to open their profile. Behind it, one measured answer: **how much of a player's season tendency do two
tracked games recover, and how much should a two-game number be pulled toward the league average before it's shown?**
That answer decides every number the report displays, so the tool and the study are the same piece of work.

## Data facts (measured 2026-11-18, every number from the provided set only)

| | Breogán | Zaragoza | Dreamland Gran Canaria |
|---|---|---|---|
| Tracked games | 2 (both vs Zaragoza) | 2 (both vs Breogán) | 2 (two different opponents) |
| Offensive possessions | 159 | 160 | 145 |
| Usable half-court chances | 148 | 151 | 154 |
| Picks run / defended | 156 / 134 | 134 / 156 | 147 / 139 |
| Drives | 65 | 63 | 78 |
| Players with season totals | 15 (median 31 games) | 20 (median 15) | 17 (median 20) |
| Handlers with 50+ season picks | 5 | 5 | 7 |

- Season files: picks (684 columns, including results against each coverage: over, under, switch, blitz, ice...),
  shots (catch-and-shoot vs off the dribble, contested), drives (direction, how they end, what started them).
  Up to 34 games per player. They are player-level offence only, so the defensive side of the report is two games.
- Event labels (pick coverage, drive category, closeouts, matchups) are SkillCorner model outputs. That is what a
  scouting report should use; the study says so and never treats them as independent of the tracking.
- Known: the ball is never directly detected (predicted, about 1.8 ft error); event x is not attack-normalised
  (existing loaders in `src/basketball_shot_trace/` handle both).

## What gets built

1. **Report data** (`scripts/scouting.py`, deterministic, one command): for the chosen team, per player:
   usual half-court spot (median tracked position during their team's usable half-court chances, by court zone);
   two-game action counts; season profile. Defence: coverage mix on picks defended, switch rate from matchups,
   closeout distances, who guards whom. Every number carries its count.
2. **The study** (`scripts/two_game_recovery.py`), run on **every player in all 10 games**, not just the chosen team:
   - For each player and tendency metric (pick-and-roll frequency and outcomes, drive direction, drive endings,
     catch-and-shoot share), compare three estimates of the player's rate in the *other* season games (season total
     minus the tracked games): the raw tracked-game rate, the league average (the naive baseline), and the tracked rate
     pulled toward the league average (empirical Bayes).
   - Headline: the error of the pulled estimate against the best naive baseline, with a game-clustered interval,
     plus how many tracked actions a tendency needs before the raw number beats the league average.
   - Pre-registered before it's run (`SCOUTING_PREREG.md`), blind re-derived, like the earlier tests.
3. **The page** (static, in the repo): a half court with zones; offence and defence tabs; click a player for the
   profile card (season numbers first, two-game numbers beside them, shrunk numbers where the study says to). The court
   comes from the GameVibe basketball explorer, credited as the football entry credits `Pitch.tsx`.
4. **Two exhibits for the README:** the court report screenshot, and the recovery curve (error vs tracked actions).
5. README draft (≤ 1,000 words) and a 3-minute script covering what / why / how / implications and open-source use,
   both for Steve to rewrite in his own words.

## Gates (each ships with the test that proves it can fail)

- G1: tracked-game counts never exceed the season total for the same player and metric (else the subtraction is wrong).
- G2: the report's numbers regenerate byte-identically from one command on a clean clone.
- G3: every displayed number has its count; any number under the study's minimum is shown shrunk and marked.
- G4: the study's headline is re-derived blind by a fresh agent before it's cited.
- G5: no data outside the provided set (competition rule).

## Timeline (agent hours, Steve's time only where named)

- Hours 0-4: Steve's decisions below; pre-registration frozen; G1 feasibility check on all 10 games.
- Hours 4-20: report data + study + tests, in parallel; blind re-derivation.
- Hours 20-36: page; exhibits; README and script drafts.
- Hours 36-48: fresh-eyes review against the five criteria; clean-clone run.
- Steve: the README in his own words, and the video recording.

## Decisions (Steve, 2026-11-18)

1. **Team: let the study decide.** Run the two-game study on all 10 games first, then pick the team (Dreamland,
   Breogán or Zaragoza) whose report the study supports best. The choice rule is written into the pre-registration.
2. **This replaces the combined entry** as the submission. The combined work stays in the repo as earlier analysis.

## Page decisions (Steve, 2026-11-18)

1. Offence spots: a labelled marker at each player's median half-court spot plus a faint patch showing their spread.
2. Possessions: set half-court only (usable, non-transition chances).
3. No lineup filter in the cup version; per player only (lineups listed as future work).
4. Defence tab: defenders placed at their usual half-court spot in the same style, click for pick coverage and matchup jobs.
- Update (2026-11-18, visual pass 34d02c1/0a2de0e/d3f64a4): the marker moved from the median spot to the **most common
  spot** (peak of a smoothed position map), matching Steve's original "most common location"; medians collapsed toward
  the middle. The spread patch shows only for the hovered or selected player (where he spends half his time). Hollow =
  fewer than 20 tracked possessions. Zones: straight dividers fitted to SkillCorner's labels plus a 31.5 ft deep arc
  (Steve's choice), 99.0% agreement.
