# Before the Release: how much of a jump shot's contest arrives during the shooting motion

## The measurement problem

Contest is commonly read at release, omitting the distance at shot-motion onset. In ten ACB games, the nearest defender often still closed across that interval. For jump shots, onset distance explains about two thirds of release-frame contest; the remaining change is larger for catch-and-shoot than dribble-created shots.

## Data and onset definition

The unit is one jump shot: 691 jumpers, 372 catch-and-shoot, 316 dribble-created (`dribblePullUp`, `stepback`, `shakeAndRaise`, or `offMove`), and three other context-only jumpers. Primary onset is 0.5 seconds before provider release. We read `d_onset`, `d_release`, and `R = d_onset - d_release` in feet; tables also show 0.4 and 0.8 seconds.

A stratified 30-shot raw-tracking check found every ball-height trace shows dribble or pass structure before a rise to release, never a flat ramp. The fixed 0.5 s lead is within 0.1 s of ball-height onset in 18 of 30 sampled jumpers, earlier in 7, later in 4, and not computable in 1. Release-frame nearest-defender distance matches provider `closestDefDist` (r 0.91; median absolute difference 0.0 ft). Ball-height rank agreement with fixed-lead recovery is 0.96 after detector correction, but remains a population cross-check, not a per-shot anchor.

## What the provider already records, and what this adds

SkillCorner's closeouts table records touch, start, and end distance for 323 of 691 jumpers, including 250 of 326 with onset distance at least 6 feet and recovery at least 2 feet (77%). Its touch-to-release change has Spearman 0.69 with fixed-lead recovery. This analysis adds a common onset checkpoint and covers every jumper, not only tagged rows.

## Results

Full numbers: [docs/results_table.md](docs/results_table.md). At the 0.5-second lead, catch-and-shoot jumpers move from a median 9.8 feet at onset to 5.7 at release, for median recovery 3.7 feet; 77% close by 2 feet or more. Dribble-created jumpers move from 5.2 to 4.1, for recovery 0.9 feet; 22% close by 2 feet or more. Across all jumpers, the correlation of onset and release distance is 0.83. The coordinates share substantial information, but the release reading does not retain the complete onset geometry.

![Same release distance, different history](figures/fig1_same_release_different_history.png)

Figure 1. Two tracked jumpers with similar release distance. The catch-and-shoot case is 13.1 feet at frame 120543, 0.5 seconds before release frame 120555, then 4.0 feet at release. The pull-up is 3.6 feet at frame 34268 and 3.6 at release frame 34280.

![Onset versus release distance](figures/fig2_onset_vs_release_jumpers.png)

Figure 2. Every jumper: onset distance against release distance. Circles are catch-and-shoot, triangles dribble-created, and squares the three other jumpers; colour is provider contest label; hollow markers have no closeout row. The 356 jumpers at least 2 feet below the diagonal close by at least 2 feet. The 291 with onset distance at least 6 feet and a contested label show why the release label alone is incomplete.

## The two families

Catch-and-shoot jumpers begin farther from the nearest defender and have more distance to lose in the final half second. Dribble-created jumpers begin nearer and have smaller median recovery. The conditional share is about two thirds for both families, so once a shooter is 6 ft open at onset the release label reads contested two times in three regardless of how the shot was created. The three sensitivity leads preserve this contrast, although catch-and-shoot magnitude increases at earlier leads because the defender is still arriving.

## Pressure-trajectory categories

Crossing onset openness (at least 6 ft at the 0.5 s lead) with the provider's own release-frame contested label gives four non-overlapping categories, not a new measurement. Open at onset, contested at release, is the largest group at 42.2 percent, 291 of 690, not the same set as the 326 large-recovery jumpers in the closeouts section. Close at onset, contested at release, is 29.9 percent, and open at onset, uncontested at release, is 21.2 percent. The fourth cell, 6.8 percent, is close at onset with an uncontested release label, median recovery -0.2 ft, which is the provider's label disagreeing with the 6 ft cut rather than a defender losing ground. Catch-and-shoot skews toward open at onset, contested at release, 219 of 372. Dribble-created skews toward close at onset, contested at release, 168 of 316. Full table: [docs/results_table.md](docs/results_table.md).

This is population-level only. No shooter or defender in ten games reaches the 20-jumper split-half threshold, so per-player category shares are not supported here. A season-scale sample would test whether a player's or defender's category mix is stable within a season before calling it a tendency, and would compare shooting percentage across categories after adjusting for shot type and location rather than by raw comparison, since category and shot difficulty are not independent.

## Limits

This is ten games. Ball height is modelled and has missing or displaced rises in individual traces. There is no outcome claim, and no player or team profiles: no shooter reaches the 20-jumper threshold for the split-half check. Magnitudes depend on the selected lead. The catch is correlated 0.905 with onset for catch-and-shoot shots, and space is lost between them, so it is not a separate section of this note.

## What the code gives you

`shot_trace.py` computes nearest-defender distance and ball height for any shooter, defender set, and release frame over a two-second raw-tracking window, in any game the public SkillCorner ACB dataset covers. `dataset.py` turns that into one row per jump shot with family, contest label, and closeout join, from documented public fields only. Point it at a different competition's SkillCorner export and it produces the same table.

## Run it

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'
python scripts/acquire_data.py             # clones + downloads 10 games' tracking, ~5 min
python scripts/build.py                    # every number above + both figures into outputs/, ~30 s
python scripts/demo.py shot-114099-4-126   # one shot's two-second trace, ~10 s
pytest                                      # unit tests + an end-to-end smoke test on acquired data
```
