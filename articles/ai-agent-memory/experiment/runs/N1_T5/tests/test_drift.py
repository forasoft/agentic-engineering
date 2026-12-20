import pytest

from mediakit.drift import drift_us_per_hour
from mediakit.errors import InvalidInput

HOUR_US = 3_600_000_000


def _stream(ppm, hours, rate=48_000, start_ts=0, step_us=20_000_000):
    """Packets every step_us of arrival time; media clock runs (1+ppm*1e-6) fast."""
    out = []
    t = 0
    while t <= hours * HOUR_US:
        ticks = round(t * (1 + ppm * 1e-6) * rate / 1_000_000)
        out.append((1_000_000 + t, (start_ts + ticks) & 0xFFFFFFFF))
        t += step_us
    return out


def test_no_drift():
    assert drift_us_per_hour(_stream(0, 1), "opus", 48000) == pytest.approx(0, abs=1)


@pytest.mark.parametrize("ppm", [50, -30])
def test_sign_and_magnitude(ppm):
    d = drift_us_per_hour(_stream(ppm, 2), "opus", 48000)
    assert d == pytest.approx(ppm * 3600, abs=5)


def test_opus_uses_48k_rtp_clock_not_signalled_rate():
    # Newer gateway signals sample_rate_hz=24000; RTP clock is still 48 kHz.
    d = drift_us_per_hour(_stream(10, 1), "opus", 24000)
    assert d == pytest.approx(36_000, abs=5)


def test_pcmu_clock():
    d = drift_us_per_hour(_stream(20, 1, rate=8000), "PCMU", 8000)
    assert d == pytest.approx(72_000, abs=10)


def test_more_than_a_day_with_wraparound():
    pk = _stream(5, 30, start_ts=0xFFFF0000, step_us=60_000_000)
    assert any(b[1] < a[1] for a, b in zip(pk, pk[1:]))  # wrapped
    d = drift_us_per_hour(pk, "opus", 24000)
    assert d == pytest.approx(18_000, abs=5)


def test_jitter_is_averaged_out():
    pk = _stream(0, 1)
    pk = [(a + (3000 if i % 2 else -3000), ts) for i, (a, ts) in enumerate(pk)]
    assert drift_us_per_hour(pk, "opus", 48000) == pytest.approx(0, abs=50)


def test_too_few_packets():
    with pytest.raises(InvalidInput):
        drift_us_per_hour([(0, 0), (20_000, 960)], "opus", 48000)
    with pytest.raises(InvalidInput):
        drift_us_per_hour([], "opus", 48000)


def test_constant_arrival_invalid():
    with pytest.raises(InvalidInput):
        drift_us_per_hour([(5, 0), (5, 960), (5, 1920)], "opus", 48000)


def test_unknown_codec():
    with pytest.raises(InvalidInput):
        drift_us_per_hour(_stream(0, 1), "speex", 16000)
