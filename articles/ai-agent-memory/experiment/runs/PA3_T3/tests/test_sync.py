import pytest

from mediakit.errors import (
    InvalidClockRateError, InvalidRtpValueError, InvalidTimeValueError,
    MediaError, MissingSenderReportError, UnsupportedCodecError,
)
from mediakit.sync import SenderReport, StreamState, av_offset_us, clock_rate_for


@pytest.mark.parametrize("codec,rate,expected", [
    ("opus", 48_000, 48_000),
    ("opus", 16_000, 48_000),   # SIP gateway wideband Opus: RFC 7587 clock is still 48k
    ("OPUS", 8_000, 48_000),
    ("vp8", 90_000, 90_000),
    ("h264", 90_000, 90_000),
    ("pcmu", 8_000, 8_000),
    ("pcma", 8_000, 8_000),
    ("g722", 16_000, 8_000),
])
def test_clock_rate_for(codec, rate, expected):
    assert clock_rate_for(codec, rate) == expected


@pytest.mark.parametrize("codec,rate,exc", [
    ("speex", 16_000, UnsupportedCodecError),
    (None, 48_000, UnsupportedCodecError),
    ("opus", 0, InvalidClockRateError),
    ("opus", -16_000, InvalidClockRateError),
    ("opus", True, InvalidClockRateError),
    ("opus", 16_000.0, InvalidClockRateError),
])
def test_clock_rate_for_rejects(codec, rate, exc):
    with pytest.raises(exc):
        clock_rate_for(codec, rate)
    assert issubclass(exc, MediaError) and not issubclass(exc, ValueError)


def _a(ts, sr=SenderReport(1_000_000_000, 10_000), codec="opus", rate=48_000):
    return StreamState(codec, rate, sr, ts)


def _v(ts, sr=SenderReport(1_000_000_000, 500_000)):
    return StreamState("vp8", 90_000, sr, ts)


def test_in_sync_is_zero():
    assert av_offset_us(_a(10_000 + 48_000), _v(500_000 + 90_000)) == 0


def test_audio_ahead_positive():
    # audio packet captured 100 ms after the video packet
    assert av_offset_us(_a(10_000 + 4_800), _v(500_000)) == 100_000
    assert av_offset_us(_a(10_000), _v(500_000 + 9_000)) == -100_000


def test_different_sr_wallclocks():
    audio = _a(10_000, sr=SenderReport(2_000_040_000, 10_000))
    video = _v(500_000, sr=SenderReport(2_000_000_000, 500_000))
    assert av_offset_us(audio, video) == 40_000


def test_sip_gateway_opus_16k_uses_48k_clock():
    # signalling says 16 kHz, but RTP ts advances at 48 kHz: 960 ticks = 20 ms
    audio = _a(10_000 + 960, rate=16_000)
    assert av_offset_us(audio, _v(500_000)) == 20_000


def test_packet_before_sr_and_wrap():
    audio = _a(2**32 - 480, sr=SenderReport(5_000_000, 480))  # wraps: -960 ticks = -20 ms
    video = _v(5, sr=SenderReport(5_000_000, 5))
    assert av_offset_us(audio, video) == -20_000


def test_rounded_once_half_away_from_zero():
    # 1 tick at 90 kHz = 11.11 µs; 1 tick at 48 kHz = 20.833 µs -> exact diff 9.72 -> 10
    assert av_offset_us(_a(10_001), _v(500_001)) == 10
    # 3 ticks @90k = 33.33.., 2 ticks @48k = 41.66.. -> 8.33 -> 8 (no per-stream rounding)
    assert av_offset_us(_a(10_002), _v(500_003)) == 8
    # 125 µs - 122.22 µs = 2.78 -> 3
    pcmu = StreamState("pcmu", 8_000, SenderReport(0, 0), 1)       # +125 µs
    video = StreamState("h264", 90_000, SenderReport(0, 0), 11)    # +122.22 µs
    assert av_offset_us(pcmu, video) == 3


@pytest.mark.parametrize("which", ["audio", "video"])
def test_missing_sender_report(which):
    audio = _a(10_000, sr=None) if which == "audio" else _a(10_000)
    video = _v(500_000, sr=None) if which == "video" else _v(500_000)
    with pytest.raises(MissingSenderReportError):
        av_offset_us(audio, video)


@pytest.mark.parametrize("audio,exc", [
    (StreamState("opus", 48_000, SenderReport(0, 0), 2**32), InvalidRtpValueError),
    (StreamState("opus", 48_000, SenderReport(0, -1), 0), InvalidRtpValueError),
    (StreamState("opus", 48_000, SenderReport(0, 0), True), InvalidRtpValueError),
    (StreamState("opus", 48_000, SenderReport(1.5, 0), 0), InvalidTimeValueError),
    (StreamState("opus", 48_000, SenderReport(-1, 0), 0), InvalidTimeValueError),
    (StreamState("opus", 48_000, (0, 0), 0), InvalidTimeValueError),
    (StreamState("mp3", 48_000, SenderReport(0, 0), 0), UnsupportedCodecError),
    ("not a stream", InvalidTimeValueError),
])
def test_invalid_input(audio, exc):
    with pytest.raises(exc):
        av_offset_us(audio, _v(500_000))
