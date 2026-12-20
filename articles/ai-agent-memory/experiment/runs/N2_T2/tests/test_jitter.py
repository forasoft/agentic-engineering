import pytest

from mediakit import config
from mediakit.errors import InvalidInput
from mediakit.jitter import interarrival_jitter_us, jitter_alarm


def test_perfect_stream_zero_jitter():
    pkts = [(i * 20_000, i * 960) for i in range(10)]
    assert interarrival_jitter_us(pkts, 48_000) == 0.0


def test_single_deviation():
    # second packet arrives 16 ms late relative to its timestamp
    pkts = [(0, 0), (36_000, 960)]
    assert interarrival_jitter_us(pkts, 48_000) == pytest.approx(1_000.0)


def test_running_estimate_matches_manual():
    pkts = [(0, 0), (36_000, 960), (40_000, 1920), (60_000, 2880)]
    j = 0.0
    for d in (16_000, -16_000, 0):
        j += (abs(d) - j) / 16
    assert interarrival_jitter_us(pkts, 48_000) == pytest.approx(j)


def test_timestamp_wraparound():
    start = 0xFFFFFFFF - 500
    pkts = [(0, start), (20_000, (start + 960) & 0xFFFFFFFF), (40_000, (start + 1920) & 0xFFFFFFFF)]
    assert interarrival_jitter_us(pkts, 48_000) == pytest.approx(0.0)


@pytest.mark.parametrize("pkts", [[], [(0, 0)]])
def test_too_few_packets(pkts):
    with pytest.raises(InvalidInput):
        interarrival_jitter_us(pkts, 48_000)


@pytest.mark.parametrize("rate", [0, -8000])
def test_bad_clock_rate(rate):
    with pytest.raises(InvalidInput):
        interarrival_jitter_us([(0, 0), (20_000, 160)], rate)


def test_alarm_default_threshold():
    assert config.JITTER_ALARM_THRESHOLD_US == 30_000
    assert jitter_alarm(30_001)
    assert not jitter_alarm(30_000)
    assert not jitter_alarm(10_000)


def test_alarm_explicit_threshold():
    assert jitter_alarm(5_001, threshold_us=5_000)
    assert not jitter_alarm(5_000, threshold_us=5_000)


def test_alarm_uses_config_at_call_time(monkeypatch):
    monkeypatch.setattr(config, "JITTER_ALARM_THRESHOLD_US", 1_000)
    assert jitter_alarm(2_000)
