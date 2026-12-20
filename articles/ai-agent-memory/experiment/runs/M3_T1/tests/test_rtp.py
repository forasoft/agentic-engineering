import pytest

from mediakit.errors import InvalidInputError, MediaError
from mediakit.rtp import (
    OPUS_CLOCK_RATE,
    PCMU_CLOCK_RATE,
    VIDEO_CLOCK_RATE,
    seq_delta,
    ts_delta,
    ts_to_us,
)


def test_clock_rates():
    assert VIDEO_CLOCK_RATE == 90_000
    assert OPUS_CLOCK_RATE == 48_000
    assert PCMU_CLOCK_RATE == 8_000


@pytest.mark.parametrize(
    "prev,cur,expected",
    [
        (0, 0, 0),
        (10, 11, 1),
        (11, 10, -1),
        (65535, 0, 1),
        (0, 65535, -1),
        (65530, 5, 11),
        (0, 32767, 32767),
        (0, 32768, -32768),
        (32768, 0, -32768),
    ],
)
def test_seq_delta(prev, cur, expected):
    assert seq_delta(prev, cur) == expected


@pytest.mark.parametrize(
    "prev,cur,expected",
    [
        (0, 0, 0),
        (1000, 4000, 3000),
        (4000, 1000, -3000),
        (2**32 - 1, 0, 1),
        (2**32 - 3000, 3000, 6000),
        (0, 2**32 - 1, -1),
        (0, 2**31 - 1, 2**31 - 1),
        (0, 2**31, -(2**31)),
    ],
)
def test_ts_delta(prev, cur, expected):
    assert ts_delta(prev, cur) == expected


@pytest.mark.parametrize(
    "fn,args",
    [
        (seq_delta, (-1, 0)),
        (seq_delta, (0, 65536)),
        (seq_delta, (1.0, 2)),
        (seq_delta, (True, 2)),
        (seq_delta, ("1", 2)),
        (ts_delta, (0, 2**32)),
        (ts_delta, (-1, 0)),
        (ts_delta, (0, None)),
    ],
)
def test_delta_rejects_bad_input(fn, args):
    with pytest.raises(InvalidInputError):
        fn(*args)


@pytest.mark.parametrize(
    "ticks,rate,expected",
    [
        (0, VIDEO_CLOCK_RATE, 0),
        (90_000, VIDEO_CLOCK_RATE, 1_000_000),
        (3000, VIDEO_CLOCK_RATE, 33_333),
        (960, OPUS_CLOCK_RATE, 20_000),
        (160, PCMU_CLOCK_RATE, 20_000),
        (-960, OPUS_CLOCK_RATE, -20_000),
        (1, VIDEO_CLOCK_RATE, 11),  # 11.11 -> 11
        (6, VIDEO_CLOCK_RATE, 67),  # 66.67 -> 67
        (-6, VIDEO_CLOCK_RATE, -67),
        (1, 2_000_000, 1),  # 0.5 -> 1 (half away from zero)
        (-1, 2_000_000, -1),
    ],
)
def test_ts_to_us(ticks, rate, expected):
    assert ts_to_us(ticks, rate) == expected
    assert isinstance(ts_to_us(ticks, rate), int)


def test_ts_to_us_no_drift_over_long_recording():
    eight_hours_ticks = 8 * 3600 * VIDEO_CLOCK_RATE
    assert ts_to_us(eight_hours_ticks, VIDEO_CLOCK_RATE) == 8 * 3600 * 1_000_000


@pytest.mark.parametrize("rate", [0, -90_000])
def test_ts_to_us_rejects_non_positive_rate(rate):
    with pytest.raises(MediaError):
        ts_to_us(100, rate)


@pytest.mark.parametrize("ticks,rate", [(1.5, 90_000), (100, 90_000.0), (100, None)])
def test_ts_to_us_rejects_wrong_types(ticks, rate):
    with pytest.raises(InvalidInputError):
        ts_to_us(ticks, rate)


def test_errors_are_media_errors_not_value_errors():
    assert issubclass(InvalidInputError, MediaError)
    assert not issubclass(InvalidInputError, ValueError)
