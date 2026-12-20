import pytest

from mediakit import config
from mediakit.errors import (FrameOrderError, InvalidFrameError, InvalidInput,
                             InvalidTimeValueError, MediaError)
from mediakit.freeze import detect_freezes

SIZE = 320 * 180
STEP = 3000  # 90 kHz ticks per frame at 30 fps -> 33 333.3 µs


def plane(v, size=SIZE):
    return bytes([v]) * size


def seq(values, start_ts=0, step=STEP):
    return [((start_ts + i * step) & 0xFFFFFFFF, plane(v)) for i, v in enumerate(values)]


def test_no_freeze_when_every_frame_changes():
    assert detect_freezes(seq([0, 10, 20, 30, 40])) == []


def test_single_frame_has_no_freeze():
    assert detect_freezes(seq([5])) == []


def test_basic_freeze_start_and_duration():
    # frames 2..20 identical: 18 intervals * 3000 ticks = 600 ms
    vals = [0, 10] + [20] * 19 + [30]
    assert detect_freezes(seq(vals)) == [(66_667, 600_000)]


def test_min_freeze_inclusive():
    vals = [0] + [9] * 16 + [99]  # 15 intervals = 45000 ticks = 500 000 µs exactly
    assert detect_freezes(seq(vals)) == [(33_333, 500_000)]
    vals = [0] + [9] * 15 + [99]  # 14 intervals -> 466 667 µs
    assert detect_freezes(seq(vals)) == []


def test_custom_min_and_zero():
    vals = [0, 0, 50, 50, 50]
    assert detect_freezes(seq(vals), min_freeze_us=0) == [(0, 33_333), (66_667, 66_667)]
    assert detect_freezes(seq(vals), min_freeze_us=60_000) == [(66_667, 66_667)]


def test_default_read_from_config_at_call_time(monkeypatch):
    vals = [0, 0, 0, 1 + 200]
    monkeypatch.setattr(config, "FREEZE_MIN_US", 50_000)
    assert detect_freezes(seq(vals)) == [(0, 66_667)]


def test_freeze_running_to_end_of_list():
    vals = [10, 20] + [30] * 20
    assert detect_freezes(seq(vals)) == [(66_667, 633_333)]


def test_mad_threshold_exactly_one_is_same():
    a = bytes([100]) * SIZE
    b = bytes([101]) * SIZE  # MAD exactly 1.0 -> same
    c = bytes([102]) * (SIZE - 1) + bytes([103])  # vs b: MAD slightly > 1.0
    frames = [(i * 45_000, p) for i, p in enumerate([a, b])]
    assert detect_freezes(frames) == [(0, 500_000)]
    frames = [(i * 45_000, p) for i, p in enumerate([b, c])]
    assert detect_freezes(frames) == []


def test_negative_differences_use_absolute_value():
    # half the pixels +2, half -2 relative: signed mean 0 but MAD 2 -> different
    a = bytes([100]) * SIZE
    b = bytes([102]) * (SIZE // 2) + bytes([98]) * (SIZE // 2)
    assert detect_freezes([(0, a), (90_000, b)], min_freeze_us=0) == []


def test_no_uint8_wraparound():
    a = bytes([0]) * SIZE
    b = bytes([255]) * SIZE
    assert detect_freezes([(0, a), (90_000, b)], min_freeze_us=0) == []


def test_slow_drift_still_chains():
    # each step differs by MAD 1 from its predecessor, so the run continues
    vals = list(range(0, 20))
    assert detect_freezes(seq(vals)) == [(0, 633_333)]


def test_rtp_timestamp_wraparound():
    vals = [5] * 20
    frames = seq(vals, start_ts=2**32 - 3 * STEP)
    assert detect_freezes(frames) == [(0, 633_333)]


def test_variable_frame_intervals():
    frames = [(1000, plane(10)), (1000 + 9_000, plane(20)), (1000 + 99_000, plane(20)),
              (1000 + 100_000, plane(30))]
    assert detect_freezes(frames, min_freeze_us=0) == [(100_000, 1_000_000)]


def test_bytearray_planes_accepted():
    frames = [(0, bytearray(plane(1))), (45_000, plane(1))]
    assert detect_freezes(frames) == [(0, 500_000)]


@pytest.mark.parametrize("frames", [
    [],
    [(0, plane(1)), (STEP, plane(1, SIZE - 1))],
    [(0, b"")],
    [(0, "abc")],
    [(0,)],
    [[0, plane(1)]],
    None,
])
def test_invalid_frames(frames):
    with pytest.raises(InvalidFrameError):
        detect_freezes(frames)


@pytest.mark.parametrize("ts", [-1, 2**32, 1.5, True, None])
def test_invalid_rtp_ts(ts):
    with pytest.raises(InvalidTimeValueError):
        detect_freezes([(0, plane(1)), (ts, plane(1))])


@pytest.mark.parametrize("m", [-1, 0.5, True, "500000"])
def test_invalid_min_freeze(m):
    with pytest.raises(InvalidTimeValueError):
        detect_freezes(seq([1, 1]), min_freeze_us=m)


def test_backwards_timestamps_rejected():
    with pytest.raises(FrameOrderError):
        detect_freezes([(10_000, plane(1)), (5_000, plane(1))])


def test_errors_are_media_errors_not_valueerror():
    for cls in (InvalidFrameError, InvalidTimeValueError, FrameOrderError):
        assert issubclass(cls, InvalidInput) and issubclass(cls, MediaError)
        assert not issubclass(cls, ValueError)
