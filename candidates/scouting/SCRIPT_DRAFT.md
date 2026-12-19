# Video script, draft in Steve's voice (2026-12-05; revised 2026-12-11)

Drafted from `FACT_SHEET.md` in the voice of Steve's published writing; Steve rewrites it in his own words before
recording. 368 spoken words before your own line (2026-12-11: the writing pass's colon and clarity edits, the documented
direct-picks convention, m as a post hoc range, and a line on why the two games are shown at all, matching the README;
evening: the blind rebuild named as a separate AI agent, paid for by seven one-word trims; the script still fits in 3:00
read at 2.3 words a second with your line at about 20 words: 178.7 s; at 2.5 words a second the cut runs 165.2 s with
the 8 s held for your line). The four required topics, in order. Post hoc numbers are
tagged "post hoc" on screen. **One line is Steve's to write: why this matters to you, in part 2** (about 20 words).

The silent cut in `video/` shows each line as a caption, in this order. `video/RECORDING_KIT.md` has the same lines with
word counts and target seconds, and the one command that re-times the cut to your recording.

Shot list: the Dreamland offence tab, Wong's marker in the right corner, his card, Shots and Season zones on, "Drives
to the left" clicked and its plays on the court, one replay, then his card's "Drives to the left" row with its verdict
("Leans on the league"), then the study (the design, then the chart), then the reproduce commands, and back to the
page for the closing line.

---

## 1. What I did (about 40 s)

*[Screen: the page opens on Dreamland Gran Canaria, offence tab, no player picked.]*

This is a scouting report on Dreamland Gran Canaria, from Spain's ACB, built from what a club would have: two games of SkillCorner tracking, and every player's season totals.

Each dot is a player's usual half-court spot.

*[Wong's marker in the right corner; his card opens.]*

In two games, Isaiah Wong's spot is the right corner.

*[Shots and Season zones on.]*

His season shots are mostly elsewhere. Seventy-one in the restricted area, fifteen corner threes.

*[Click "Drives to the left" on the card; his drives on the court and in the list; one opens in the replay.]*

Click a tracked number: its plays open, each replayed from the tracking.

## 2. Why this problem (about 35 s)

*[Screen: the card's "Drives to the left" row, season beside the two games, the blended mark.]*

Two games is a small sample. Wong drove left on eleven of his eighteen tracked drives. His season says forty-nine
percent.

*[Both numbers framed; then the row's verdict under the two-game number: "Leans on the league", with his drives' share of the weight.]*

Why show the two games at all? A scout watches plays, and the season is the answer key for how far they speak for him.

How far should a small-sample number be pulled toward the league average?

I wanted to build a scouting report that was as transparent about what we don't know as it was about what we do.

## 3. How I approached it (about 70 s)

*[Screen: the study design, built line by line; then the chart, row by row.]*

I wrote the test before seeing any result. Every player in all ten games, six tendencies, scored against his untracked season games. Most played one game.

Three estimates compete: his raw number, the league average, and a blend.

Overall the blend won, across eight hundred and twenty-six pairs, and a separate run recreated every number.

It varies by tendency. For three-point share, the blend roughly halves the error, and his own number gets half the
weight after about four shots.

For drive direction and endings, a game or two is close to noise. Half the weight takes around twenty to a hundred drives. Nobody here has over twenty-seven.

With eighteen, his card shows fifty-five percent: his sixty-one pulled toward the league's fifty-two.

One miss was mine. My pick-and-roll count took every pick; SkillCorner's notes say the season file counts only direct ones. I found it after the run. The registered result keeps my count; the page uses direct picks.

## 4. What it means, and what's open (about 35 s)

*[Screen: the rule, then the limits, then the reproduce commands.]*

For a two-game card, show the counts, blend drive tendencies hard, trust shooting mix and pick drives sooner.

The labels are SkillCorner's model outputs, the gain sits in players with few actions, and the defence has no season data.

It's all open. A few commands rebuild data, study and page, and another league's season totals would refit the blend.

Scouting should say what a player does, and how much evidence backs it.

## Facts used

Draft-check appendix: every spoken number is written in words; their sources are in `FACT_SHEET.md`. The digits in
this file are only section timings and the header's budget (368 words, 2.3 and 2.5 words a second, 178.7, 165.2 and
8 s, about 20 words, 3:00), the dates, and the section numbers 1 to 4.

| Spoken number | Source |
|---|---|
| two games (Wong's spot, the card) | `J1328` meta.tracked_game_ids; `SCOUTING_SCOPE.md:17-25` |
| seventy-one, fifteen (Wong's season attempts: restricted area, corner three) | `outputs/scouting_1328.json:6643-6684` (`J1328`) |
| eleven of eighteen; forty-nine percent | `J1328:6753`, `J1328:6434` |
| ten games, six tendencies, eight hundred and twenty-six pairs | `reports/two_game_recovery_output.txt:5`, `:27` |
| most played one game | 182 of 208 players, `reports/blind_check_counts_output.txt:4` |
| roughly halves the error; about four shots | `reports/fig_scouting_recovery_output.txt:7` (51.8%); `reports/two_game_recovery_output.txt:59` (4.187; post hoc interval 3.0 to 6.5, `reports/two_game_m_intervals_and_fouled_output.txt:5`) |
| around twenty to a hundred drives (half the weight) | POST HOC 95% intervals on m: drives left 23.1 to 109.7, kick-out 20.1 to 100.0, rim 17.5 to 100.2, `reports/two_game_m_intervals_and_fouled_output.txt:6-8`; the registered point values 39.150, 33.626, 31.385 are `reports/two_game_recovery_output.txt:60-62` |
| nobody here has over twenty-seven (drives) | max tracked n 27 for T2 to T4, `reports/two_game_m_intervals_and_fouled_output.txt:6-8`; `reports/max_tracked_drives_output.txt` |
| Wong has eighteen; fifty-five, sixty-one, fifty-two percent | `J1328:6753` (11/18 = 61.1%); league 0.5232, `reports/two_game_recovery_output.txt:33`; blend (11 + 39.150 x 0.5232) / (18 + 39.150) = 55.1%, `explorer/src/model.ts:11`, shown on the card |
