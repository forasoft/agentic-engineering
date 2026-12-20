import time

import pytest

from mediakit import config
from mediakit.errors import InvalidInput, MediaError
from mediakit.freeze import detect_freezes

N = 320 * 180
STEP = 3000  # 90 kHz ticks per frame at 30 fps (33_333 us)


def plane(v):
    return bytes([v]) * N


def track(values, ts0=0, step=STEP):
    return [((ts0 + k * step) & 0xFFFFFFFF, plane(v) if isinstance(v, int) else v)
            for k, v in enumerate(values)]


def test_no_freeze():
    assert detect_freezes(track(range(0, 80, 2))) == []


def test_single_frame():
    assert detect_freezes(track([5])) == []


def test_basic_freeze_and_start_offset():
    # frames 0..4 moving, 5..25 identical (20 intervals = 666.667 ms), then moving
    vals = [0, 2, 4, 6, 8] + [100] * 21 + [150, 160]
    assert detect_freezes(track(vals)) == [(166_667, 666_667)]


def test_whole_track_frozen():
    assert detect_freezes(track([7] * 31)) == [(0, 1_000_000)]


def test_default_threshold_inclusive():
    # exactly 500 ms: 15 intervals of 3000 ticks = 45000 ticks = 500_000 us
    assert detect_freezes(track([1] * 16 + [50])) == [(0, 500_000)]
    assert detect_freezes(track([1] * 15 + [50])) == []


def test_custom_min_and_zero():
    vals = [1, 1, 3, 5, 5, 5]
    assert detect_freezes(track(vals), min_freeze_us=0) == [(0, 33_333), (100_000, 66_667)]
    assert detect_freezes(track(vals), min_freeze_us=50_000) == [(100_000, 66_667)]


def test_default_read_from_config_at_call_time(monkeypatch):
    monkeypatch.setattr(config, "FREEZE_MIN_US", 60_000)
    assert detect_freezes(track([1, 1, 3, 5, 5, 5])) == [(100_000, 66_667)]


def test_mad_threshold_boundary():
    a = plane(10)
    exactly_one = bytes([11]) * N            # MAD == 1.0 -> same
    slightly_more = bytes([11]) * (N - 1) + bytes([12])  # MAD > 1.0 -> different
    big_local = bytes([10]) * (N - 1) + bytes([255])     # tiny MAD, same
    assert detect_freezes(track([a, exactly_one] * 1 + [plane(200)]), min_freeze_us=0) == [(0, 33_333)]
    assert detect_freezes(track([a, slightly_more]), min_freeze_us=0) == []
    assert detect_freezes(track([a, big_local]), min_freeze_us=0) == [(0, 33_333)]


def test_negative_difference_counts_as_absolute():
    assert detect_freezes(track([plane(12), plane(10)]), min_freeze_us=0) == []


def test_gradual_drift_is_one_run():
    # each step differs by 1 (same as predecessor) even though ends differ a lot
    assert detect_freezes(track(list(range(0, 20))), min_freeze_us=0) == [(0, 633_333)]


def test_rtp_wraparound():
    fr = track([9] * 20 + [99], ts0=0xFFFFFFFF - 10 * STEP)
    assert detect_freezes(fr) == [(0, 633_333)]


def test_irregular_timestamps_use_rtp_time():
    fr = [(0, plane(1)), (1000, plane(4)), (91000, plane(4)), (92000, plane(7))]
    assert detect_freezes(fr) == [(11_111, 1_000_000)]


def test_long_run_after_many_moving_frames():
    # freeze spans frames 250..279 after a long stretch of motion
    vals = [(v * 2) % 254 for v in range(250)] + [3] * 30 + [200]
    assert detect_freezes(track(vals)) == [(8_333_333, 966_667)]


@pytest.mark.parametrize("frames", [
    [],
    [(0, plane(1)), (STEP, b"\x00" * (N - 1))],
    [(0, b""), (STEP, b"")],
    [(0, "abc")],
    [(0.0, plane(1))],
    [(True, plane(1))],
    [(-1, plane(1))],
    [(1 << 32, plane(1))],
    [(0, plane(1), 3)],
    [(STEP, plane(1)), (0, plane(1))],
])
def test_invalid_input(frames):
    with pytest.raises(InvalidInput):
        detect_freezes(frames)


@pytest.mark.parametrize("m", [-1, 0.5, True, "500"])
def test_invalid_min(m):
    with pytest.raises(InvalidInput):
        detect_freezes(track([1, 1]), min_freeze_us=m)


def test_errors_are_media_errors_not_valueerror():
    with pytest.raises(MediaError):
        detect_freezes([])
    assert not issubclass(InvalidInput, ValueError)


def test_bytearray_accepted():
    assert detect_freezes([(0, bytearray(plane(1))), (45000, bytearray(plane(1)))]) == [(0, 500_000)]


def test_performance_10_minutes():
    # 18_000 frames at 320x180 (~10 min of 30 fps); must stay well within budget
    import os
    blobs = [os.urandom(N) for _ in range(4)]
    fr = [(k * STEP, blobs[(k // 100) % 4]) for k in range(18_000)]
    t = time.perf_counter()
    res = detect_freezes(fr)
    assert time.perf_counter() - t < 10
    assert len(res) == 180 and res[0] == (0, 3_300_000)
