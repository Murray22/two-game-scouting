#!/usr/bin/env python3
"""Draw the two-second nearest-defender and ball-height trace for one shot, so a reviewer can see
the object `shot_trace.build_trace` produces in thirty seconds.

    .venv/bin/python scripts/demo.py shot-114099-4-126
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from basketball_shot_trace.config import OUTPUTS_DIR, SOURCE_DIR, TRACKING_DIR  # noqa: E402
from basketball_shot_trace.dataset import event_bundle, list_games  # noqa: E402
from basketball_shot_trace.shot_trace import PRE_FRAMES, build_trace  # noqa: E402


def find_shot(shot_id: str) -> tuple[int, pd.Series]:
    for game_id in list_games(SOURCE_DIR):
        shots = pd.DataFrame(event_bundle(SOURCE_DIR, game_id)["shots"])
        match = shots[shots.id.eq(shot_id)]
        if len(match):
            return game_id, match.iloc[0]
    raise SystemExit(f"shot {shot_id!r} not found in any acquired game")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("shot_id")
    args = parser.parse_args()

    game_id, shot = find_shot(args.shot_id)
    chances = pd.DataFrame(event_bundle(SOURCE_DIR, game_id)["chances"]).set_index("id")
    chance = chances.loc[shot.chanceId] if shot.chanceId in chances.index else None
    defenders = set(chance["defPlayerIds"]) if chance is not None else set()

    release = int(shot.startFrame)
    wanted = set(range(release - PRE_FRAMES, release + 1))
    frames: dict[int, dict] = {}
    with gzip.open(TRACKING_DIR / f"{game_id}_tracking_data.jsonl.gz", "rt", encoding="utf-8") as handle:
        for line in handle:
            record = json.loads(line)
            if record.get("frameIdx") in wanted:
                frames[record["frameIdx"]] = record

    trace = build_trace(args.shot_id, shot.shooterId, release, frames, defenders)
    print(f"shot {args.shot_id}, game {game_id}, shooter {shot.shooterId}, family input: catchAndShoot={shot.catchAndShoot} complexShotType={shot.complexShotType}")
    print(f"distance at release: {trace.distance_at_release}")
    print(f"distance at 0.5 s before release: {trace.distance_at_lead_seconds(0.5)}")
    print(f"ball-height onset index: {trace.onset_index} (lead {trace.onset_lead_seconds} s), distance there: {trace.distance_at_onset}")

    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    t = np.linspace(-2, 0, len(trace.distance))
    fig, axes = plt.subplots(2, 1, figsize=(6, 6), constrained_layout=True, sharex=True)
    axes[0].plot(t, trace.distance, color="#264653")
    axes[0].axvline(-0.5, color="#111", ls=":", label="fixed 0.5 s lead")
    if trace.onset_lead_seconds is not None:
        axes[0].axvline(-trace.onset_lead_seconds, color="#e76f51", ls="--", label="ball-height onset")
    axes[0].set(ylabel="nearest-defender distance (ft)", title=f"{args.shot_id}")
    axes[0].legend(fontsize=8)
    axes[1].plot(t, trace.height, color="#e76f51")
    axes[1].axvline(-0.5, color="#111", ls=":")
    axes[1].set(xlabel="seconds before release", ylabel="ball height (ft)")
    out_path = OUTPUTS_DIR / f"demo_{args.shot_id}.png"
    fig.savefig(out_path, dpi=170)
    plt.close(fig)
    print(f"wrote {out_path}")


if __name__ == "__main__":
    main()
