import time

import pytest

from mediakit import config  # noqa: F401  (package import sanity)
from mediakit.drift import drift_us_per_hour
from mediakit.errors import (InsufficientPacketsError, InvalidClockRateError, InvalidRtpValueError,
                             InvalidTimeValueError, MediaError, PacketOrderError, StreamKindError,
                             UnsupportedCodecError)

HOUR = 3_600_000_000


def stream(n, ppm=0, rate=48_000, frame_us=20_000, ts0=0, t0=0, jitter=None):
    """Packets every frame_us of arrival time; sender clock off by ppm."""
    out = []
    for i in range(n):
        arrival = t0 + i * frame_us + (jitter[i % len(jitter)] if jitter else 0)
        ticks = (i * frame_us * rate * (1_000_000 + ppm)) // 10**12
        out.append((arrival, (ts0 + ticks) % 2**32))
    return out


def test_no_drift():
    assert drift_us_per_hour(stream(1000), "opus", 48_000) == 0


def test_sender_fast_is_positive():
    # +10 ppm -> sender gains 36 000 µs per hour
    assert drift_us_per_hour(stream(1000, ppm=10, frame_us=100_000_000), "opus", 48_000) == 36_000


def test_sender_slow_is_negative():
    assert drift_us_per_hour(stream(1000, ppm=-25, frame_us=100_000_000), "opus", 48_000) == -90_000


def test_opus_uses_48k_even_if_signalling_says_24k():
    pkts = stream(500, ppm=10, frame_us=100_000_000)
    assert drift_us_per_hour(pkts, "opus", 24_000) == 36_000
    assert drift_us_per_hour(pkts, "OPUS", 16_000) == 36_000


def test_pcmu_8k():
    pkts = stream(500, ppm=-5, rate=8_000, frame_us=100_000_000)
    assert drift_us_per_hour(pkts, "pcmu", 8_000) == -18_000


def test_exactly_three_packets():
    pkts = [(0, 0), (1_000_000, 48_000), (2_000_000, 96_000)]
    assert drift_us_per_hour(pkts, "opus", 48_000) == 0


def test_least_squares_averages_out_jitter():
    # symmetric arrival jitter must not bias the slope
    pkts = stream(3000, ppm=20, frame_us=100_000, jitter=[0, 5_000, -5_000])
    assert abs(drift_us_per_hour(pkts, "opus", 48_000) - 72_000) < 500


def test_rtp_wrap_and_random_start_over_more_than_a_day():
    # 30 h at 1 packet / 10 s; 48 kHz wraps every ~24.8 h; random initial ts
    n = 30 * 360
    pkts = stream(n, ppm=7, frame_us=10_000_000, ts0=2**32 - 12345)
    assert any(b[1] < a[1] for a, b in zip(pkts, pkts[1:]))  # wraps
    assert drift_us_per_hour(pkts, "opus", 24_000) == 25_200


def test_one_day_at_50_pps_is_fast_enough():
    pkts = stream(24 * 3600 * 50, ppm=3)
    t = time.perf_counter()
    assert drift_us_per_hour(pkts, "opus", 24_000) == pytest.approx(10_800, abs=1)
    assert time.perf_counter() - t < 30


def test_returns_int():
    assert isinstance(drift_us_per_hour(stream(10, ppm=1), "opus", 48_000), int)


@pytest.mark.parametrize("pkts", [[], [(0, 0)], [(0, 0), (20_000, 960)]])
def test_fewer_than_three_packets(pkts):
    with pytest.raises(InsufficientPacketsError):
        drift_us_per_hour(pkts, "opus", 48_000)


def test_zero_arrival_span():
    with pytest.raises(InsufficientPacketsError):
        drift_us_per_hour([(5, 0), (5, 960), (5, 1920)], "opus", 48_000)


def test_arrival_backwards():
    with pytest.raises(PacketOrderError):
        drift_us_per_hour([(0, 0), (40_000, 1920), (20_000, 960)], "opus", 48_000)


@pytest.mark.parametrize("bad", [(0.5, 0), (True, 0), (-1, 0), ("0", 0), (0,), None, (0, 0, 0)])
def test_bad_arrival_or_shape(bad):
    pkts = [bad, (20_000, 960), (40_000, 1920)]
    with pytest.raises(InvalidTimeValueError):
        drift_us_per_hour(pkts, "opus", 48_000)


@pytest.mark.parametrize("ts", [-1, 2**32, 1.0, False])
def test_bad_rtp_ts(ts):
    with pytest.raises(InvalidRtpValueError):
        drift_us_per_hour([(0, ts), (20_000, 960), (40_000, 1920)], "opus", 48_000)


@pytest.mark.parametrize("rate", [0, -48_000, 48_000.0, True, None])
def test_bad_sample_rate(rate):
    with pytest.raises(InvalidClockRateError):
        drift_us_per_hour(stream(10), "opus", rate)


@pytest.mark.parametrize("codec", ["mp3", None, 5])
def test_unknown_codec(codec):
    with pytest.raises(UnsupportedCodecError):
        drift_us_per_hour(stream(10), codec, 48_000)


def test_video_codec_rejected():
    with pytest.raises(StreamKindError):
        drift_us_per_hour(stream(10, rate=90_000), "vp8", 90_000)


def test_errors_are_media_errors_not_value_errors():
    with pytest.raises(MediaError) as ei:
        drift_us_per_hour([], "opus", 48_000)
    assert not isinstance(ei.value, ValueError)


def test_not_iterable():
    with pytest.raises(InsufficientPacketsError):
        drift_us_per_hour(None, "opus", 48_000)
