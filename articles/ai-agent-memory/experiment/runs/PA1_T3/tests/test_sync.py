import pytest

from mediakit.errors import (
    InvalidClockRateError, InvalidInput, InvalidRtpValueError,
    InvalidTimeValueError, MediaError, MissingSenderReportError,
    UnsupportedCodecError,
)
from mediakit.sync import SenderReport, StreamState, av_offset_us, clock_rate_for


@pytest.mark.parametrize("codec,rate,expected", [
    ("opus", 48_000, 48_000),
    ("opus", 16_000, 48_000),   # SIP-gateway wideband: RTP clock still 48 kHz (RFC 7587)
    ("OPUS", 8_000, 48_000),
    ("vp8", 90_000, 90_000),
    ("h264", 90_000, 90_000),
    ("pcmu", 8_000, 8_000),
    ("pcma", 8_000, 8_000),
])
def test_clock_rate_for(codec, rate, expected):
    assert clock_rate_for(codec, rate) == expected


@pytest.mark.parametrize("codec,rate,err", [
    ("speex", 16_000, UnsupportedCodecError),
    (None, 16_000, UnsupportedCodecError),
    ("opus", 0, InvalidClockRateError),
    ("opus", True, InvalidClockRateError),
    ("opus", 16_000.0, InvalidClockRateError),
])
def test_clock_rate_for_errors(codec, rate, err):
    with pytest.raises(err):
        clock_rate_for(codec, rate)


def _a(sr, ts, rate=48_000):
    return StreamState("opus", rate, sr, ts)


def _v(sr, ts):
    return StreamState("vp8", 90_000, sr, ts)


def test_in_sync():
    a = _a(SenderReport(1_000_000, 0), 4800)     # +100 ms
    v = _v(SenderReport(1_000_000, 0), 9000)     # +100 ms
    assert av_offset_us(a, v) == 0


def test_audio_ahead_positive():
    a = _a(SenderReport(1_000_000, 1000), 1000 + 9600)   # 1.2 s
    v = _v(SenderReport(1_000_000, 5000), 5000 + 90_000)  # 2.0 s
    assert av_offset_us(a, v) == -800_000
    assert av_offset_us(_a(SenderReport(2_000_000, 0), 0),
                        _v(SenderReport(1_960_000, 0), 0)) == 40_000


def test_wideband_opus_from_gateway_uses_48k():
    # 16 kHz signalled, but 960 ticks are still 20 ms.
    a = _a(SenderReport(0, 0), 960, rate=16_000)
    v = _v(SenderReport(0, 0), 1800)
    assert av_offset_us(a, v) == 0


def test_rtp_wrap_and_packet_before_sr():
    a = _a(SenderReport(10_000_000, 0xFFFFFC00), 0x00000380)  # +1920 ticks = 40 ms
    with pytest.raises(InvalidRtpValueError):
        _v(SenderReport(10_000_000, 100), -3500)
    v = _v(SenderReport(10_000_000, 3700), 100)               # -40 ms
    assert av_offset_us(a, v) == 80_000


def test_rounding_once_half_away_from_zero():
    # video 1 tick = 11.11 µs; audio exact. Diff -11.11 -> -11
    a = _a(SenderReport(0, 0), 0)
    assert av_offset_us(a, _v(SenderReport(0, 0), 1)) == -11
    # audio 1 tick @48k = 20.8333; video 2 ticks = 22.2222 -> -1.3889 -> -1
    assert av_offset_us(_a(SenderReport(0, 0), 1), _v(SenderReport(0, 0), 2)) == -1
    # exact .5: 3 ticks @48k = 62.5 µs
    assert av_offset_us(_a(SenderReport(0, 0), 3), _v(SenderReport(0, 0), 0)) == 63
    assert av_offset_us(_a(SenderReport(0, 0), 0xFFFFFFFD),
                        _v(SenderReport(0, 0), 0)) == -63


def test_pcmu_audio():
    a = StreamState("pcmu", 8_000, SenderReport(500_000, 0), 160)   # +20 ms
    v = StreamState("h264", 90_000, SenderReport(500_000, 0), 0)
    assert av_offset_us(a, v) == 20_000


@pytest.mark.parametrize("which", ["audio", "video"])
def test_missing_sender_report(which):
    sr = SenderReport(0, 0)
    a = _a(None if which == "audio" else sr, 0)
    v = _v(None if which == "video" else sr, 0)
    with pytest.raises(MissingSenderReportError):
        av_offset_us(a, v)


def test_swapped_streams_rejected():
    sr = SenderReport(0, 0)
    with pytest.raises(InvalidInput):
        av_offset_us(_v(sr, 0), _a(sr, 0))
    with pytest.raises(InvalidInput):
        av_offset_us(_a(sr, 0), object())


@pytest.mark.parametrize("ntp,ts,err", [
    (-1, 0, InvalidTimeValueError),
    (1.5, 0, InvalidTimeValueError),
    (True, 0, InvalidTimeValueError),
    (0, 1 << 32, InvalidRtpValueError),
    (0, -1, InvalidRtpValueError),
    (0, False, InvalidRtpValueError),
])
def test_sender_report_validation(ntp, ts, err):
    with pytest.raises(err):
        SenderReport(ntp, ts)


def test_stream_state_validation():
    with pytest.raises(UnsupportedCodecError):
        StreamState("speex", 16_000, None, 0)
    with pytest.raises(InvalidInput):
        StreamState("opus", 48_000, (0, 0), 0)
    with pytest.raises(InvalidRtpValueError):
        StreamState("opus", 48_000, None, 1 << 32)


def test_errors_are_media_errors_not_value_errors():
    for e in (MissingSenderReportError, UnsupportedCodecError, InvalidRtpValueError):
        assert issubclass(e, MediaError) and not issubclass(e, ValueError)
