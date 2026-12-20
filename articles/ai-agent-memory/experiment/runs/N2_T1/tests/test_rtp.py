import pytest

from mediakit import rtp
from mediakit.errors import InvalidArgumentError, MediaError
from mediakit.rtp import seq_delta, ts_delta, ts_to_us


def test_clock_rates():
    assert rtp.VIDEO_CLOCK_RATE == 90_000
    assert rtp.OPUS_CLOCK_RATE == 48_000
    assert rtp.PCMU_CLOCK_RATE == 8_000


def test_invalid_argument_is_media_error_not_value_error():
    assert issubclass(InvalidArgumentError, MediaError)
    assert not issubclass(InvalidArgumentError, (ValueError, TypeError))


@pytest.mark.parametrize("prev,cur,expected", [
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
])
def test_seq_delta(prev, cur, expected):
    assert seq_delta(prev, cur) == expected


@pytest.mark.parametrize("prev,cur,expected", [
    (1000, 4000, 3000),
    (4000, 1000, -3000),
    (2**32 - 1500, 1500, 3000),
    (1500, 2**32 - 1500, -3000),
    (0, 2**31 - 1, 2**31 - 1),
    (0, 2**31, -(2**31)),
])
def test_ts_delta(prev, cur, expected):
    assert ts_delta(prev, cur) == expected


@pytest.mark.parametrize("fn,bad", [
    (seq_delta, (-1, 0)),
    (seq_delta, (0, 65536)),
    (seq_delta, (1.0, 2)),
    (seq_delta, ("1", 2)),
    (seq_delta, (True, 2)),
    (seq_delta, (None, 2)),
    (ts_delta, (-1, 0)),
    (ts_delta, (0, 2**32)),
    (ts_delta, (0, 1.5)),
])
def test_delta_rejects_bad_input(fn, bad):
    with pytest.raises(MediaError):
        fn(*bad)


@pytest.mark.parametrize("ticks,rate,expected", [
    (90_000, 90_000, 1_000_000),
    (3000, 90_000, 33_333),
    (960, 48_000, 20_000),
    (160, 8_000, 20_000),
    (0, 48_000, 0),
    (1, 90_000, 11),          # 11.11 -> 11
    (2, 3, 666_667),          # 666666.67 -> 666667
    (1, 2_000_000, 1),        # 0.5 -> 1 (half away from zero)
    (-1, 2_000_000, -1),
    (-3000, 90_000, -33_333),
    (2**32, 90_000, 47_721_858_844),  # exact, no float drift
])
def test_ts_to_us(ticks, rate, expected):
    assert ts_to_us(ticks, rate) == expected
    assert isinstance(ts_to_us(ticks, rate), int)


def test_ts_to_us_is_odd_symmetric():
    for t in range(-500, 500):
        assert ts_to_us(-t, 90_000) == -ts_to_us(t, 90_000)


def test_ts_to_us_no_drift_over_long_recording():
    # 8 hours of 90 kHz video in 3000-tick frames
    frames = 8 * 3600 * 30
    assert ts_to_us(frames * 3000, rtp.VIDEO_CLOCK_RATE) == 8 * 3600 * 1_000_000


@pytest.mark.parametrize("rate", [0, -90_000])
def test_ts_to_us_rejects_non_positive_clock_rate(rate):
    with pytest.raises(InvalidArgumentError):
        ts_to_us(100, rate)


@pytest.mark.parametrize("ticks,rate", [
    (1.5, 90_000), ("1", 90_000), (1, 90_000.0), (1, None), (True, 90_000), (1, True),
])
def test_ts_to_us_rejects_non_int(ticks, rate):
    with pytest.raises(InvalidArgumentError):
        ts_to_us(ticks, rate)
