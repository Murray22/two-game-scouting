import math

from basketball_shot_trace.shot_trace import (
    FRAMES_PER_SECOND,
    PRE_FRAMES,
    ball_height_onset_index,
    build_trace,
    nearest_defender_distance,
    point_distance,
)


def test_point_distance_is_euclidean():
    assert math.isclose(point_distance((0.0, 0.0), (3.0, 4.0)), 5.0)


def test_nearest_defender_distance_picks_closest():
    result = nearest_defender_distance((0.0, 0.0), {1: (10.0, 0.0), 2: (3.0, 4.0)})
    assert result == (2, 5.0)


def test_nearest_defender_distance_with_no_defenders_is_none():
    assert nearest_defender_distance((0.0, 0.0), {}) is None


def test_ball_height_onset_index_finds_sustained_rise():
    heights = [1.0] * 10 + [1.0, 1.1, 1.3, 1.6, 2.0, 2.5]
    index = ball_height_onset_index(heights)
    assert index == 10


def test_ball_height_onset_index_ignores_short_bumps():
    heights = [1.0] * 20
    heights[5] = 1.2  # a single-step bump, not a sustained rise
    assert ball_height_onset_index(heights) is None


def test_ball_height_onset_index_is_none_with_a_gap():
    heights = [1.0, 1.1, None, 1.3, 1.4]
    assert ball_height_onset_index(heights) is None


def test_build_trace_fills_missing_frames_with_none():
    release = 1000
    frames = {
        release: {
            "homePlayers": [{"playerId": 1, "xyz": [0.0, 0.0, 0.0]}],
            "awayPlayers": [{"playerId": 2, "xyz": [5.0, 0.0, 0.0]}],
            "ball": {"xyz": [0.0, 0.0, 9.0]},
        }
    }
    trace = build_trace("shot-1", 1, release, frames, defender_ids={2})
    assert len(trace.distance) == PRE_FRAMES + 1
    assert trace.distance[-1] == 5.0
    assert trace.distance[0] is None  # frame release-PRE_FRAMES was never provided
    assert trace.distance_at_release == 5.0


def test_distance_at_lead_seconds_uses_frame_rate():
    release = 1000
    frames = {release - int(0.5 * FRAMES_PER_SECOND): {"homePlayers": [{"playerId": 1, "xyz": [0.0, 0.0, 0.0]}], "awayPlayers": [{"playerId": 2, "xyz": [7.0, 0.0, 0.0]}]}}
    trace = build_trace("shot-2", 1, release, frames, defender_ids={2})
    assert trace.distance_at_lead_seconds(0.5) == 7.0
