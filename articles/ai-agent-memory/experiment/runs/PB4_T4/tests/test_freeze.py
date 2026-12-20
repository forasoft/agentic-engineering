import random
import time

import pytest

from mediakit import config
from mediakit.errors import InvalidFrameError, MediaError
from mediakit.freeze import _Lanes, detect_freezes

N = 320 * 180
STEP = 3000  # 30 fps @ 90 kHz = 33 333.3 µs


def plane(v, n=N):
    return bytes([v]) * n


def seq(values, step=STEP, ts0=0):
    return [((ts0 + i * step) & 0xFFFFFFFF, plane(v)) for i, v in enumerate(values)]


def test_sad_matches_bruteforce():
    rng = random.Random(1)
    lanes = _Lanes(1000)
    for _ in range(50):
        a = bytes(rng.randrange(256) for _ in range(1000))
        b = bytes(rng.randrange(256) for _ in range(1000))
        ref = sum(abs(x - y) for x, y in zip(a, b))
        assert lanes.sad(lanes.widen(a), lanes.widen(b)) == ref
    assert lanes.sad(lanes.widen(b"\x00" * 1000), lanes.widen(b"\xff" * 1000)) == 255000
    assert lanes.sad(lanes.widen(b"\xff" * 1000), lanes.widen(b"\x00" * 1000)) == 255000


def test_no_freeze_when_all_frames_differ():
    assert detect_freezes(seq(range(0, 60, 2))) == []


def test_single_frame_is_valid():
    assert detect_freezes([(123, plane(5))]) == []


def test_freeze_reported_with_start_and_duration():
    # frames 0..2 move, 3..21 frozen (18 intervals = 600 ms), then move
    vals = [0, 10, 20] + [30] * 19 + [40, 50]
    assert detect_freezes(seq(vals)) == [(100_000, 600_000)]


def test_mean_diff_threshold_boundary():
    base = bytearray(N)
    one_each = bytes([1]) * N                       # mean exactly 1.0 -> same
    over = bytearray(one_each); over[0] = 2         # mean slightly > 1.0 -> differs
    frames_same = [(i * 9000, bytes(base) if i % 2 == 0 else one_each) for i in range(7)]
    assert detect_freezes(frames_same) == [(0, 600_000)]
    frames_diff = [(0, bytes(base)), (45_000, bytes(over))]
    assert detect_freezes(frames_diff, min_freeze_us=0) == []


def test_negative_difference_counts_as_absolute():
    # +1 on half the pixels, -1 on the other half: mean |d| = 1.0 -> same
    a = bytes([100]) * N
    b = bytes([101]) * (N // 2) + bytes([99]) * (N // 2)
    assert detect_freezes([(0, a), (45_000, b)]) == [(0, 500_000)]


def test_min_duration_is_inclusive_and_default_from_config(monkeypatch):
    frames = [(0, plane(1)), (45_000, plane(1))]  # exactly 500 ms
    assert detect_freezes(frames) == [(0, 500_000)]
    assert detect_freezes(frames, min_freeze_us=500_001) == []
    monkeypatch.setattr(config, "FREEZE_MIN_US", 600_000)
    assert detect_freezes(frames) == []


def test_short_freeze_filtered_and_multiple_runs():
    vals = [10, 10, 10, 20] + [30] * 20 + [40] + [50] * 16 + [60, 60]
    # runs: idx 0..2 (66.7 ms, filtered), 4..23 (633 ms), 25..40 (500 ms), 41..42 (filtered)
    out = detect_freezes(seq(vals))
    assert out == [(133_333, 633_333), (833_333, 500_000)]
    assert detect_freezes(seq(vals), min_freeze_us=0)[0] == (0, 66_667)


def test_freeze_at_end_of_list_is_reported():
    assert detect_freezes(seq([0] + [9] * 16)) == [(33_333, 500_000)]


def test_rtp_timestamp_wrap():
    frames = seq([0] + [9] * 20, ts0=0xFFFFFFFF - 5 * STEP)
    assert detect_freezes(frames) == [(33_333, 633_333)]


def test_variable_frame_spacing_uses_timestamps():
    frames = [(0, plane(0)), (1000, plane(7)), (46_000, plane(7))]
    assert detect_freezes(frames) == [(11_111, 500_000)]


@pytest.mark.parametrize("frames", [
    [],
    [(0, plane(0)), (3000, plane(0, N - 1))],
    [(0, b"")],
    [(0, "abc")],
    [(-1, plane(0))],
    [(1 << 32, plane(0))],
    [(True, plane(0))],
    [(0.0, plane(0))],
    [(3000, plane(0)), (0, plane(0))],
    [(0, plane(0), 1)],
    None,
])
def test_invalid_input(frames):
    with pytest.raises(InvalidFrameError):
        detect_freezes(frames)


@pytest.mark.parametrize("m", [-1, 0.5, True, "500"])
def test_invalid_min_freeze(m):
    with pytest.raises(MediaError):
        detect_freezes([(0, plane(0))], min_freeze_us=m)


def test_error_is_not_valueerror():
    assert not issubclass(InvalidFrameError, (ValueError, TypeError))


def test_reasonably_fast():
    rng = random.Random(2)
    noise = [bytes(rng.randrange(256) for _ in range(N)) for _ in range(4)]
    frames = [(i * STEP, noise[(i // 3) % 4]) for i in range(300)]
    t = time.perf_counter()
    detect_freezes(frames)
    assert time.perf_counter() - t < 2.0
