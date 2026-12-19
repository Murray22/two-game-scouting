"""Empirical orientation of every located event table (L1 fix, LAYERS_PLAN.md review item 1).

For each table and location field: the actor(s)' tracked position at the event frame, rotated into the page frame with
scouting.normalise and the possession's leftHoop (turned the other way for a pass by the team that does not own the possession),
against the event's own location under four candidate frames: as given (A), y negated (B), x negated (C), both negated (D).
Reported per table and per leftHoop group: n, median distance in feet and the share within 3 ft for each candidate.
Run: .venv/bin/python -I research/p_layers_orientation.py > research/p_layers_orientation_output.txt"""
import json, sys, collections
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "src"))
import layers as L, replay_pack as RP, scouting as S
from basketball_shot_trace.config import TRACKING_DIR

# table -> list of (location field, frame field, [actor id fields])
SPEC = {
    "shots": [("location", "startFrame", ["shooterId"])],
    "drives": [("location", "startFrame", ["ballhandlerId"]), ("endLoc", "endFrame", ["ballhandlerId"])],
    "passes": [("passerLoc", "startFrame", ["passerId"]), ("receiverLoc", "startFrame", ["receiverId"])],
    "picks": [("location", "frame", ["ballhandlerId", "screenerId"])],
    "handoffs": [("location", "frame", ["setterId", "receiverId"])],
    "off_ball_screens": [("location", "frame", ["cutterId", "screenerId"])],
    "touches": [("location", "startFrame", ["playerId"]), ("endLoc", "endFrame", ["playerId"])],
    "turnovers": [("location", "frame", ["turnedOverId"])],
    "isolations": [("location", "startFrame", ["ballhandlerId"]), ("endLoc", "endFrame", ["ballhandlerId"])],
    "posts": [("location", "startFrame", ["ballhandlerId"]), ("endLoc", "endFrame", ["ballhandlerId"])],
}
CAND = {"A": lambda x, y: (x, y), "B": lambda x, y: (x, -y), "C": lambda x, y: (-x, y), "D": lambda x, y: (-x, -y)}


def measure(games=(114086, 188630, 191313, 114234)):
    rows = collections.defaultdict(list)  # (table, field, group) -> {cand: dist}
    for g in games:
        ev = json.loads((S.SOURCE_DIR / "data" / "matches" / str(g) / f"{g}_dynamic_events.json").read_text())
        poss = {p["id"]: p for p in ev["possessions"]}
        wanted = {int(e[ff]) for t, specs in SPEC.items() for e in ev[t] for _, ff, _ in specs if e.get(ff) is not None}
        at = {i: f for i, f in RP.iter_lines(TRACKING_DIR / f"{g}_tracking_data.jsonl.gz", wanted) if f.get("homePlayers")}
        for t, specs in SPEC.items():
            for e in ev[t]:
                p = poss[e["possessionId"]]
                own = e["offTeamId"] == p["offTeamId"]
                left = bool(p["leftHoop"]) if own else not bool(p["leftHoop"])
                for lf, ff, actors in specs:
                    loc, fr = e.get(lf), e.get(ff)
                    if not loc or fr is None or int(fr) not in at:
                        continue
                    pos = []
                    for a in actors:
                        for side in ("homePlayers", "awayPlayers"):
                            for q in at[int(fr)][side]:
                                if q["playerId"] == e.get(a):
                                    pos.append(S.normalise(float(q["xyz"][0]), float(q["xyz"][1]), left))
                    if len(pos) != len(actors):
                        continue
                    mx, my = np.mean([q[0] for q in pos]), np.mean([q[1] for q in pos])
                    d = {c: float(np.hypot(f(loc[0], loc[1])[0] - mx, f(loc[0], loc[1])[1] - my)) for c, f in CAND.items()}
                    rows[(t, lf, "left" if left else "right", "own" if own else "other")].append(d)
    return rows


def main():
    rows = measure()
    print("table.field | possession direction (left = leftHoop True, after the pass-team turn) | team | n | median ft (A as given, B y negated, C x negated, D both) | share within 3 ft")
    for k in sorted(rows):
        r = rows[k]
        med = {c: np.median([x[c] for x in r]) for c in CAND}
        sh = {c: np.mean([x[c] <= 3.0 for x in r]) for c in CAND}
        print(f"{k[0]}.{k[1]} | {k[2]} | {k[3]} | n={len(r)} | " + " ".join(f"{c}={med[c]:.2f}" for c in CAND) + " | " + " ".join(f"{c}={sh[c]:.3f}" for c in CAND))


if __name__ == "__main__":
    main()
