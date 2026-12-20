import pytest

from mediakit import config
from mediakit.errors import (
    InsufficientPacketsError,
    InvalidClockRateError,
    InvalidRtpValueError,
    InvalidTimeValueError,
    MediaError,
    PacketOrderError,
)
from mediakit.jitter import interarrival_jitter_us, jitter_alarm


def test_perfect_stream_zero_jitter():
    pkts = [(i * 20_000, i * 960) for i in range(50)]
    assert interarrival_jitter_us(pkts, 48_000) == 0


def test_single_deviation():
    # one packet 1.6 ms late: D=1600 then D=-1600
    pkts = [(0, 0), (21_600, 960), (40_000, 1920)]
    # J1 = 1600/16 = 100; J2 = 100 + (1600-100)/16 = 193.75 -> 194
    assert interarrival_jitter_us(pkts, 48_000) == 194


def test_constant_offset_converges():
    # alternating +/-8 ms deviation -> |D| = 8000 every step; J -> 8000
    pkts = [(i * 20_000 + (8000 if i % 2 else 0), i * 960) for i in range(400)]
    assert interarrival_jitter_us(pkts, 48_000) == 8000


def test_ts_wraparound():
    start = 0xFFFFFFFF - 1000
    pkts = [(i * 33_333, (start + i * 3000) & 0xFFFFFFFF) for i in range(5)]
    # 3000 ticks @ 90k = 33333.33 us, D = -1/3 us each step -> tiny jitter
    assert interarrival_jitter_us(pkts, 90_000) == 0


def test_exact_math_no_per_step_rounding():
    # D = 1/3 us per step: rounding each step would give 0 forever.
    pkts = [(i * 33_334, i * 3000) for i in range(200)]
    # D = 2/3 us each step; J -> ~0.667 -> 1
    assert interarrival_jitter_us(pkts, 90_000) == 1


def test_list_of_lists_accepted():
    assert interarrival_jitter_us([[0, 0], [20_000, 960]], 48_000) == 0


@pytest.mark.parametrize("pkts", [[], [(0, 0)]])
def test_too_few_packets(pkts):
    with pytest.raises(InsufficientPacketsError):
        interarrival_jitter_us(pkts, 48_000)


@pytest.mark.parametrize("rate", [0, -1, 48_000.0, True, None])
def test_bad_clock_rate(rate):
    with pytest.raises(InvalidClockRateError):
        interarrival_jitter_us([(0, 0), (1, 1)], rate)


@pytest.mark.parametrize(
    "pkts, exc",
    [
        ([(0, 0), (0.02, 960)], InvalidTimeValueError),
        ([(0, 0), (-1, 960)], InvalidTimeValueError),
        ([(0, 0), (True, 960)], InvalidTimeValueError),
        ([(0, 0), (1, 1 << 32)], InvalidRtpValueError),
        ([(0, 0), (1, -1)], InvalidRtpValueError),
        ([(0, 0), (1, 1.0)], InvalidRtpValueError),
        ([(0, 0), (1, 2, 3)], InvalidRtpValueError),
        ([(0, 0), 5], InvalidRtpValueError),
        ([(100, 0), (50, 960)], PacketOrderError),
    ],
)
def test_bad_packets(pkts, exc):
    with pytest.raises(exc):
        interarrival_jitter_us(pkts, 48_000)


def test_errors_are_media_errors_not_valueerror():
    with pytest.raises(MediaError):
        interarrival_jitter_us([(0, 0)], 48_000)
    assert not issubclass(InsufficientPacketsError, ValueError)


def test_alarm_default_threshold():
    assert config.JITTER_ALARM_THRESHOLD_US == 30_000
    assert jitter_alarm(30_001) is True
    assert jitter_alarm(30_000) is False
    assert jitter_alarm(0) is False


def test_alarm_explicit_threshold():
    assert jitter_alarm(10_001, 10_000) is True
    assert jitter_alarm(10_000, threshold_us=10_000) is False


def test_alarm_reads_config_at_call_time(monkeypatch):
    monkeypatch.setattr(config, "JITTER_ALARM_THRESHOLD_US", 5_000)
    assert jitter_alarm(5_001) is True


@pytest.mark.parametrize("args", [(30.5,), (True,), (-1,), (1, 2.0), (1, -5), (1, False)])
def test_alarm_bad_input(args):
    with pytest.raises(InvalidTimeValueError):
        jitter_alarm(*args)
