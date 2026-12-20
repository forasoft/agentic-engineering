import pytest

from mediakit import config
from mediakit.errors import InvalidInput, MediaError
from mediakit.jitter import interarrival_jitter_us, jitter_alarm
from mediakit.rtp import OPUS_CLOCK_RATE, PCMU_CLOCK_RATE


def test_perfectly_paced_stream_has_zero_jitter():
    pkts = [(i * 20_000, i * 960) for i in range(50)]
    assert interarrival_jitter_us(pkts, OPUS_CLOCK_RATE) == 0.0


def test_single_late_packet_matches_rfc_formula():
    # second packet arrives 16 ms late: |D| = 16000 -> J = 1000
    pkts = [(0, 0), (36_000, 160)]
    assert interarrival_jitter_us(pkts, PCMU_CLOCK_RATE) == pytest.approx(1000.0)


def test_running_estimate_over_several_packets():
    pkts = [(0, 0), (36_000, 160), (40_000, 320), (60_000, 480)]
    # D: +16000, -16000, 0
    j = 0.0
    for d in (16_000, 16_000, 0):
        j += (d - j) / 16
    assert interarrival_jitter_us(pkts, PCMU_CLOCK_RATE) == pytest.approx(j)


def test_timestamp_wraparound():
    start = (1 << 32) - 960
    pkts = [(0, start), (20_000, 0), (40_000, 960)]
    assert interarrival_jitter_us(pkts, OPUS_CLOCK_RATE) == 0.0


@pytest.mark.parametrize("pkts", [[], [(0, 0)]])
def test_fewer_than_two_packets_rejected(pkts):
    with pytest.raises(InvalidInput):
        interarrival_jitter_us(pkts, OPUS_CLOCK_RATE)


@pytest.mark.parametrize("pkts,rate", [
    ([(0, 0), (20_000, 960)], 0),
    ([(0, 0), (20_000, 960)], 48_000.0),
    ([(0, 0), (20_000, 960)], True),
    ([(0, 0), (20_000.0, 960)], 48_000),
    ([(0, 0), (20_000, 1 << 32)], 48_000),
    ([(0, 0), (20_000, -1)], 48_000),
    ([(0, 0), (20_000, True)], 48_000),
    ([(0, 0), (20_000,)], 48_000),
    ([(20_000, 0), (0, 960)], 48_000),
])
def test_bad_input_rejected(pkts, rate):
    with pytest.raises(InvalidInput):
        interarrival_jitter_us(pkts, rate)


def test_errors_are_media_errors_not_value_errors():
    with pytest.raises(MediaError):
        interarrival_jitter_us([(0, 0)], 8000)
    assert not issubclass(InvalidInput, ValueError)


def test_alarm_default_threshold_from_config():
    assert config.JITTER_ALARM_THRESHOLD_US == 30_000
    assert jitter_alarm(30_001) is True
    assert jitter_alarm(30_000) is False  # strictly above
    assert jitter_alarm(29_999.5) is False


def test_alarm_default_read_at_call_time(monkeypatch):
    monkeypatch.setattr(config, "JITTER_ALARM_THRESHOLD_US", 10_000)
    assert jitter_alarm(15_000) is True


def test_alarm_explicit_threshold():
    assert jitter_alarm(5_000, threshold_us=4_000) is True
    assert jitter_alarm(5_000, threshold_us=5_000) is False
    assert jitter_alarm(0, threshold_us=0) is False


@pytest.mark.parametrize("j,t", [(-1, None), (True, None), ("5", None), (float("nan"), None), (1, -5)])
def test_alarm_bad_input(j, t):
    with pytest.raises(InvalidInput):
        jitter_alarm(j, t)
