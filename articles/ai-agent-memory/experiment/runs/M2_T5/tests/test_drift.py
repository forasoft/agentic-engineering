import pytest

from mediakit.drift import drift_us_per_hour
from mediakit.errors import InvalidInput, MediaError

HOUR_US = 3_600_000_000


def _stream(ppm, hours, step_us=20_000, rate=48_000, ts0=0, every=1):
    """Packets every step_us; sender clock runs `ppm` parts-per-million fast."""
    out = []
    n = int(hours * HOUR_US // step_us)
    for i in range(0, n + 1, every):
        arr = 10**12 + i * step_us
        ticks = round(i * step_us * rate * (1 + ppm / 1e6) / 1_000_000)
        out.append((arr, (ts0 + ticks) % (1 << 32)))
    return out


def test_no_drift():
    pk = [(i * 20_000, i * 960) for i in range(100)]
    assert drift_us_per_hour(pk, "opus", 48000) == pytest.approx(0, abs=1e-6)


def test_positive_when_sender_fast():
    pk = _stream(10, 1)  # 10 ppm fast -> +36_000 µs per hour
    assert drift_us_per_hour(pk, "opus", 48000) == pytest.approx(36_000, rel=1e-3)


def test_negative_when_sender_slow():
    pk = _stream(-5, 1)
    assert drift_us_per_hour(pk, "opus", 48000) == pytest.approx(-18_000, rel=1e-3)


def test_opus_uses_48k_not_signalled_sample_rate():
    # SIP gateway signals 24 kHz but Opus RTP clock is always 48 kHz.
    pk = [(i * 20_000, i * 960) for i in range(50)]
    assert drift_us_per_hour(pk, "opus", 24000) == pytest.approx(0, abs=1e-6)


def test_multi_day_call_with_rtp_wrap():
    # 30 h at 48 kHz wraps the 32-bit timestamp (~24.85 h); start near wrap.
    pk = _stream(2, 30, ts0=(1 << 32) - 48_000, every=50)
    assert drift_us_per_hour(pk, "opus", 24000) == pytest.approx(7_200, rel=1e-3)


def test_jittered_arrivals_least_squares():
    import random
    rng = random.Random(1)
    pk = []
    for i in range(20_000):
        ts = i * 960
        true_arr = round(i * 20_000 / (1 + 20e-6))  # sender 20 ppm fast
        pk.append((true_arr + rng.randint(0, 30_000), ts))
    pk.sort()
    assert drift_us_per_hour(pk, "opus", 48000) == pytest.approx(72_000, rel=0.05)


def test_pcmu_8k():
    pk = [(i * 20_000, i * 160) for i in range(10)]
    assert drift_us_per_hour(pk, "PCMU", 8000) == pytest.approx(0, abs=1e-6)


@pytest.mark.parametrize("pk", [[], [(0, 0)], [(0, 0), (20_000, 960)]])
def test_fewer_than_three_packets(pk):
    with pytest.raises(InvalidInput):
        drift_us_per_hour(pk, "opus", 48000)


@pytest.mark.parametrize("pk", [
    [(0, 0), (1, 960), (2, 1.5)],
    [(0, 0), (True, 960), (2, 1920)],
    [(0, 0), (20_000, 960), (40_000, 1 << 32)],
    [(0, 0), (20_000, 960), (40_000, -1)],
    [(0, 0), (40_000, 960), (20_000, 1920)],
    [(0, 0), (0, 960), (0, 1920)],
    [(0, 0), (1, 1), (2,)],
])
def test_invalid_packets(pk):
    with pytest.raises(InvalidInput):
        drift_us_per_hour(pk, "opus", 48000)


@pytest.mark.parametrize("codec,rate", [("g729", 8000), (None, 48000),
                                        ("opus", 0), ("opus", True), ("opus", 48000.0)])
def test_invalid_codec_or_rate(codec, rate):
    pk = [(i * 20_000, i * 960) for i in range(5)]
    with pytest.raises(MediaError):
        drift_us_per_hour(pk, codec, rate)
