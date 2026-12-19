"""An independent rebuild of what every linked card number should open, from the raw event tables only (LESSONS 25).

It imports nothing from scripts/ (not evidence.py, layers.py, scouting.py or replay_pack.py): it reads the raw `*_dynamic_events.json` and
`player_id_aliases.csv`, and writes down each number's definition again, from the card's own wording, in one table (DEFINITIONS below).
Used two ways:
  tests/test_evidence_ids.py   compares the evidence and layers files with `rebuild(team)["raw"]` by play id
  explorer/src/evidence.ids.test.ts  runs this file as a script (`python -I tests/evidence_oracle.py --out FILE`) and compares what the page opens for every
                               card number, as sets of ids, with `numbers`, and each row's replay frame with `frames` / `numbers[..].frames`

Row ids are the ids the page lists: an event's own id; a possession's id for a possession row; "<possession>|<attacker>" for a (possession, attacker) pair row.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = ROOT / "data" / "raw" / "source"
GAMES = {1322: [114234, 191313], 1331: [114234, 191313], 1328: [114086, 188630]}   # the two tracked games of each team (asserted against scripts/scouting.py in the tests)
DRIVE_ENDS = ("pullup", "interiorPass", "pullout", "turnover", "stoppage", "kickout", "shotNearBasket")

DEFINITIONS = {
    "metric:T1": "his shots (shooterId); items: three; exceptions: the other shots",
    "shot:catch / shot:dribble": "his shots; items: the provider's catchAndShoot flag true / false; exceptions: the other kind",
    "metric:T2": "his drives (ballhandlerId) going left or right; items: left; exceptions: right",
    "metric:T3 / T4 / T5, end:X": "his drives; items: endType kickout / shotNearBasket / category pick / endType X; exceptions: his other drives",
    "cover:X": "his picks as ball handler; items: bhrDefType X (missing: unlabelled); exceptions: his other picks as handler",
    "metric:T6_direct": "his direct picks as handler; exceptions: his offensive possessions with none of them",
    "offposs / defposs": "the possessions with him in offPlayerIds / defPlayerIds; no exceptions",
    "iso[:o]": "his isolations [with o in bhrOutcomes]; exceptions: his other isolations",
    "dball[:c] / dscr[:c]": "the opponent's picks against the team with him as ballhandlerDefId / screenerDefId [bhrDefType / scrDefType c]; exceptions: his other picks in that role",
    "match:opp": "[replay at his first start in the group] the (possession, attacker) groups of the team's defensive possessions where he is among the distinct defenders and the attacker is opp; exceptions: his defensive possessions with no such group",
    "switch": "[replay at the second defender's start] his groups with two or more distinct defenders; exceptions: his groups with one [replay at his start]",
    "closeouts[:stat]": "the team's closeouts with him as ballhandlerDefId [startDistance / touchDistance / endDistance not null]; no exceptions",
}


def canon_map() -> dict:
    with open(SOURCE_DIR / "data" / "player_id_aliases.csv", newline="", encoding="utf-8") as f:
        return {int(r["player_id"]): int(r["canonical_player_id"]) for r in csv.DictReader(f)}


def bundle(g: int) -> dict:
    return json.loads((SOURCE_DIR / "data" / "matches" / str(g) / f"{g}_dynamic_events.json").read_text())


def _lab(v) -> str:
    return "unlabelled" if v is None else str(v)


def rebuild(team: int) -> dict:
    canon = canon_map()
    C = lambda p: canon.get(p, p) if p is not None else None  # noqa: E731
    shots, drives, picks, isos, dpicks, closeouts, poss_all, groups = [], [], [], [], [], [], {}, {}
    for g in GAMES[team]:
        b = bundle(g)
        poss_of = {p["id"]: p for p in b["possessions"]}
        for p in b["possessions"]:
            if team in (p["offTeamId"], p["defTeamId"]):
                poss_all[p["id"]] = dict(p, game=g)
        shots += [dict(s, _p=C(s["shooterId"])) for s in b["shots"] if s["offTeamId"] == team]
        drives += [dict(d, _p=C(d["ballhandlerId"])) for d in b["drives"] if d["offTeamId"] == team]
        picks += [dict(k, _p=C(k["ballhandlerId"])) for k in b["picks"] if k["offTeamId"] == team]
        isos += [dict(i, _p=C(i["ballhandlerId"])) for i in b["isolations"] if i["offTeamId"] == team]
        dpicks += [dict(k, _bd=C(k["ballhandlerDefId"]), _sd=C(k["screenerDefId"]), _bh=C(k["ballhandlerId"]), _sc=C(k["screenerId"])) for k in b["picks"] if k["defTeamId"] == team]
        closeouts += [dict(c, _d=C(c["ballhandlerDefId"]), _bh=C(c["ballhandlerId"])) for c in b["closeouts"] if c["defTeamId"] == team]
        rows = [m for m in b["matchups"] if poss_of[m["possessionId"]]["defTeamId"] == team]
        by: dict = defaultdict(list)
        for m in rows:
            by[(m["possessionId"], C(m["offPlayerId"]))].append(m)
        for (pos, off), ms in by.items():
            ms.sort(key=lambda m: (m["startFrame"], m["defPlayerId"]))
            starts: dict = {}                                   # distinct defender -> first matchup start (frame), in time order
            for m in ms:
                starts.setdefault(C(m["defPlayerId"]), (int(m["startFrame"]), m["startGameClock"]))
            groups[f"{pos}|{off}"] = {"poss": pos, "off": off, "game": g, "starts": starts, "first": (int(ms[0]["startFrame"]), ms[0]["startGameClock"])}
    ids = set()
    for p in poss_all.values():
        ids |= {C(x) for x in p["offPlayerIds"]} | {C(x) for x in p["defPlayerIds"]}
    ids |= {s["_p"] for s in shots} | {d["_p"] for d in drives} | {k["_p"] for k in picks}
    off_poss = {pid: sorted(i for i, p in poss_all.items() if p["offTeamId"] == team and pid in {C(x) for x in p["offPlayerIds"]}) for pid in ids}
    def_poss = {pid: sorted(i for i, p in poss_all.items() if p["defTeamId"] == team and pid in {C(x) for x in p["defPlayerIds"]}) for pid in ids}

    numbers: dict = {}
    raw: dict = {"catch": sorted(s["id"] for s in shots if s["catchAndShoot"]), "players": {},
                 "isolations": sorted(i["id"] for i in isos), "dpicks": {k["id"]: [k["_bh"], k["_sc"], k["_bd"], k["_sd"], k["bhrDefType"], k["scrDefType"]] for k in dpicks},
                 "closeouts": {c["id"]: [c["_d"], c["_bh"], c.get("startDistance"), c.get("touchDistance"), c.get("endDistance")] for c in closeouts},
                 "iso_outcomes": {i["id"]: sorted(i.get("bhrOutcomes") or []) for i in isos},
                 "groups": {gid: sorted(g["starts"]) for gid, g in groups.items()}}
    frames: dict = {}
    for s in shots:
        frames[s["id"]] = {"kind": "shot", "game": s["gameId"], "frame": int(s["startFrame"]), "poss": s["possessionId"]}
    for d in drives:
        frames[d["id"]] = {"kind": "drive", "game": d["gameId"], "frame": int(d["startFrame"]), "poss": d["possessionId"]}
    for k in picks:
        frames[k["id"]] = {"kind": "pick", "game": k["gameId"], "frame": int(k["frame"]), "poss": k["possessionId"]}
    for i in isos:
        frames[i["id"]] = {"kind": "iso", "game": i["gameId"], "frame": int(i["startFrame"]), "poss": i["possessionId"]}
    for k in dpicks:
        frames[k["id"]] = {"kind": "dpick", "game": k["gameId"], "frame": int(k["frame"]), "poss": k["possessionId"]}
    for c in closeouts:
        frames[c["id"]] = {"kind": "closeout", "game": c["gameId"], "frame": int(c["startFrame"]), "poss": c["possessionId"]}
    for i, p in poss_all.items():
        frames[i] = {"kind": "poss", "game": p["game"], "frame": int(p["startFrame"]), "poss": i}

    def put(pid, key, items, exceptions, pair_frames=None):
        e = {"items": sorted(items), "exceptions": sorted(exceptions)}
        if pair_frames is not None:
            e["frames"] = pair_frames
        numbers[f"{pid}|{key}"] = e

    for pid in sorted(ids):
        sh = [s for s in shots if s["_p"] == pid]
        dr = [d for d in drives if d["_p"] == pid]
        pk = [k for k in picks if k["_p"] == pid]
        io = [i for i in isos if i["_p"] == pid]
        bd = [k for k in dpicks if k["_bd"] == pid]
        sd = [k for k in dpicks if k["_sd"] == pid]
        co = [c for c in closeouts if c["_d"] == pid]
        ge = {gid: g for gid, g in groups.items() if pid in g["starts"]}
        ids_ = lambda xs: [x["id"] for x in xs]  # noqa: E731
        put(pid, "metric:T1", ids_([s for s in sh if s["three"]]), ids_([s for s in sh if not s["three"]]))
        put(pid, "shot:catch", ids_([s for s in sh if s["catchAndShoot"]]), ids_([s for s in sh if not s["catchAndShoot"]]))
        put(pid, "shot:dribble", ids_([s for s in sh if not s["catchAndShoot"]]), ids_([s for s in sh if s["catchAndShoot"]]))
        lr = [d for d in dr if d.get("direction") in ("left", "right")]
        put(pid, "metric:T2", ids_([d for d in lr if d["direction"] == "left"]), ids_([d for d in lr if d["direction"] == "right"]))
        for key, f in (("metric:T3", lambda d: d.get("endType") == "kickout"), ("metric:T4", lambda d: d.get("endType") == "shotNearBasket"), ("metric:T5", lambda d: d.get("category") == "pick")):
            put(pid, key, ids_([d for d in dr if f(d)]), ids_([d for d in dr if not f(d)]))
        for e in DRIVE_ENDS:
            put(pid, f"end:{e}", ids_([d for d in dr if d.get("endType") == e]), ids_([d for d in dr if d.get("endType") != e]))
        direct = [k for k in pk if k["direct"]]
        dposs = {k["possessionId"] for k in direct}
        put(pid, "metric:T6_direct", ids_(direct), [i for i in off_poss[pid] if i not in dposs])
        for cv in sorted({_lab(k.get("bhrDefType")) for k in pk} | {"over", "under", "switch", "ice", "blitz"}):
            put(pid, f"cover:{cv}", ids_([k for k in pk if _lab(k.get("bhrDefType")) == cv]), ids_([k for k in pk if _lab(k.get("bhrDefType")) != cv]))
        put(pid, "offposs", off_poss[pid], [])
        put(pid, "defposs", def_poss[pid], [])
        put(pid, "iso", ids_(io), [])
        for o in sorted({o for i in io for o in (i.get("bhrOutcomes") or [])}):
            put(pid, f"iso:{o}", ids_([i for i in io if o in (i.get("bhrOutcomes") or [])]), ids_([i for i in io if o not in (i.get("bhrOutcomes") or [])]))
        for role, lst, field in (("dball", bd, "bhrDefType"), ("dscr", sd, "scrDefType")):
            put(pid, role, ids_(lst), [])
            for cv in sorted({_lab(k.get(field)) for k in lst}):
                put(pid, f"{role}:{cv}", ids_([k for k in lst if _lab(k.get(field)) == cv]), ids_([k for k in lst if _lab(k.get(field)) != cv]))
        for opp in sorted({g["off"] for g in ge.values()}):
            hit = {gid: g for gid, g in ge.items() if g["off"] == opp}
            hp = {g["poss"] for g in hit.values()}
            put(pid, f"match:{opp}", list(hit), [i for i in def_poss[pid] if i not in hp], {gid: _pair_frame(g, pid, "match") for gid, g in hit.items()})
        put(pid, "switch", [gid for gid, g in ge.items() if len(g["starts"]) >= 2], [gid for gid, g in ge.items() if len(g["starts"]) < 2],
            {gid: _pair_frame(g, pid, "switch") for gid, g in ge.items()})
        put(pid, "closeouts", ids_(co), [])
        for stat, f in (("start", "startDistance"), ("touch", "touchDistance"), ("end", "endDistance")):
            put(pid, f"closeouts:{stat}", ids_([c for c in co if c.get(f) is not None]), [])
        raw["players"][str(pid)] = {"off_poss": off_poss[pid], "def_poss": def_poss[pid], "isolations": sorted(ids_(io)), "dball": sorted(ids_(bd)), "dscr": sorted(ids_(sd)),
                                    "closeouts": sorted(ids_(co)), "groups": sorted(ge), "shots": sorted(ids_(sh)), "drives": sorted(ids_(dr)), "picks": sorted(ids_(pk)),
                                    "screens": sorted(k["id"] for k in picks if C(k["screenerId"]) == pid)}
    return {"raw": raw, "numbers": numbers, "frames": frames}


def _pair_frame(g: dict, pid: int, mode: str) -> int:
    """The frame a pair row opens at (before the lead). "who he guarded": where HE first took the attacker in that possession. A switch pair: where the second
    defender took over (the switch); a pair he guarded alone: where he took the attacker."""
    order = list(g["starts"])
    if mode == "switch" and len(order) >= 2:
        return g["starts"][order[1]][0]
    return g["starts"][pid][0]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args(argv)
    args.out.write_text(json.dumps({str(t): rebuild(t) for t in sorted(GAMES)}, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
