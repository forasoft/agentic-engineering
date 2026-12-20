import pytest

from mediakit.drift import drift_us_per_hour
from mediakit.errors import InvalidInput

HOUR_US = 3_600_000_000


def _stream(ppm, hours, rate=48_000, start_ts=0, step_us=20_000_000):
    """Packets every step_us of arrival time; sender clock off by ppm."""
    pk = []
    t = 0
    while t <= hours * HOUR_US:
        ticks = round(t * (1 + ppm * 1e-6) * rate / 1_000_000)
        pk.append((1_000 + t, (start_ts + ticks) & 0xFFFFFFFF))
        t += step_us
    return pk


def test_no_drift():
    assert drift_us_per_hour(_stream(0, 1), "opus", 48000) == pytest.approx(0, abs=1)


def test_sender_fast_is_positive():
    # +10 ppm -> +36 000 us per hour
    assert drift_us_per_hour(_stream(10, 2), "opus", 48000) == pytest.approx(36_000, rel=1e-3)


def test_sender_slow_is_negative():
    assert drift_us_per_hour(_stream(-5, 2), "opus", 48000) == pytest.approx(-18_000, rel=1e-3)


def test_opus_uses_48k_rtp_clock_not_signalled_rate():
    pk = _stream(10, 1)
    assert drift_us_per_hour(pk, "opus", 24000) == pytest.approx(36_000, rel=1e-3)


def test_pcmu_clock():
    pk = _stream(-20, 1, rate=8000)
    assert drift_us_per_hour(pk, "PCMU", 8000) == pytest.approx(-72_000, rel=1e-3)


def test_timestamp_wraparound_over_a_day():
    pk = _stream(3, 30, start_ts=0xFFFF0000, step_us=60_000_000)
    assert pk[-1][1] < pk[0][1]  # wrapped
    assert drift_us_per_hour(pk, "opus", 24000) == pytest.approx(10_800, rel=1e-3)


def test_least_squares_ignores_jitter():
    pk = _stream(10, 1)
    jittered = [(a + (7_000 if i % 2 else -7_000), ts) for i, (a, ts) in enumerate(pk)]
    assert drift_us_per_hour(jittered, "opus", 48000) == pytest.approx(36_000, rel=0.05)


@pytest.mark.parametrize("pk", [[], [(0, 0)], [(0, 0), (20_000, 960)]])
def test_too_few_packets(pk):
    with pytest.raises(InvalidInput):
        drift_us_per_hour(pk, "opus", 48000)


def test_zero_arrival_span():
    with pytest.raises(InvalidInput):
        drift_us_per_hour([(5, 0), (5, 960), (5, 1920)], "opus", 48000)


def test_unknown_codec():
    with pytest.raises(InvalidInput):
        drift_us_per_hour(_stream(0, 1), "g729", 8000)
