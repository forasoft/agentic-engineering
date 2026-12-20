import os
import random

import pytest

from mediakit import config
from mediakit.errors import (FrameOrderError, FrameSizeMismatchError, InvalidFrameError,
                             InvalidRtpValueError, InvalidTimeValueError, MediaError,
                             NoFramesError)
from mediakit.freeze import _SadKernel, detect_freezes

N = 64
TICK = 3000  # 30 fps @ 90 kHz = 33 333 µs


def plane(v, n=N):
    return bytes([v]) * n


def track(planes, ts0=1000, step=TICK):
    return [((ts0 + i * step) % 2**32, p) for i, p in enumerate(planes)]


def test_sad_kernel_matches_reference():
    rng = random.Random(1)
    k = _SadKernel(500)
    for _ in range(50):
        a = bytes(rng.randrange(256) for _ in range(500))
        b = bytes(rng.randrange(256) for _ in range(500))
        assert k.sad(k.spread(a), k.spread(b)) == sum(abs(x - y) for x, y in zip(a, b))
    assert k.sad(k.spread(plane(255, 500)), k.spread(plane(0, 500))) == 255 * 500
    assert k.sad(k.spread(plane(0, 500)), k.spread(plane(255, 500))) == 255 * 500


def test_no_freeze_when_every_frame_changes():
    assert detect_freezes(track([plane(i * 10) for i in range(20)])) == []


def test_single_freeze_reported_with_start_and_duration():
    # frames 0..2 moving, 3..20 identical (17 intervals = 566 667 µs), 21 moving
    planes = [plane(0), plane(10), plane(20)] + [plane(50)] * 18 + [plane(90)]
    assert detect_freezes(track(planes)) == [(100_000, 566_667)]


def test_freeze_at_end_of_list():
    planes = [plane(0)] + [plane(50)] * 16  # 15 intervals = 500 000 µs exactly
    assert detect_freezes(track(planes)) == [(33_333, 500_000)]


def test_threshold_is_inclusive_and_short_freezes_dropped():
    planes = [plane(50)] * 16  # exactly 500 ms
    assert detect_freezes(track(planes)) == [(0, 500_000)]
    assert detect_freezes(track(planes[:15])) == []  # 466 667 µs


def test_mean_abs_diff_threshold_is_le_one():
    base = bytes([100]) * N
    almost = bytes([101]) * N                       # mean diff exactly 1.0 -> same
    over = bytes([101]) * (N - 1) + bytes([102])   # mean diff > 1.0 -> different
    assert detect_freezes(track([base, almost]), min_freeze_us=0) == [(0, 33_333)]
    assert detect_freezes(track([base, over]), min_freeze_us=0) == []
    # noise around a still image (small +/-1 changes) still counts as frozen
    assert detect_freezes(track([base, almost, base, almost]), min_freeze_us=0) == [(0, 100_000)]


def test_multiple_freezes():
    planes = [plane(1)] * 20 + [plane(100)] + [plane(200)] * 20
    assert detect_freezes(track(planes)) == [(0, 633_333), (700_000, 633_333)]


def test_rtp_timestamp_wrap():
    planes = [plane(0)] + [plane(7)] * 31
    frames = track(planes, ts0=2**32 - 5 * TICK)
    assert detect_freezes(frames) == [(33_333, 1_000_000)]


def test_default_read_from_config_at_call_time(monkeypatch):
    planes = [plane(5)] * 4  # 100 ms
    assert detect_freezes(track(planes)) == []
    monkeypatch.setattr(config, "FREEZE_MIN_US", 100_000)
    assert detect_freezes(track(planes)) == [(0, 100_000)]
    assert detect_freezes(track(planes), min_freeze_us=200_000) == []


def test_single_frame_has_no_freeze():
    assert detect_freezes([(0, plane(1))], min_freeze_us=0) == []


def test_production_size_random_frames():
    size = 320 * 180
    a, b = os.urandom(size), os.urandom(size)
    frames = track([a, b] * 3 + [b] * 20)
    assert detect_freezes(frames) == [(166_667, 666_667)]


@pytest.mark.parametrize("frames, exc", [
    ([], NoFramesError),
    (None, InvalidFrameError),
    ([(0, plane(1)), (TICK, plane(1, N + 1))], FrameSizeMismatchError),
    ([(0, b"")], InvalidFrameError),
    ([(0, "abc")], InvalidFrameError),
    ([[0, plane(1)]], InvalidFrameError),
    ([(0, plane(1), 3)], InvalidFrameError),
    ([(-1, plane(1))], InvalidRtpValueError),
    ([(2**32, plane(1))], InvalidRtpValueError),
    ([(True, plane(1))], InvalidRtpValueError),
    ([(1.5, plane(1))], InvalidRtpValueError),
    ([(TICK, plane(1)), (0, plane(1))], FrameOrderError),
])
def test_invalid_frames(frames, exc):
    with pytest.raises(exc) as ei:
        detect_freezes(frames)
    assert isinstance(ei.value, MediaError)
    assert not isinstance(ei.value, (ValueError, TypeError))


@pytest.mark.parametrize("bad", [-1, 0.5, True, "500000"])
def test_invalid_min_freeze(bad):
    with pytest.raises(InvalidTimeValueError):
        detect_freezes(track([plane(1)] * 3), min_freeze_us=bad)
