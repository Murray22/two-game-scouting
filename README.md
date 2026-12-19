# Two games of tracking, a season of numbers

I built a scouting report a club could make on an opponent from what it would have: two games of
SkillCorner tracking and the season totals for every player. Every card number built from tracked plays opens those
plays.

Behind it is one measured answer: how much of a player's season tendency one or two tracked games recover, and how far
to pull that number toward the league average. It depends on the tendency. For three-point share and drives off a
pick, a game or two carries real information. For which way a player drives and how his drives end, it is close to
noise. A player's own number gets half the weight at about 31 to 39 tracked drives (roughly 20 to 110, checked
afterwards); the most anyone has in two games is 27.

I wanted to build a scouting report that was as transparent about what we don't know as it was about what we do.

## The report

![Figure 1](figures/fig_scouting_report.png)

*Figure 1. Dreamland, offence: Isaiah Wong's "Drives to the left" opened, the 11 left drives drawn and listed, each
opening its replay. His card pulls his 11 of 18 (61%) toward the league's 52%, to 55%.*

A rule written before the study ran chose Dreamland: the most player-tendency pairs where a player's own number counts at
least as much as the league's (34; Zaragoza 30, Breogán 25).

Each player sits at his most common spot in set half-court play. Hollow markers have fewer than 20 tracked
possessions. A player's card shows season numbers first, the two games beside them. Every tracked rate is blended and
marked, with its count and raw rate beside it. Season numbers have no plays to open. Why show the two games at all? A scout
watches plays, and the season is the answer key for how far two games speak for a player; each row says whether the
blend leans on his games or the league (a rule set afterwards).

Layers add shots, season shot zones, drives, passes and picks; every drawn play opens its
replay. The defence tab places defenders the same way.

## The study

I wrote the test down before any result was seen (`TWO_GAME_RECOVERY_SCOPE.md`, written 2026-11-18): all 10 games, every
player, six tendencies. Most players are in one tracked game (182 of 208); none in more than two. The target is each
player's rate in his untracked season games: observed behaviour, itself noisy, not his true tendency. Three estimates compete: his raw tracked rate; the league average, from
players in none of the 10 games; and a blend (empirical Bayes) whose strength m is fitted on those untracked players.

![Figure 2](figures/fig_scouting_recovery.png)

*Figure 2. Left: how far each estimate misses a player's other season games (95% intervals). Right: m, the tracked
actions at which a player's own number gets half the weight. Below the dashed line is post hoc.*

Over 826 player-tendency pairs from 200 players, the blend beat the better of the raw number and the league average
by 0.0068 in squared error, averaged over six tendencies (95% CI 0.0039 to 0.0087). A separate AI agent, given only the spec, re-derived and
matched every number.

- **Three-point share:** the blend has 52% of the better baseline's error. His own number counts as much as the
  league's after about 4 shots.
- **Drive off a pick:** 64% of the error, and about 4 drives.
- **Drive direction and endings:** the raw number misses by 28 to 35 percentage points, the league average by 9 to
  10; the blend barely beats the league average (94 to 98% of its error).

**My spec had a flaw.** My tracked count for the pick-and-roll handler rate took every pick; SkillCorner's data
notes say the season file counts direct picks only.
I found it after the run, because the blend did worse than the league average there (130% of its error). The
registered result keeps all picks, which would pull the headline toward zero. Checked afterwards with direct picks, the blend
is best (66% of the better baseline's error, here the raw number's); the page shows that version, labelled.

## What it means

For a two-game card: show the counts, blend drive tendencies hard, and trust shooting mix and pick drives after a few
actions. The blend is a small package (MIT): `two-game-blend` refits it for any league from season totals and tracked
counts.

## What I'm not claiming

- Drive direction, drive endings and the defence tab's pick coverage are SkillCorner model outputs, and the season files are the same
  vendor's. Agreement between them isn't independent evidence about the court.
- The league average and m come from players in no tracked game, who may differ from tracked players in minutes and
  role.
- The interval resamples players, not games; leaving each game out, the gain stays 0.0061 to 0.0077.
- The gain sits in players with few tracked actions. Checked afterwards: on the 318 pairs with 10 or more the interval
  spans zero, but 186 are the flawed pick tendency; with direct picks the gain is 0.0028 (0.0011 to 0.0044).
- The defence tab is two games only: no season data, no study.
- My tracked counts kept fouled misses and indirect picks, which the season files leave out; 4 pairs with tracked
  above season were dropped. Dropping fouled misses afterwards barely moves three-point share (50% of the error, not 52%).

## Reproduce

Needs git, network, Python 3, Node 22 and Playwright's Chromium.

```
python3 -m venv .venv && source .venv/bin/activate
pip install -e '.[test]'
bash reproduce.sh
cd explorer && npm run dev
two-game-blend season.csv tracked.csv  # your league: two CSVs of player, x, n
```

On a clean clone (Python 3.14): about 10 minutes, 234 Python and 119 JavaScript tests pass, outputs byte-identical.

## Credits

The court drawing, page style and replay are reused from my GameVibe explorer, credited in each file. Data: only the SkillCorner dataset provided for this event.
