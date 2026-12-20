import pytest

from mediakit import config
from mediakit.errors import InvalidInput, MediaError
from mediakit.jitter import interarrival_jitter_us, jitter_alarm


def _stream(arrivals_us, start_ts=0, step=960):
    return [(a, (start_ts + i * step) & 0xFFFFFFFF) for i, a in enumerate(arrivals_us)]


def test_perfect_pacing_is_zero():
    pkts = _stream([i * 20_000 for i in range(50)])
    assert interarrival_jitter_us(pkts, 48_000) == 0


def test_single_deviation_matches_rfc_formula():
    # second packet 1.6 ms late: |D| = 1600 us, J = 1600/16 = 100
    pkts = _stream([0, 21_600])
    assert interarrival_jitter_us(pkts, 48_000) == 100


def test_running_estimate_multiple_steps():
    arrivals = [0, 21_600, 40_000, 60_000]
    # D: 1600, -1600, 0
    j = 0.0
    for d in (1600, -1600, 0):
        j += (abs(d) - j) / 16
    assert interarrival_jitter_us(_stream(arrivals), 48_000) == round(j)


def test_converges_to_constant_deviation():
    # alternating +/-1 ms around 20 ms: |D| = 1000 every step, J -> 1000
    arrivals, t = [0], 0
    for i in range(1, 400):
        t += 21_000 if i % 2 else 19_000
        arrivals.append(t)
    j = interarrival_jitter_us(_stream(arrivals), 48_000)
    assert 990 <= j <= 1000


def test_timestamp_wrap_and_random_start():
    arrivals = [i * 33_333 for i in range(10)]
    pkts = _stream(arrivals, start_ts=0xFFFFFFFF - 3 * 3000, step=3000)
    assert interarrival_jitter_us(pkts, 90_000) == 0


def test_reordered_timestamps_allowed():
    pkts = [(0, 960), (20_000, 0)]  # ts goes back 20 ms while arrival advances 20 ms
    assert interarrival_jitter_us(pkts, 48_000) == 2500  # |D| = 40000 / 16


@pytest.mark.parametrize("pkts", [[], [(0, 0)]])
def test_fewer_than_two_packets_rejected(pkts):
    with pytest.raises(InvalidInput):
        interarrival_jitter_us(pkts, 48_000)


@pytest.mark.parametrize("pkts", [
    [(0, 0), (1.5, 960)],
    [(0, 0), (20_000, 2**32)],
    [(0, 0), (20_000, -1)],
    [(0, 0), (True, 960)],
    [(0, 0), (20_000,)],
    [(0, 0), "x"],
    [(20_000, 0), (0, 960)],
])
def test_bad_packets_rejected(pkts):
    with pytest.raises(MediaError):
        interarrival_jitter_us(pkts, 48_000)


@pytest.mark.parametrize("rate", [0, -1, 48_000.0, True])
def test_bad_clock_rate_rejected(rate):
    with pytest.raises(InvalidInput):
        interarrival_jitter_us([(0, 0), (20_000, 960)], rate)


def test_errors_are_not_valueerror():
    with pytest.raises(InvalidInput) as ei:
        interarrival_jitter_us([], 48_000)
    assert not isinstance(ei.value, (ValueError, TypeError))


def test_alarm_default_threshold_is_30ms_from_config():
    assert config.JITTER_ALARM_THRESHOLD_US == 30_000
    assert jitter_alarm(30_001) is True
    assert jitter_alarm(30_000) is False
    assert jitter_alarm(0) is False


def test_alarm_reads_config_at_call_time(monkeypatch):
    monkeypatch.setattr(config, "JITTER_ALARM_THRESHOLD_US", 5_000)
    assert jitter_alarm(5_001) is True
    assert jitter_alarm(5_000) is False


def test_alarm_explicit_threshold():
    assert jitter_alarm(10_000, threshold_us=9_999) is True
    assert jitter_alarm(10_000, threshold_us=10_000) is False
    assert jitter_alarm(10, threshold_us=0) is True


@pytest.mark.parametrize("args", [(1.5,), (-1,), (True,), (100, 1.0), (100, -5)])
def test_alarm_bad_input(args):
    with pytest.raises(InvalidInput):
        jitter_alarm(*args)


def test_no_threshold_literal_in_module_body():
    import inspect, mediakit.jitter as m
    assert "30_000" not in inspect.getsource(m) and "30000" not in inspect.getsource(m)
