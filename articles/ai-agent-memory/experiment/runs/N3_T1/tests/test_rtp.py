import pytest

from mediakit import rtp
from mediakit.errors import (
    InvalidClockRateError,
    InvalidRtpValueError,
    InvalidTicksError,
    MediaError,
)
from mediakit.rtp import seq_delta, ts_delta, ts_to_us


def test_clock_rates():
    assert rtp.VIDEO_CLOCK_RATE == 90_000
    assert rtp.OPUS_CLOCK_RATE == 48_000
    assert rtp.PCMU_CLOCK_RATE == 8_000
    assert rtp.PCMA_CLOCK_RATE == 8_000


@pytest.mark.parametrize(
    "prev,cur,expected",
    [
        (100, 101, 1),
        (101, 100, -1),
        (5, 5, 0),
        (65535, 0, 1),
        (0, 65535, -1),
        (65530, 4, 10),
        (4, 65530, -10),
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


@pytest.mark.parametrize("func,bad", [(seq_delta, 65536), (ts_delta, 2**32)])
def test_out_of_range(func, bad):
    for args in ((bad, 0), (0, bad), (-1, 0), (0, -1)):
        with pytest.raises(InvalidRtpValueError):
            func(*args)


@pytest.mark.parametrize("func", [seq_delta, ts_delta])
@pytest.mark.parametrize("bad", [1.0, "1", None, True])
def test_non_int_rtp_values(func, bad):
    with pytest.raises(InvalidRtpValueError):
        func(bad, 0)
    with pytest.raises(InvalidRtpValueError):
        func(0, bad)


@pytest.mark.parametrize(
    "ticks,rate,expected",
    [
        (90_000, rtp.VIDEO_CLOCK_RATE, 1_000_000),
        (3000, rtp.VIDEO_CLOCK_RATE, 33_333),
        (960, rtp.OPUS_CLOCK_RATE, 20_000),
        (160, rtp.PCMU_CLOCK_RATE, 20_000),
        (1, rtp.OPUS_CLOCK_RATE, 21),  # 20.833 -> 21
        (1, rtp.VIDEO_CLOCK_RATE, 11),  # 11.111 -> 11
        (-3000, rtp.VIDEO_CLOCK_RATE, -33_333),
        (-1, rtp.OPUS_CLOCK_RATE, -21),
        (1, 2_000_000, 1),  # 0.5 -> rounds away from zero
        (-1, 2_000_000, -1),
        (0, rtp.VIDEO_CLOCK_RATE, 0),
    ],
)
def test_ts_to_us(ticks, rate, expected):
    result = ts_to_us(ticks, rate)
    assert result == expected
    assert type(result) is int


def test_ts_to_us_no_drift_over_long_recording():
    # 8 hours of 90 kHz video, 2**32 ticks (one full wrap) - exact.
    assert ts_to_us(8 * 3600 * 90_000, rtp.VIDEO_CLOCK_RATE) == 8 * 3600 * 1_000_000
    assert ts_to_us(2**32, rtp.OPUS_CLOCK_RATE) == (2**32 * 1_000_000 + 24_000) // 48_000


@pytest.mark.parametrize("rate", [0, -1, -90_000])
def test_ts_to_us_rejects_non_positive_rate(rate):
    with pytest.raises(InvalidClockRateError):
        ts_to_us(100, rate)


@pytest.mark.parametrize("rate", [90_000.0, "90000", None, True])
def test_ts_to_us_rejects_non_int_rate(rate):
    with pytest.raises(InvalidClockRateError):
        ts_to_us(100, rate)


@pytest.mark.parametrize("ticks", [1.5, "1", None, False])
def test_ts_to_us_rejects_non_int_ticks(ticks):
    with pytest.raises(InvalidTicksError):
        ts_to_us(ticks, rtp.VIDEO_CLOCK_RATE)


def test_all_errors_are_media_errors_not_value_errors():
    for exc in (InvalidRtpValueError, InvalidClockRateError, InvalidTicksError):
        assert issubclass(exc, MediaError)
        assert not issubclass(exc, (ValueError, TypeError))
