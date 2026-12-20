import pytest

from mediakit import config
from mediakit.errors import InvalidInput
from mediakit.jitter import interarrival_jitter_us, jitter_alarm


def test_perfect_stream_zero_jitter():
    pkts = [(i * 20_000, i * 960) for i in range(10)]
    assert interarrival_jitter_us(pkts, 48_000) == 0.0


def test_single_deviation():
    # second packet arrives 1600 us late relative to its timestamp
    pkts = [(0, 0), (21_600, 960)]
    assert interarrival_jitter_us(pkts, 48_000) == pytest.approx(100.0)


def test_running_estimate():
    pkts = [(0, 0), (21_600, 960), (40_000, 1920)]
    # D1 = 1600 -> J = 100; D2 = -1600 -> J = 100 + (1600-100)/16 = 193.75
    assert interarrival_jitter_us(pkts, 48_000) == pytest.approx(193.75)


def test_timestamp_wraparound():
    start = 0xFFFFFFFF - 500
    pkts = [(0, start), (20_000, (start + 960) & 0xFFFFFFFF)]
    assert interarrival_jitter_us(pkts, 48_000) == 0.0


def test_video_clock_fractional():
    pkts = [(0, 0), (33_333, 3000), (66_667, 6000)]
    assert interarrival_jitter_us(pkts, 90_000) == pytest.approx(0.0, abs=0.1)


@pytest.mark.parametrize("pkts", [[], [(0, 0)], None])
def test_too_few_packets(pkts):
    with pytest.raises(InvalidInput):
        interarrival_jitter_us(pkts, 48_000)


@pytest.mark.parametrize("rate", [0, -8000])
def test_bad_clock_rate(rate):
    with pytest.raises(InvalidInput):
        interarrival_jitter_us([(0, 0), (20_000, 160)], rate)


def test_alarm_default_threshold():
    assert config.JITTER_ALARM_THRESHOLD_US == 30_000
    assert not jitter_alarm(29_999)
    assert not jitter_alarm(30_000)
    assert jitter_alarm(30_001)


def test_alarm_explicit_threshold():
    assert jitter_alarm(5_001, threshold_us=5_000)
    assert not jitter_alarm(5_000, threshold_us=5_000)


def test_alarm_uses_config_at_call_time(monkeypatch):
    monkeypatch.setattr(config, "JITTER_ALARM_THRESHOLD_US", 1_000)
    assert jitter_alarm(1_500)
