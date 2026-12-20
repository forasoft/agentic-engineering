import pytest

from mediakit.drift import drift_us_per_hour
from mediakit.errors import InvalidInput, MediaError


def _stream(ppm, *, rate=48_000, start_ts=0, hours=1.0, step_us=20_000, jitter=None):
    """Packets every step_us of arrival; media clock runs (1 + ppm/1e6) fast."""
    out = []
    n = int(hours * 3600e6 // step_us)
    for i in range(n + 1):
        arr = 5_000_000 + i * step_us
        ticks = (i * step_us * rate * (1_000_000 + ppm)) // 10**12
        if jitter:
            arr += jitter[i % len(jitter)]
        out.append((arr, (start_ts + ticks) & 0xFFFFFFFF))
    return out


def test_no_drift():
    assert drift_us_per_hour(_stream(0), "opus", 48000) == 0


@pytest.mark.parametrize("ppm,expected", [(10, 36_000), (-25, -90_000)])
def test_drift_sign_and_magnitude(ppm, expected):
    got = drift_us_per_hour(_stream(ppm), "opus", 48000)
    assert abs(got - expected) <= 2


def test_opus_uses_48k_clock_despite_signalled_24k():
    pk = _stream(10)
    assert drift_us_per_hour(pk, "opus", 24000) == drift_us_per_hour(pk, "OPUS", 48000)
    assert abs(drift_us_per_hour(pk, "opus", 24000) - 36_000) <= 2


def test_pcmu_8k():
    got = drift_us_per_hour(_stream(-5, rate=8000), "pcmu", 8000)
    assert abs(got - (-18_000)) <= 3


def test_rtp_wrap_over_long_call():
    # >24.8 h at 48 kHz wraps the 32-bit ts; also start near the wrap.
    pk = _stream(10, start_ts=0xFFFFF000, hours=26, step_us=1_000_000)
    assert abs(drift_us_per_hour(pk, "opus", 24000) - 36_000) <= 2


def test_jitter_averages_out():
    pk = _stream(10, jitter=[0, 3000, 500, 7000, 1500])
    assert abs(drift_us_per_hour(pk, "opus", 48000) - 36_000) < 200


def test_exact_three_packets():
    # 1 s of arrival, 48006 ticks = 1.000125 s of media -> +125 ppm -> 450_000 µs/h.
    pk = [(0, 0), (500_000, 24_000), (1_000_000, 48_006)]
    assert drift_us_per_hour(pk, "opus", 48000) == 450_000
    assert isinstance(drift_us_per_hour(pk, "opus", 48000), int)


@pytest.mark.parametrize("packets", [
    [],
    [(0, 0), (20_000, 960)],
    [(0, 0), (0, 960), (0, 1920)],              # no arrival spread
    [(0, 0), (20_000, 960), (10_000, 1920)],    # arrival goes backwards
    [(0, 0), (20_000, 960), (40_000, -1)],
    [(0, 0), (20_000, 960), (40_000, 2**32)],
    [(0, 0), (20_000, 960), (40.0, 1920)],      # float time
    [(0, 0), (20_000, 960), (True, 1920)],
    [(0, 0), (20_000, 960), (40_000,)],
    "abc",
    None,
])
def test_bad_packets(packets):
    with pytest.raises(InvalidInput):
        drift_us_per_hour(packets, "opus", 48000)


@pytest.mark.parametrize("codec,rate", [
    ("speex", 16000), ("vp8", 90000), (None, 48000),
    ("opus", 0), ("opus", -1), ("opus", 48000.0), ("opus", True),
])
def test_bad_codec_or_rate(codec, rate):
    with pytest.raises(InvalidInput):
        drift_us_per_hour(_stream(0, hours=0.01), codec, rate)


def test_errors_are_media_errors_not_valueerror():
    with pytest.raises(MediaError):
        drift_us_per_hour([], "opus", 48000)
    try:
        drift_us_per_hour([], "opus", 48000)
    except ValueError:  # pragma: no cover
        pytest.fail("must not be a ValueError")
    except MediaError:
        pass
