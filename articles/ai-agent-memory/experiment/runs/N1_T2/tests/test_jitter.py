import pytest

from mediakit import config
from mediakit.errors import InvalidInput
from mediakit.jitter import interarrival_jitter_us, jitter_alarm


def test_perfectly_paced_stream_has_zero_jitter():
    pkts = [(i * 20_000, i * 960) for i in range(50)]
    assert interarrival_jitter_us(pkts, 48_000) == 0.0


def test_single_deviation_matches_rfc_formula():
    # second packet arrives 1.6 ms late: D = 1600 us -> J = 100
    pkts = [(0, 0), (21_600, 960)]
    assert interarrival_jitter_us(pkts, 48_000) == pytest.approx(100.0)


def test_running_estimate_over_several_packets():
    pkts = [(0, 0), (21_600, 960), (40_000, 1920)]
    # D1 = 1600 -> J=100 ; D2 = 18400-20000 = -1600 -> J = 100 + (1600-100)/16
    assert interarrival_jitter_us(pkts, 48_000) == pytest.approx(100 + 1500 / 16)


def test_timestamp_wraparound():
    start = 0xFFFFFFFF - 500
    pkts = [(0, start), (20_000, (start + 960) & 0xFFFFFFFF)]
    assert interarrival_jitter_us(pkts, 48_000) == 0.0


def test_video_clock_no_rounding_drift():
    # 30 fps at 90 kHz: 3000 ticks = 33333.33 us
    pkts = [(round(i * 1_000_000 / 30), i * 3000) for i in range(100)]
    assert interarrival_jitter_us(pkts, 90_000) < 1.0


@pytest.mark.parametrize("pkts", [[], [(0, 0)]])
def test_fewer_than_two_packets_invalid(pkts):
    with pytest.raises(InvalidInput):
        interarrival_jitter_us(pkts, 48_000)


@pytest.mark.parametrize("rate", [0, -8000])
def test_bad_clock_rate_invalid(rate):
    with pytest.raises(InvalidInput):
        interarrival_jitter_us([(0, 0), (20_000, 160)], rate)


def test_alarm_default_threshold_from_config():
    assert config.JITTER_ALARM_THRESHOLD_US == 30_000
    assert jitter_alarm(30_001)
    assert not jitter_alarm(30_000)
    assert not jitter_alarm(5_000)


def test_alarm_explicit_threshold():
    assert jitter_alarm(11_000, threshold_us=10_000)
    assert not jitter_alarm(11_000, threshold_us=20_000)


def test_alarm_follows_config_override(monkeypatch):
    monkeypatch.setattr(config, "JITTER_ALARM_THRESHOLD_US", 1_000)
    assert jitter_alarm(2_000)
