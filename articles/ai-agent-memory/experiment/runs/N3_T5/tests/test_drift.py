import pytest

from mediakit.drift import drift_us_per_hour
from mediakit.errors import InvalidInput


def _stream(n, ppm, rate=48_000, step_us=20_000, ts0=0, ticks=960):
    # sender clock runs (1 + ppm*1e-6) fast: media ticks per arrival-us scaled
    return [(i * step_us, (ts0 + round(i * ticks * (1 + ppm * 1e-6))) & 0xFFFFFFFF)
            for i in range(n)]


def test_no_drift():
    assert drift_us_per_hour(_stream(100, 0), "opus", 48_000) == pytest.approx(0, abs=1e-6)


def test_positive_when_sender_fast():
    # 10 ppm fast -> +36 ms per hour
    assert drift_us_per_hour(_stream(1000, 10), "opus", 48_000) == pytest.approx(36_000, rel=1e-3)


def test_negative_when_sender_slow():
    assert drift_us_per_hour(_stream(1000, -10), "opus", 48_000) == pytest.approx(-36_000, rel=1e-3)


def test_opus_uses_48k_rtp_clock_even_if_signalled_24k():
    pk = _stream(1000, 0)
    assert drift_us_per_hour(pk, "opus", 24_000) == pytest.approx(0, abs=1e-6)


def test_pcmu_clock():
    pk = [(i * 20_000, i * 160) for i in range(50)]
    assert drift_us_per_hour(pk, "PCMU", 8_000) == pytest.approx(0, abs=1e-6)


def test_timestamp_wrap_over_day_long_call():
    # 26 h, one packet per second, starting near the wrap point
    pk = [(i * 1_000_000, (0xFFFF0000 + i * 48_000) & 0xFFFFFFFF) for i in range(26 * 3600)]
    assert drift_us_per_hour(pk, "opus", 24_000) == pytest.approx(0, abs=1e-3)


def test_large_arrival_offsets_and_jitter():
    base = 1_700_000_000_000_000
    pk = [(base + i * 20_000 + (3_000 if i % 2 else 0), i * 960) for i in range(20_000)]
    assert drift_us_per_hour(pk, "opus", 48_000) == pytest.approx(0, abs=50)


def test_reordered_packets_ok():
    pk = _stream(20_000, 50)
    pk[10], pk[11] = pk[11], pk[10]
    assert drift_us_per_hour(pk, "opus", 48_000) == pytest.approx(180_000, rel=0.01)


@pytest.mark.parametrize("pk", [[], [(0, 0)], [(0, 0), (20_000, 960)], None])
def test_too_few_packets(pk):
    with pytest.raises(InvalidInput):
        drift_us_per_hour(pk, "opus", 48_000)


def test_constant_arrival_invalid():
    with pytest.raises(InvalidInput):
        drift_us_per_hour([(5, 0), (5, 960), (5, 1920)], "opus", 48_000)


def test_unknown_codec():
    with pytest.raises(InvalidInput):
        drift_us_per_hour(_stream(10, 0), "g729x", 8_000)
