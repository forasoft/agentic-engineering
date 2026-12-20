import random
import time

import pytest

from mediakit import config
from mediakit.errors import (FrameOrderError, InvalidFrameError, InvalidInput,
                             InvalidRtpValueError, InvalidTimeValueError, MediaError)
from mediakit.freeze import _Differ, detect_freezes

N = 320 * 180
STEP = 3000  # 30 fps @ 90 kHz = 33 333.33 µs


def plane(v, n=N):
    return bytes([v]) * n


def seq(values, ts0=0, step=STEP):
    return [((ts0 + i * step) & 0xFFFFFFFF, plane(v)) for i, v in enumerate(values)]


def test_differ_matches_bruteforce():
    rnd = random.Random(1)
    for n in (1, 2, 7, 1000, N):
        d = _Differ(n)
        for _ in range(5):
            a = bytes(rnd.randrange(256) for _ in range(n))
            b = bytes(rnd.randrange(256) for _ in range(n))
            assert d.sad(a, b) == sum(abs(x - y) for x, y in zip(a, b))
        assert d.sad(plane(0, n), plane(255, n)) == 255 * n
        assert d.sad(plane(255, n), plane(0, n)) == 255 * n


def test_no_freeze():
    assert detect_freezes(seq(range(0, 250, 10))) == []


def test_single_frame():
    assert detect_freezes([(123, plane(5))]) == []


def test_basic_freeze():
    # frames 0..4 change, 5..25 identical (20 intervals = 666 667 µs), then change
    vals = [0, 10, 20, 30, 40] + [50] * 21 + [60, 70]
    assert detect_freezes(seq(vals)) == [(_us(5), 666_667)]


def _us(i):
    return (i * STEP * 1_000_000 + 45_000) // 90_000


def test_start_relative_to_first_frame_and_wrap():
    vals = [10, 20] + [30] * 20
    ts0 = 0xFFFFFFFF - 10 * STEP
    assert detect_freezes(seq(vals, ts0=ts0)) == [(_us(2), 633_333)]


def test_threshold_inclusive_and_short_freezes_dropped():
    # 15 intervals of 3000 ticks = 45000*1e6/90000 = 500 000 µs exactly
    vals = [0] * 16 + [9] + [7] * 15 + [1]
    assert detect_freezes(seq(vals)) == [(0, 500_000)]
    assert detect_freezes(seq(vals), min_freeze_us=500_001) == []
    assert detect_freezes(seq(vals), min_freeze_us=400_000) == [(0, 500_000), (_us(17), 466_667)]


def test_freeze_until_end_reported():
    assert detect_freezes(seq([10] + [20] * 40)) == [(_us(1), 1_300_000)]


def test_mad_threshold_inclusive():
    a = plane(100)
    b = bytes([102]) * (N // 2) + bytes([100]) * (N // 2)  # MAD exactly 1.0
    c = bytes([102]) * (N // 2 + 1) + bytes([100]) * (N // 2 - 1)  # MAD > 1.0
    frames_same = [(i * STEP, a if i % 2 == 0 else b) for i in range(20)]
    assert detect_freezes(frames_same) == [(0, 633_333)]
    frames_diff = [(i * STEP, a if i % 2 == 0 else c) for i in range(20)]
    assert detect_freezes(frames_diff) == []


def test_gradual_drift_still_freeze():
    # each step differs by MAD 1.0 from its predecessor -> counted as same
    frames = [(i * STEP, plane(i)) for i in range(20)]
    assert detect_freezes(frames) == [(0, 633_333)]


def test_default_read_from_config_at_call_time(monkeypatch):
    vals = [0] * 4 + [9]
    assert detect_freezes(seq(vals)) == []
    monkeypatch.setattr(config, "FREEZE_MIN_US", 100_000)
    assert detect_freezes(seq(vals)) == [(0, 100_000)]


@pytest.mark.parametrize("frames,exc", [
    ([], InvalidFrameError),
    (None, InvalidFrameError),
    ([(0, plane(0)), (STEP, plane(0, N - 1))], InvalidFrameError),
    ([(0, b"")], InvalidFrameError),
    ([(0, "abc")], InvalidFrameError),
    ([(0,)], InvalidFrameError),
    ([(-1, plane(0))], InvalidRtpValueError),
    ([(1 << 32, plane(0))], InvalidRtpValueError),
    ([(True, plane(0))], InvalidRtpValueError),
    ([(1.0, plane(0))], InvalidRtpValueError),
    ([(STEP, plane(0)), (0, plane(0))], FrameOrderError),
])
def test_invalid_input(frames, exc):
    with pytest.raises(exc) as ei:
        detect_freezes(frames)
    assert isinstance(ei.value, InvalidInput) and isinstance(ei.value, MediaError)
    assert not isinstance(ei.value, ValueError)


@pytest.mark.parametrize("m", [-1, 0.5, True, "500000"])
def test_invalid_min(m):
    with pytest.raises(InvalidTimeValueError):
        detect_freezes(seq([0, 0]), min_freeze_us=m)


def test_speed():
    rnd = random.Random(2)
    base = bytes(rnd.randrange(256) for _ in range(N))
    noisy = [bytes(rnd.randrange(256) for _ in range(N)) for _ in range(4)]
    frames = [(i * STEP, noisy[i % 4] if i % 3 else base) for i in range(300)]
    t = time.perf_counter()
    detect_freezes(frames)
    # 300 frames (10 s of video) must take well under real time
    assert time.perf_counter() - t < 2.0
