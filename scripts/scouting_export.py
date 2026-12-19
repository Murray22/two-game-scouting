"""Export step for the scouting report page (explorer/). Run:  python -I scripts/scouting_export.py

Copies into explorer/public/data/:
  scouting_<team>.json         the three data files from scripts/scouting.py, byte for byte
  two_game_recovery_m.json     m_T and L_T from the study, byte for byte
  manifest.json                featured team (the study's pre-registered rule, read from reports/two_game_recovery_output.txt),
                               the three team-choice counts, the team list, the T6-direct entry (m and L, post hoc), and the
                               post hoc bootstrap interval on each m_T (`m_intervals`, read from
                               reports/two_game_m_intervals_and_fouled_output.txt; the card's "Two games: ... signal" verdict)
  outcome_codes.json           SkillCorner's own words for the outcome codes (FGX, PASS, ...), parsed from
                               docs/data_dictionary/touches.md
  chance_codes.json            SkillCorner's own words for a chance's startType and outcome codes (DEFOB, FGM3, ...), parsed from
                               docs/data_dictionary/chances.md
  names.json                   canonical player id -> name, from data/raw/source/data/player_id_aliases.csv (opponent names
                               for the matchup lists; the scouting JSON only names the team's own players)
  layers_<team>.json           the layers data from scripts/layers.py (shots, drives, passes, picks, possession log, season zones), byte for byte
  evidence_<team>.json         the plays behind the cards' other numbers from scripts/evidence.py (possessions, isolations, picks defended,
                               closeouts, matchups), byte for byte
  replay/<game>/               game.json and track_p<N>.json for the four tracked games (scripts/layers.py; loaded lazily by the page)
  zones.json                   SkillCorner's regions as court geometry: straight dividers and the deep arc fitted to the
                               labelled points (scripts/zone_geometry.py, constants and agreement recorded there)

The browser only displays what these files hold. Stops (exit 1) if an input is missing, the post hoc T6-direct m_T and L_T
in reports/two_game_recovery_posthoc_output.txt differ from the T6 values in two_game_recovery_m.json (the page reuses them),
or an interval's m differs from two_game_recovery_m.json's m_T at one decimal.
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

OUT_DIR = ROOT / "explorer" / "public" / "data"
OUTPUTS = ROOT / "outputs"
REPORTS = ROOT / "reports"
NOT_LABELLED = {"backcourt"}


class ExportStop(Exception):
    pass


def parse_team_choice(text: str) -> dict:
    """The study's team-choice lines: '<Name> (<id>): ... cells with tracked n >= m_T: <k>' and 'winner: <Name>'."""
    rows = re.findall(r"^(\w+) \((\d+)\): tracked games .*?cells with tracked n >= m_T: (\d+)\s*$", text, re.M)
    win = re.search(r"^winner: (\w+)\s*$", text, re.M)
    if len(rows) != 3 or not win:
        raise ExportStop("team choice lines not found in two_game_recovery_output.txt")
    teams = [{"id": int(i), "short": n, "cells": int(c)} for n, i, c in rows]
    hit = [t for t in teams if t["short"] == win.group(1)]
    if len(hit) != 1:
        raise ExportStop(f"winner {win.group(1)!r} is not one of the three teams")
    return {"teams": teams, "featured": hit[0]["id"]}


def parse_posthoc_t6(text: str) -> dict:
    mm = re.search(r"^T6d: L = ([0-9.]+);.*?m_T used = ([0-9.]+)\s*$", text, re.M)
    if not mm:
        raise ExportStop("post hoc T6d L and m_T line not found")
    return {"L": float(mm.group(1)), "m": float(mm.group(2))}


def check_t6_direct_prior(post: dict, m_doc: dict) -> None:
    """The page applies T6's m_T and L_T to T6-direct (post hoc); stop if the post hoc run says otherwise."""
    if round(m_doc["L"]["T6"], 4) != post["L"] or round(m_doc["m"]["T6"], 3) != post["m"]:
        raise ExportStop(f"post hoc T6-direct prior {post} differs from two_game_recovery_m.json T6 "
                         f"(L {m_doc['L']['T6']:.4f}, m {m_doc['m']['T6']:.3f})")


M_INTERVAL_KEYS = ("T1", "T2", "T3", "T4", "T5", "T6")


def parse_m_intervals(text: str, m_doc: dict) -> dict:
    """Section A of reports/two_game_m_intervals_and_fouled_output.txt: 'T2 <label>: m 39.1, 95% interval [23.1, 109.7] ...'
    -> {"T2": {"m": 39.1, "lo": 23.1, "hi": 109.7}, ...}. Stops if a tendency is missing, the interval does not hold its m, or
    its m is not two_game_recovery_m.json's m_T at one decimal (the interval would then belong to another fit)."""
    found = {k: (float(a), float(b), float(c)) for k, a, b, c in
             re.findall(r"^(T\d) [^:\n]+: m ([0-9.]+), 95% interval \[([0-9.]+), ([0-9.]+)\]", text, re.M)}
    out = {}
    for k in M_INTERVAL_KEYS:
        if k not in found:
            raise ExportStop(f"no m interval line for {k} in two_game_m_intervals_and_fouled_output.txt")
        m, lo, hi = found[k]
        if not lo <= m <= hi:
            raise ExportStop(f"{k}: interval [{lo}, {hi}] does not hold its m {m}")
        if abs(round(m_doc["m"][k], 1) - m) > 1e-9:
            raise ExportStop(f"{k}: interval m {m} differs from two_game_recovery_m.json m_T {m_doc['m'][k]:.3f}")
        out[k] = {"m": m, "lo": lo, "hi": hi}
    return out


def build_zones(derivation: dict | None = None) -> dict:
    """SkillCorner's regions as court geometry (scripts/zone_geometry.py): the fitted straight dividers and the deep arc as one
    path, a label position per region, the constants and their agreement with the labelled points. `derivation` is the grid
    classifier's leave-one-out record (scripts/scouting.py ZoneMap), shown beside the geometry's agreement."""
    import zone_geometry as Z
    if derivation is None:
        import scouting as S
        from basketball_shot_trace.dataset import event_bundle, list_games
        derivation = S.ZoneMap({g: event_bundle(S.SOURCE_DIR, g) for g in sorted(list_games(S.SOURCE_DIR))}).derivation
    return {
        "source": "SkillCorner region labels of every event row (all 10 games), drawn as court geometry: the court's own lines "
                  "plus straight dividers and one arc for deep shots, fitted to the labels (scripts/zone_geometry.py).",
        "geometry": {k: v for k, v in Z.params().items()} | {"HOOP_X": Z.HOOP_X},
        "agreement": Z.AGREEMENT,
        "grid_derivation": derivation,
        "path": Z.divider_path(),
        "labels": [l for l in Z.label_points() if l["region"] not in NOT_LABELLED],
    }


def parse_outcome_codes(text: str) -> dict:
    """The outcome codes SkillCorner documents for `outcomes` / `bhrOutcomes` (docs/data_dictionary/touches.md): code -> words.
    A code listed twice keeps its first wording. Stops if the row is missing."""
    row = re.search(r"^\| `outcomes` \|.*$", text, re.M)
    if not row:
        raise ExportStop("touches.md has no `outcomes` row")
    out: dict[str, str] = {}
    for code, words in re.findall(r"- ([A-Z0-9_]+): ([^<|]+?)\s*(?=<br>|\|)", row.group(0)):
        out.setdefault(code, words.strip())
    if not out:
        raise ExportStop("no outcome codes parsed from touches.md")
    return out


def parse_chance_codes(text: str) -> dict:
    """The codes SkillCorner documents for a chance's `startType` and `outcome` (docs/data_dictionary/chances.md): code -> words.
    An item without a code (the dictionary lists "Out of Bounds" bare) is not a code. Stops if either row or its codes are missing."""
    out: dict[str, dict[str, str]] = {}
    for field in ("startType", "outcome"):
        row = re.search(rf"^\| `{field}` \|.*$", text, re.M)
        if not row:
            raise ExportStop(f"chances.md has no `{field}` row")
        codes = {c: w.strip() for c, w in re.findall(r"- ([A-Z0-9_]+): ([^<|]+?)\s*(?=<br>|\|)", row.group(0))}
        if not codes:
            raise ExportStop(f"no codes parsed from the `{field}` row of chances.md")
        out[field] = codes
    return out


def build_names(team_docs: dict) -> dict:
    """Canonical id -> name for every rostered player in the 10 tracked games (game_data.json), alias-file names first."""
    import scouting as S
    from basketball_shot_trace.dataset import list_games
    canon, alias_names = S.load_aliases(S.SOURCE_DIR)
    names: dict[int, str] = {}
    for g in sorted(list_games(S.SOURCE_DIR)):
        info = S.read_game_info(S.SOURCE_DIR, g)
        for side in ("homeTeam", "awayTeam"):
            for p in info[side]["players"]:
                cid = canon.get(int(p["playerId"]), int(p["playerId"]))
                names.setdefault(cid, f"{p['firstName']} {p['lastName']}")
    names.update({k: v for k, v in alias_names.items() if k in names})
    return {str(k): v for k, v in sorted(names.items())}


def export_layers(out_dir: Path = OUT_DIR, src_dir: Path = OUTPUTS, limit: int | None = None) -> dict:
    """Copy outputs/layers_<team>.json and outputs/replay/ (scripts/layers.py) into out_dir, byte for byte. Stops (ExportStop) if
    anything is missing or the whole of out_dir then exceeds the 60 MB limit of LAYERS_PLAN.md. Returns the sizes."""
    import layers as LY
    limit = LY.SIZE_STOP_BYTES if limit is None else limit
    import scouting as S
    out_dir.mkdir(parents=True, exist_ok=True)
    copied = 0
    files = 0
    for t in sorted(S.TEAMS):
        src = src_dir / f"layers_{t}.json"
        if not src.exists():
            raise ExportStop(f"missing {src}; run scripts/layers.py first")
        shutil.copyfile(src, out_dir / src.name)
        copied += src.stat().st_size
        files += 1
    games = sorted({g for gs in S.TEAMS.values() for g in gs})
    if (out_dir / "replay").exists():
        shutil.rmtree(out_dir / "replay")
    for g in games:
        d = src_dir / "replay" / str(g)
        if not (d / "game.json").exists():
            raise ExportStop(f"missing {d / 'game.json'}; run scripts/layers.py first")
        (out_dir / "replay" / str(g)).mkdir(parents=True)
        for f in sorted(d.iterdir()):
            shutil.copyfile(f, out_dir / "replay" / str(g) / f.name)
            copied += f.stat().st_size
            files += 1
    total = sum(f.stat().st_size for f in out_dir.rglob("*") if f.is_file())
    if total > limit:
        raise ExportStop(f"exported data is {total / 1024 / 1024:.1f} MB, over the {limit / 1024 / 1024:.0f} MB stop")
    return {"bytes": copied, "files": files, "total_dir_bytes": total}


def export_evidence(out_dir: Path = OUT_DIR, src_dir: Path = OUTPUTS) -> dict:
    """Copy outputs/evidence_<team>.json (scripts/evidence.py) into out_dir, byte for byte. Stops (ExportStop) if one is missing, was not written with its
    reproduction gate (`gates.reproduces_scouting`), or its team's layers file is not there. Returns the file count and bytes."""
    import scouting as S
    out_dir.mkdir(parents=True, exist_ok=True)
    copied = 0
    for t in sorted(S.TEAMS):
        src = src_dir / f"evidence_{t}.json"
        if not src.exists():
            raise ExportStop(f"missing {src}; run scripts/evidence.py first")
        doc = json.loads(src.read_text())
        if doc.get("meta", {}).get("team_id") != t or not doc.get("gates", {}).get("reproduces_scouting", {}).get("numbers_rebuilt"):
            raise ExportStop(f"{src} is not an evidence file with its reproduction gate; rerun scripts/evidence.py")
        shutil.copyfile(src, out_dir / src.name)
        copied += src.stat().st_size
    return {"files": len(S.TEAMS), "bytes": copied}


def export(out_dir: Path = OUT_DIR, with_zones: bool = True) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    m_path = OUTPUTS / "two_game_recovery_m.json"
    choice_path = REPORTS / "two_game_recovery_output.txt"
    post_path = REPORTS / "two_game_recovery_posthoc_output.txt"
    ci_path = REPORTS / "two_game_m_intervals_and_fouled_output.txt"
    for p in (m_path, choice_path, post_path, ci_path):
        if not p.exists():
            raise ExportStop(f"missing {p}")
    choice = parse_team_choice(choice_path.read_text())
    m_doc = json.loads(m_path.read_text())
    post = parse_posthoc_t6(post_path.read_text())
    check_t6_direct_prior(post, m_doc)
    intervals = parse_m_intervals(ci_path.read_text(), m_doc)
    docs = {}
    for t in choice["teams"]:
        src = OUTPUTS / f"scouting_{t['id']}.json"
        if not src.exists():
            raise ExportStop(f"missing {src}; run scripts/scouting.py first")
        docs[t["id"]] = json.loads(src.read_text())
        if "T6_direct" not in next(iter(docs[t["id"]]["offense"]["players"].values()))["tracked"]:
            raise ExportStop(f"{src} has no T6_direct; rerun scripts/scouting.py")
        shutil.copyfile(src, out_dir / src.name)
        t["name"] = docs[t["id"]]["meta"]["team_name"]
    shutil.copyfile(m_path, out_dir / m_path.name)
    manifest = {
        "featured": choice["featured"],
        "teams": choice["teams"],
        "team_choice_rule": "Pre-registered in TWO_GAME_RECOVERY_SCOPE.md: the team with the most player-metric cells whose "
                            "tracked n reaches m_T; ties go to Dreamland.",
        "t6_direct": {"m": m_doc["m"]["T6"], "L": m_doc["L"]["T6"],
                      "note": "post hoc: T6 with direct picks only (reports/two_game_recovery.md); m_T and L_T are T6's"},
        "metrics_in_primary": m_doc["metrics_in_primary"],
        "m_intervals": {"by": intervals, "source": "reports/two_game_m_intervals_and_fouled_output.txt, section A",
                        "note": "POST HOC (written after the results): 95% bootstrap interval on m_T, untracked pool resampled "
                                "by player, L and m refit per draw; T6-direct uses T6's"},
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n")
    (out_dir / "names.json").write_text(json.dumps(build_names(docs), indent=0, sort_keys=True, ensure_ascii=False) + "\n")
    import scouting as S
    codes = parse_outcome_codes((S.SOURCE_DIR / "docs" / "data_dictionary" / "touches.md").read_text())
    (out_dir / "outcome_codes.json").write_text(json.dumps({"source": "SkillCorner data dictionary, touches.md (outcomes)",
                                                            "codes": codes}, indent=1, sort_keys=True) + "\n")
    (out_dir / "chance_codes.json").write_text(json.dumps({"source": "SkillCorner data dictionary, chances.md (startType, outcome)",
                                                           **parse_chance_codes((S.SOURCE_DIR / "docs" / "data_dictionary" / "chances.md").read_text())},
                                                          indent=1, sort_keys=True) + "\n")
    sizes = export_layers(out_dir)
    print(f"layers: {sizes['files']} files, {sizes['bytes'] / 1024 / 1024:.2f} MB; export directory now {sizes['total_dir_bytes'] / 1024 / 1024:.2f} MB")
    ev = export_evidence(out_dir)
    print(f"evidence: {ev['files']} files, {ev['bytes'] / 1024 / 1024:.2f} MB")
    if with_zones:
        (out_dir / "zones.json").write_text(json.dumps(build_zones(), sort_keys=True, ensure_ascii=False) + "\n")
    return manifest


def main() -> int:
    try:
        mf = export()
    except ExportStop as e:
        print("STOP:", e, file=sys.stderr)
        return 1
    print(f"exported {len(mf['teams'])} teams to {OUT_DIR}; featured {mf['featured']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
