import random
import time

import pytest

from mediakit import config
from mediakit.errors import (FrameOrderError, InvalidFrameError, InvalidTimeValueError,
                             MediaError)
from mediakit.freeze import _Packer, _plain_sad, detect_freezes

N = 320 * 180
TICK = 3000  # 30 fps at 90 kHz = 33 333 us


def plane(v, n=16):
    return bytes([v]) * n


def seq(values, step=TICK, ts0=0):
    return [((ts0 + i * step) & 0xFFFFFFFF, plane(v)) for i, v in enumerate(values)]


# --- SAD kernel --------------------------------------------------------------

@pytest.mark.parametrize("seed", range(20))
def test_packed_sad_matches_reference(seed):
    rng = random.Random(seed)
    n = rng.choice([1, 2, 3, 7, 64, 1001, N])
    a = bytes(rng.choice([0, 255, rng.randrange(256)]) for _ in range(n))
    b = bytes(rng.choice([0, 255, rng.randrange(256)]) for _ in range(n))
    p = _Packer(n)
    assert p.sad(p.pack(a), p.pack(b)) == _plain_sad(a, b)


def test_packed_sad_extremes():
    n = N
    p = _Packer(n)
    assert p.sad(p.pack(plane(255, n)), p.pack(plane(0, n))) == 255 * n
    assert p.sad(p.pack(plane(0, n)), p.pack(plane(255, n))) == 255 * n


# --- freeze detection ----------------------------------------------------------

def test_no_freeze_when_every_frame_differs():
    assert detect_freezes(seq([0, 10, 20, 30, 40, 50])) == []


def test_single_frame_is_valid_and_has_no_freeze():
    assert detect_freezes([(0, plane(1))]) == []


def test_freeze_reported_with_start_relative_to_first_frame():
    # frames 2..20 identical: duration = 18 frames * 3000 ticks = 600 ms
    vals = [0, 50] + [100] * 19 + [200]
    assert detect_freezes(seq(vals, ts0=123_456)) == [(66_667, 600_000)]


def test_freeze_running_to_end_of_list():
    vals = [0] + [100] * 20
    assert detect_freezes(seq(vals)) == [(33_333, 633_333)]


def test_threshold_is_inclusive_and_default_is_500ms():
    # 4500-tick steps: 10 steps = 500 ms exactly
    exact = seq([7] * 11, step=4500)
    assert detect_freezes(exact) == [(0, 500_000)]
    short = seq([7] * 10, step=4500)  # 450 ms
    assert detect_freezes(short) == []


def test_explicit_min_and_multiple_freezes():
    vals = [1, 1, 1, 9, 9, 50, 50, 50, 50]
    assert detect_freezes(seq(vals), min_freeze_us=0) == [
        (0, 66_667), (100_000, 33_333), (166_667, 100_000)]
    assert detect_freezes(seq(vals), min_freeze_us=70_000) == [(166_667, 100_000)]


def test_default_read_from_config_at_call_time(monkeypatch):
    monkeypatch.setattr(config, "FREEZE_MIN_US", 60_000)
    assert detect_freezes(seq([1, 1, 1, 9])) == [(0, 66_667)]


def test_mean_abs_diff_boundary():
    n = 100
    base = bytes(n)
    exactly_one = bytes([2]) * 50 + bytes(50)          # SAD 100 -> mean 1.0: same
    just_over = bytes([2]) * 50 + bytes([1]) + bytes(49)  # SAD 101 -> mean 1.01
    f = [(0, base), (45_000, exactly_one)]
    assert detect_freezes(f) == [(0, 500_000)]
    f = [(0, base), (45_000, just_over)]
    assert detect_freezes(f) == []


def test_mixed_signs_cancel_in_sum_but_not_in_sad():
    # sums equal (lower-bound shortcut passes) but SAD = 2n -> different
    n = 100
    a = bytes([10, 12]) * (n // 2)
    b = bytes([12, 10]) * (n // 2)
    assert detect_freezes([(0, a), (90_000, b)], min_freeze_us=0) == []


def test_drift_is_compared_to_predecessor_not_run_start():
    # each frame +1 from the previous: every step is "same", the run continues
    n = 10
    frames = [(i * 9000, bytes([i]) * n) for i in range(10)]
    assert detect_freezes(frames) == [(0, 900_000)]


def test_rtp_timestamp_wrap():
    vals = [5] * 20
    frames = seq(vals, ts0=0xFFFFFFFF - 10 * TICK)
    assert detect_freezes(frames) == [(0, 633_333)]


def test_bytearray_planes_accepted():
    frames = [(i * 9000, bytearray(4)) for i in range(7)]
    assert detect_freezes(frames) == [(0, 600_000)]


# --- invalid input -----------------------------------------------------------

@pytest.mark.parametrize("bad", [
    [],
    None,
    [(0, b"")],
    [(0, b"\x00" * 4), (3000, b"\x00" * 5)],
    [(0, "abcd")],
    [(True, b"\x00")],
    [(-1, b"\x00")],
    [(1 << 32, b"\x00")],
    [(0.0, b"\x00")],
    [[0, b"\x00"]],
    [(0, b"\x00", 1)],
])
def test_invalid_frames(bad):
    with pytest.raises(InvalidFrameError):
        detect_freezes(bad)


def test_backwards_timestamp():
    with pytest.raises(FrameOrderError):
        detect_freezes([(3000, plane(1)), (0, plane(1))])


@pytest.mark.parametrize("bad", [-1, 0.5, True, "500000"])
def test_invalid_min(bad):
    with pytest.raises(InvalidTimeValueError):
        detect_freezes(seq([1, 1]), min_freeze_us=bad)


def test_errors_are_media_errors_not_value_errors():
    with pytest.raises(MediaError):
        detect_freezes([])
    assert not issubclass(InvalidFrameError, ValueError)


# --- performance smoke -------------------------------------------------------

def test_full_size_frames_reasonably_fast():
    rng = random.Random(1)
    moving = [bytes(rng.randrange(256) for _ in range(N)) for _ in range(3)]
    frames = []
    for i in range(300):  # 10 s of 320x180 video, every comparison needs full SAD
        frames.append((i * TICK, moving[i % 3]))
    t = time.perf_counter()
    assert detect_freezes(frames) == []
    assert time.perf_counter() - t < 3.0
