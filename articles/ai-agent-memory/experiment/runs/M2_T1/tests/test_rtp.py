import pytest

from mediakit.errors import InvalidInputError, MediaError
from mediakit.rtp import (
    OPUS_CLOCK_RATE, PCMU_CLOCK_RATE, VIDEO_CLOCK_RATE,
    seq_delta, ts_delta, ts_to_us,
)


def test_clock_rates():
    assert VIDEO_CLOCK_RATE == 90_000
    assert OPUS_CLOCK_RATE == 48_000
    assert PCMU_CLOCK_RATE == 8_000


def test_error_hierarchy():
    assert issubclass(InvalidInputError, MediaError)
    assert not issubclass(MediaError, ValueError)


@pytest.mark.parametrize("prev,cur,expected", [
    (0, 0, 0), (10, 11, 1), (11, 10, -1),
    (65535, 0, 1), (0, 65535, -1), (65530, 5, 11), (5, 65530, -11),
    (0, 32767, 32767), (0, 32768, -32768), (32768, 0, -32768),
])
def test_seq_delta(prev, cur, expected):
    assert seq_delta(prev, cur) == expected


@pytest.mark.parametrize("prev,cur,expected", [
    (0, 3000, 3000), (3000, 0, -3000),
    (2**32 - 1500, 1500, 3000), (1500, 2**32 - 1500, -3000),
    (0, 2**31 - 1, 2**31 - 1), (0, 2**31, -2**31),
])
def test_ts_delta(prev, cur, expected):
    assert ts_delta(prev, cur) == expected


@pytest.mark.parametrize("fn,args", [
    (seq_delta, (-1, 0)), (seq_delta, (0, 65536)), (seq_delta, (1.0, 2)),
    (seq_delta, (True, 2)), (seq_delta, ("1", 2)), (seq_delta, (None, 2)),
    (ts_delta, (-1, 0)), (ts_delta, (0, 2**32)), (ts_delta, (0, 1.5)),
])
def test_deltas_reject_bad_input(fn, args):
    with pytest.raises(InvalidInputError):
        fn(*args)


@pytest.mark.parametrize("ticks,rate,expected", [
    (0, VIDEO_CLOCK_RATE, 0),
    (90_000, VIDEO_CLOCK_RATE, 1_000_000),
    (3000, VIDEO_CLOCK_RATE, 33_333),
    (960, OPUS_CLOCK_RATE, 20_000),
    (160, PCMU_CLOCK_RATE, 20_000),
    (1, VIDEO_CLOCK_RATE, 11),            # 11.11 -> 11
    (5, VIDEO_CLOCK_RATE, 56),            # 55.56 -> 56
    (1, 2_000_000, 1),                    # 0.5 -> 1 (half away from zero)
    (-1, 2_000_000, -1),
    (-3000, VIDEO_CLOCK_RATE, -33_333),
    (-5, VIDEO_CLOCK_RATE, -56),
])
def test_ts_to_us(ticks, rate, expected):
    assert ts_to_us(ticks, rate) == expected
    assert isinstance(ts_to_us(ticks, rate), int)


def test_ts_to_us_no_drift_over_long_recording():
    # 8 h of 90 kHz video: exact integer arithmetic, no float drift.
    ticks = 8 * 3600 * VIDEO_CLOCK_RATE
    assert ts_to_us(ticks, VIDEO_CLOCK_RATE) == 8 * 3600 * 1_000_000


def test_ts_to_us_with_wrapped_delta():
    assert ts_to_us(ts_delta(2**32 - 45_000, 45_000), VIDEO_CLOCK_RATE) == 1_000_000


@pytest.mark.parametrize("ticks,rate", [
    (1, 0), (1, -90_000), (1, 90_000.0), (1.5, 90_000), ("1", 90_000), (1, True),
])
def test_ts_to_us_rejects_bad_input(ticks, rate):
    with pytest.raises(InvalidInputError):
        ts_to_us(ticks, rate)
