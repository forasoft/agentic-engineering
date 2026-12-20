import pytest

from mediakit.errors import InvalidArgumentError, InvalidClockRateError, MediaError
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


def test_error_hierarchy():
    assert issubclass(InvalidArgumentError, MediaError)
    assert issubclass(InvalidClockRateError, InvalidArgumentError)
    assert not issubclass(MediaError, ValueError)


@pytest.mark.parametrize(
    "prev,cur,expected",
    [
        (10, 15, 5),
        (15, 10, -5),
        (7, 7, 0),
        (65535, 0, 1),
        (65530, 4, 10),
        (4, 65530, -10),
        (0, 32767, 32767),
        (0, 32768, -32768),
        (40000, 7232, -32768),
    ],
)
def test_seq_delta(prev, cur, expected):
    assert seq_delta(prev, cur) == expected


@pytest.mark.parametrize(
    "prev,cur,expected",
    [
        (1000, 4000, 3000),
        (4000, 1000, -3000),
        (2**32 - 1, 0, 1),
        (2**32 - 1500, 1500, 3000),
        (1500, 2**32 - 1500, -3000),
        (0, 2**31 - 1, 2**31 - 1),
        (0, 2**31, -(2**31)),
    ],
)
def test_ts_delta(prev, cur, expected):
    assert ts_delta(prev, cur) == expected


@pytest.mark.parametrize("bad", [-1, 65536, 1.0, "1", None, True])
def test_seq_delta_rejects_bad_input(bad):
    with pytest.raises(InvalidArgumentError):
        seq_delta(bad, 0)
    with pytest.raises(InvalidArgumentError):
        seq_delta(0, bad)


@pytest.mark.parametrize("bad", [-1, 2**32, 1.5, "1", None, False])
def test_ts_delta_rejects_bad_input(bad):
    with pytest.raises(MediaError):
        ts_delta(bad, 0)
    with pytest.raises(MediaError):
        ts_delta(0, bad)


@pytest.mark.parametrize(
    "ticks,rate,expected",
    [
        (0, VIDEO_CLOCK_RATE, 0),
        (90_000, VIDEO_CLOCK_RATE, 1_000_000),
        (3000, VIDEO_CLOCK_RATE, 33_333),
        (960, OPUS_CLOCK_RATE, 20_000),
        (160, PCMU_CLOCK_RATE, 20_000),
        (1, VIDEO_CLOCK_RATE, 11),  # 11.11 -> 11
        (2, 3, 666_667),  # 666666.67 -> 666667
        (1, 2_000_000, 1),  # 0.5 -> ties away from zero
        (-1, 2_000_000, -1),
        (-3000, VIDEO_CLOCK_RATE, -33_333),
    ],
)
def test_ts_to_us(ticks, rate, expected):
    assert ts_to_us(ticks, rate) == expected
    assert isinstance(ts_to_us(ticks, rate), int)


def test_ts_to_us_no_drift_over_long_recording():
    # 8 hours at 90 kHz, accumulated as one delta: exact.
    assert ts_to_us(8 * 3600 * 90_000, VIDEO_CLOCK_RATE) == 8 * 3600 * 1_000_000
    assert ts_to_us(2**31 - 1, OPUS_CLOCK_RATE) == 44_739_242_646


def test_ts_to_us_with_wrapped_delta():
    d = ts_delta(2**32 - 1440, 1440)
    assert ts_to_us(d, OPUS_CLOCK_RATE) == 60_000


@pytest.mark.parametrize("rate", [0, -1, -90_000])
def test_ts_to_us_rejects_non_positive_rate(rate):
    with pytest.raises(InvalidClockRateError):
        ts_to_us(100, rate)


@pytest.mark.parametrize("rate", [90_000.0, "90000", None, True])
def test_ts_to_us_rejects_non_int_rate(rate):
    with pytest.raises(MediaError):
        ts_to_us(100, rate)


@pytest.mark.parametrize("ticks", [1.5, "3000", None])
def test_ts_to_us_rejects_non_int_ticks(ticks):
    with pytest.raises(InvalidArgumentError):
        ts_to_us(ticks, VIDEO_CLOCK_RATE)
