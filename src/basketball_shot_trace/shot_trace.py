"""Pure geometry: nearest-defender distance and ball height over the two seconds before a jump shot.

Works on raw SkillCorner 25 Hz tracking frames (one dict per frame, keyed by frame index) and the
shot's own defending-player set; does not fetch, cache, or know about any single game's file layout
-- see `scripts/acquire_data.py` and `scripts/build.py` for how frames are loaded and fed in.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence

FRAMES_PER_SECOND = 25
PRE_FRAMES = 2 * FRAMES_PER_SECOND  # a fixed 2.0 s window before release, at 25 Hz


def player_positions(frame: dict) -> dict[int, tuple[float, float]]:
    """player_id -> (x, y) in feet for every tracked player in one raw frame."""
    players = (frame.get("homePlayers") or []) + (frame.get("awayPlayers") or [])
    return {p["playerId"]: (float(p["xyz"][0]), float(p["xyz"][1])) for p in players if p.get("xyz")}


def point_distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def nearest_defender_distance(shooter: tuple[float, float], defenders: dict[int, tuple[float, float]]) -> tuple[int, float] | None:
    """The defending player closest to the shooter, and that distance in feet."""
    if not defenders:
        return None
    player_id, position = min(defenders.items(), key=lambda item: point_distance(shooter, item[1]))
    return player_id, point_distance(shooter, position)


def ball_height(frame: dict) -> float | None:
    ball = frame.get("ball") or {}
    xyz = ball.get("xyz")
    return float(xyz[2]) if xyz and len(xyz) > 2 else None


def ball_height_onset_index(heights: Sequence[float | None], min_rise_frames: int = 3) -> int | None:
    """Index of the start of the final sustained ball-height rise before release, or None.

    A rise must have `min_rise_frames` consecutive positive steps, each exceeding a 0.05 ft
    measurement tolerance. Scanning forward and keeping the last qualifying run (rather than the
    first) prevents an earlier dribble or pass arc from becoming the anchor when a later
    gather-and-rise follows a plateau. Missing samples make the trace not computable, since
    interpolating across a gap could manufacture a rise that was not observed.
    """
    if len(heights) < min_rise_frames + 1 or any(h is None for h in heights):
        return None
    z = [float(h) for h in heights]
    tolerance = 0.05
    start: int | None = None
    candidate: int | None = None
    steps = 0
    for i in range(1, len(z)):
        if z[i] > z[i - 1] + tolerance:
            if steps == 0:
                candidate = i - 1
            steps += 1
            if steps >= min_rise_frames:
                start = candidate
        else:
            steps = 0
            candidate = None
    return start


@dataclass(frozen=True)
class ShotTrace:
    """One jump shot's nearest-defender distance and ball height for the 2 s before release.

    `distance`/`height`/`speed` run PRE_FRAMES+1 samples long, oldest first, ending at release
    (index -1 is the release frame itself). `onset_index` is where `ball_height_onset_index` found
    the shooting motion's ball-height rise to begin, if any -- distinct from the paper's fixed
    0.5 s-before-release lead, which is `distance[-13]` (12 frames back at 25 Hz).
    """

    shot_id: str
    shooter_id: int
    distance: list[float | None]
    height: list[float | None]
    speed: list[float | None]
    onset_index: int | None

    def distance_at_lead_seconds(self, lead_seconds: float) -> float | None:
        """Nearest-defender distance at a fixed lead before release (e.g. 0.5 -> 12 frames back)."""
        offset = round(lead_seconds * FRAMES_PER_SECOND)
        index = len(self.distance) - 1 - offset
        return self.distance[index] if 0 <= index < len(self.distance) else None

    @property
    def distance_at_release(self) -> float | None:
        return self.distance[-1]

    @property
    def distance_at_onset(self) -> float | None:
        return self.distance[self.onset_index] if self.onset_index is not None else None

    @property
    def onset_lead_seconds(self) -> float | None:
        if self.onset_index is None:
            return None
        return (len(self.distance) - 1 - self.onset_index) / FRAMES_PER_SECOND


def build_trace(
    shot_id: str,
    shooter_id: int,
    release_frame: int,
    frames_by_index: dict[int, dict],
    defender_ids: set[int],
) -> ShotTrace:
    """Assemble a `ShotTrace` from `PRE_FRAMES+1` raw frames ending at `release_frame`.

    A frame missing from `frames_by_index`, or one where the shooter is not tracked, contributes a
    None sample rather than a guessed one -- gaps are common in broadcast tracking and must stay
    visible to anything that reads the trace.
    """
    distance: list[float | None] = []
    height: list[float | None] = []
    speed: list[float | None] = []
    for frame_number in range(release_frame - PRE_FRAMES, release_frame + 1):
        frame = frames_by_index.get(frame_number)
        if frame is None:
            distance.append(None)
            height.append(None)
            speed.append(None)
            continue
        positions = player_positions(frame)
        shooter = positions.get(shooter_id)
        if shooter is None:
            distance.append(None)
            height.append(None)
            speed.append(None)
            continue
        defenders = {pid: pos for pid, pos in positions.items() if pid in defender_ids}
        nearest = nearest_defender_distance(shooter, defenders)
        distance.append(nearest[1] if nearest else None)
        height.append(ball_height(frame))
        players = (frame.get("homePlayers") or []) + (frame.get("awayPlayers") or [])
        shooter_record = next((p for p in players if p.get("playerId") == shooter_id), None)
        speed.append(float(shooter_record["speed"]) if shooter_record and shooter_record.get("speed") is not None else None)
    onset_index = ball_height_onset_index(height)
    return ShotTrace(shot_id=shot_id, shooter_id=shooter_id, distance=distance, height=height, speed=speed, onset_index=onset_index)
