import random

import pytest

from mediakit import config
from mediakit.errors import (FrameOrderError, FrameSizeMismatchError,
                             InvalidFramesError, InvalidTimeValueError,
                             MediaError)
from mediakit.freeze import _Lanes, detect_freezes

N = 320 * 180
TICK = 3000  # 30 fps @ 90 kHz = 33 333.3 µs


def plane(v, n=N):
    return bytes([v]) * n


def track(values, ts0=0, step=TICK, n=N):
    return [((ts0 + i * step) & 0xFFFFFFFF, plane(v, n)) for i, v in enumerate(values)]


def test_sad_matches_naive():
    rnd = random.Random(7)
    lanes = _Lanes(1000)
    for _ in range(30):
        a = rnd.randbytes(1000)
        b = bytes(max(0, min(255, x + rnd.randint(-255, 255))) for x in a)
        assert lanes.sad(lanes.widen(a), lanes.widen(b)) == sum(abs(x - y) for x, y in zip(a, b))
    assert lanes.sad(lanes.widen(plane(0, 1000)), lanes.widen(plane(255, 1000))) == 255_000


def test_no_freeze_when_every_frame_changes():
    assert detect_freezes(track(range(0, 200, 10))) == []


def test_single_frame_has_no_freeze():
    assert detect_freezes(track([5])) == []


def test_freeze_start_and_duration():
    # frames 3..18 identical: 15 intervals * 3000 ticks = 500 ms exactly
    vals = [0, 10, 20] + [30] * 16 + [40, 50]
    assert detect_freezes(track(vals)) == [(100_000, 500_000)]


def test_duration_is_at_least_threshold_inclusive_and_exclusive_below():
    vals = [0, 10] + [30] * 16 + [40]          # 15 intervals = 500 000 µs
    assert detect_freezes(track(vals)) == [(66_667, 500_000)]
    vals = [0, 10] + [30] * 15 + [40]          # 14 intervals = 466 667 µs
    assert detect_freezes(track(vals)) == []


def test_mean_abs_diff_boundary():
    a = plane(100)
    exactly_one = bytes([101]) * N              # mean diff 1.0 -> same
    b = bytearray(exactly_one); b[0] = 102     # mean diff slightly > 1.0
    fr = [(0, a), (45_000, exactly_one)]
    assert detect_freezes(fr) == [(0, 500_000)]
    assert detect_freezes([(0, a), (45_000, bytes(b))]) == []


def test_drift_chain_counts_each_pair_against_predecessor():
    # each step differs by mean 1.0 from predecessor -> one run, even though
    # first and last differ a lot
    vals = list(range(100, 120))
    assert detect_freezes(track(vals)) == [(0, 633_333)]


def test_freeze_at_end_and_multiple_freezes():
    vals = [0] * 20 + [50] + [100] * 30
    got = detect_freezes(track(vals))
    assert got == [(0, 633_333), (700_000, 966_667)]


def test_timestamp_wrap_and_random_start():
    vals = [0, 10] + [30] * 20
    base = detect_freezes(track(vals))
    assert detect_freezes(track(vals, ts0=0xFFFFFFFF - 4 * TICK)) == base


def test_irregular_timing_uses_rtp_ts():
    fr = [(1000, plane(1)), (1000 + 9000, plane(9)), (1000 + 99_000, plane(9))]
    assert detect_freezes(fr) == [(100_000, 1_000_000)]


def test_min_freeze_param_and_config_override(monkeypatch):
    vals = [0] + [7] * 4                          # 3 intervals = 100 000 µs
    assert detect_freezes(track(vals)) == []
    assert detect_freezes(track(vals), min_freeze_us=100_000) == [(33_333, 100_000)]
    monkeypatch.setattr(config, "FREEZE_MIN_US", 50_000)
    assert detect_freezes(track(vals)) == [(33_333, 100_000)]
    assert detect_freezes(track(vals), min_freeze_us=0) == [(33_333, 100_000)]


@pytest.mark.parametrize("bad", [[], (), None, "abc"])
def test_empty_or_non_list_invalid(bad):
    with pytest.raises(InvalidFramesError):
        detect_freezes(bad)


def test_different_sizes_invalid():
    fr = [(0, plane(1)), (3000, plane(1, N - 1))]
    with pytest.raises(FrameSizeMismatchError):
        detect_freezes(fr)


@pytest.mark.parametrize("fr", [
    [(0, b"")],
    [(0.0, plane(1, 4))],
    [(True, plane(1, 4))],
    [(-1, plane(1, 4))],
    [(1 << 32, plane(1, 4))],
    [(0, "abcd")],
    [(0, plane(1, 4), 3)],
    [[0, plane(1, 4)]],
])
def test_malformed_frames(fr):
    with pytest.raises(InvalidFramesError):
        detect_freezes(fr)


def test_backwards_timestamp_rejected():
    with pytest.raises(FrameOrderError):
        detect_freezes([(6000, plane(1, 4)), (3000, plane(1, 4))])


@pytest.mark.parametrize("bad", [0.5, True, -1, "500000"])
def test_bad_min_freeze(bad):
    with pytest.raises(InvalidTimeValueError):
        detect_freezes(track([1, 1]), min_freeze_us=bad)


def test_errors_are_media_errors_not_valueerror():
    with pytest.raises(MediaError):
        detect_freezes([])
    assert not issubclass(InvalidFramesError, ValueError)
