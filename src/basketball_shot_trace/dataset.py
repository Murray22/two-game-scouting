"""Assemble the one-row-per-jump-shot dataset directly from SkillCorner's public event tables.

Every field used here (`shotType`, `catchAndShoot`, `complexShotType`, `contestLevel`, `contested`,
`closestDefDist`, closeout distances, ...) is a documented column of the public
opendata-basketball repository's `*_dynamic_events.json` -- nothing here depends on a proprietary
or pre-computed source.
"""
from __future__ import annotations

import gzip
import json
from pathlib import Path

import pandas as pd

from .shot_trace import PRE_FRAMES, build_trace

FAMILY_DRIBBLE_TYPES = {"dribblePullUp", "stepback", "shakeAndRaise", "offMove"}


def list_games(source_dir: Path) -> list[int]:
    return [int(g["id"]) for g in json.loads((source_dir / "data" / "matches.json").read_text())]


def event_bundle(source_dir: Path, game_id: int) -> dict:
    return json.loads((source_dir / "data" / "matches" / str(game_id) / f"{game_id}_dynamic_events.json").read_text())


def frames_for_game(tracking_file: Path, wanted: set[int]) -> dict[int, dict]:
    frames: dict[int, dict] = {}
    with gzip.open(tracking_file, "rt", encoding="utf-8") as handle:
        for line in handle:
            record = json.loads(line)
            index = record.get("frameIdx")
            if index in wanted:
                frames[index] = record
    return frames


def family_of(catch_and_shoot: bool, complex_shot_type: str | None) -> str:
    if catch_and_shoot:
        return "catch-and-shoot"
    if complex_shot_type in FAMILY_DRIBBLE_TYPES:
        return "dribble-created"
    return "other"


def build_jumper_dataset(source_dir: Path, tracking_dir: Path) -> pd.DataFrame:
    """One row per jump shot across every game: distance/recovery at 0.4/0.5/0.8 s leads, onset,
    contest label, and closeout join -- everything `RESULTS_TABLE.md` and the pressure-category
    table are computed from."""
    rows = []
    for game_id in list_games(source_dir):
        bundle = event_bundle(source_dir, game_id)
        shots = pd.DataFrame(bundle["shots"])
        jumpers = shots[shots.shotType.eq("jumper")].copy()
        chances = pd.DataFrame(bundle["chances"]).set_index("id")
        closeouts = pd.DataFrame(bundle["closeouts"]).set_index("touchId") if bundle["closeouts"] else None

        wanted: set[int] = set()
        for shot in jumpers.itertuples():
            release = int(shot.startFrame)
            wanted.update(range(release - PRE_FRAMES, release + 1))
        frames = frames_for_game(tracking_dir / f"{game_id}_tracking_data.jsonl.gz", wanted)

        for shot in jumpers.itertuples():
            release = int(shot.startFrame)
            chance = chances.loc[shot.chanceId] if shot.chanceId in chances.index else None
            defenders = set(chance["defPlayerIds"]) if chance is not None else set()
            trace = build_trace(shot.id, shot.shooterId, release, frames, defenders)
            closeout = None
            if closeouts is not None and isinstance(shot.touchId, str) and shot.touchId in closeouts.index:
                closeout = closeouts.loc[shot.touchId]
                if isinstance(closeout, pd.DataFrame):
                    closeout = closeout.iloc[0]
            rows.append(
                {
                    "gameId": game_id,
                    "shotId": shot.id,
                    "shooterId": shot.shooterId,
                    "family": family_of(bool(shot.catchAndShoot), shot.complexShotType),
                    "contestLevel": shot.contestLevel,
                    "contested": shot.contested,
                    "d_rel": trace.distance_at_release,
                    "d_m04": trace.distance_at_lead_seconds(0.4),
                    "d_m05": trace.distance_at_lead_seconds(0.5),
                    "d_m08": trace.distance_at_lead_seconds(0.8),
                    "d_onset": trace.distance_at_onset,
                    "onset_lead_s": trace.onset_lead_seconds,
                    "has_closeout": closeout is not None,
                    "co_touchDistance": float(closeout["touchDistance"]) if closeout is not None else None,
                    "co_endDistance": float(closeout["endDistance"]) if closeout is not None else None,
                    "distance_trace": trace.distance,
                    "height_trace": trace.height,
                }
            )
    frame = pd.DataFrame(rows)
    frame["R04"] = frame.d_m04 - frame.d_rel
    frame["R05"] = frame.d_m05 - frame.d_rel
    frame["R08"] = frame.d_m08 - frame.d_rel
    frame["Ron"] = frame.d_onset - frame.d_rel
    return frame
