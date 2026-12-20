import pytest

from mediakit.errors import InvalidClockRateError, InvalidRtpValueError, MediaError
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
    assert issubclass(InvalidRtpValueError, MediaError)
    assert issubclass(InvalidClockRateError, MediaError)
    assert not issubclass(MediaError, ValueError)


@pytest.mark.parametrize(
    "prev, cur, expected",
    [
        (0, 0, 0),
        (100, 101, 1),
        (101, 100, -1),
        (65535, 0, 1),
        (0, 65535, -1),
        (65530, 5, 11),
        (5, 65530, -11),
        (0, 32767, 32767),
        (0, 32768, -32768),
        (0, 32769, -32767),
    ],
)
def test_seq_delta(prev, cur, expected):
    assert seq_delta(prev, cur) == expected


@pytest.mark.parametrize(
    "prev, cur, expected",
    [
        (0, 0, 0),
        (1000, 4000, 3000),
        (4000, 1000, -3000),
        (2**32 - 1, 0, 1),
        (0, 2**32 - 1, -1),
        (2**32 - 1500, 1500, 3000),
        (0, 2**31 - 1, 2**31 - 1),
        (0, 2**31, -(2**31)),
    ],
)
def test_ts_delta(prev, cur, expected):
    assert ts_delta(prev, cur) == expected


@pytest.mark.parametrize("bad", [-1, 65536, 1.0, "1", None, True])
def test_seq_delta_rejects_bad_input(bad):
    with pytest.raises(InvalidRtpValueError):
        seq_delta(bad, 0)
    with pytest.raises(InvalidRtpValueError):
        seq_delta(0, bad)


@pytest.mark.parametrize("bad", [-1, 2**32, 1.5, "1", None, False])
def test_ts_delta_rejects_bad_input(bad):
    with pytest.raises(InvalidRtpValueError):
        ts_delta(bad, 0)
    with pytest.raises(InvalidRtpValueError):
        ts_delta(0, bad)


@pytest.mark.parametrize(
    "ticks, rate, expected",
    [
        (0, VIDEO_CLOCK_RATE, 0),
        (90_000, VIDEO_CLOCK_RATE, 1_000_000),
        (3000, VIDEO_CLOCK_RATE, 33_333),
        (960, OPUS_CLOCK_RATE, 20_000),
        (160, PCMU_CLOCK_RATE, 20_000),
        (-3000, VIDEO_CLOCK_RATE, -33_333),
        (1, 3, 333_333),  # 333333.33 -> down
        (2, 3, 666_667),  # 666666.67 -> up
        (1, 2_000_000, 1),  # 0.5 -> away from zero
        (-1, 2_000_000, -1),
    ],
)
def test_ts_to_us(ticks, rate, expected):
    assert ts_to_us(ticks, rate) == expected


def test_ts_to_us_no_drift_over_long_recording():
    hours = 8
    assert ts_to_us(hours * 3600 * VIDEO_CLOCK_RATE, VIDEO_CLOCK_RATE) == hours * 3600 * 10**6


@pytest.mark.parametrize("rate", [0, -90_000, 90_000.0, "90000", None, True])
def test_ts_to_us_rejects_bad_clock_rate(rate):
    with pytest.raises(InvalidClockRateError):
        ts_to_us(100, rate)


@pytest.mark.parametrize("ticks", [1.5, "3000", None, True])
def test_ts_to_us_rejects_non_int_ticks(ticks):
    with pytest.raises(InvalidRtpValueError):
        ts_to_us(ticks, VIDEO_CLOCK_RATE)
