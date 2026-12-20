import pytest

from mediakit.errors import (
    InvalidClockRateError,
    InvalidRtpValueError,
    InvalidTimeValueError,
    MediaError,
    MissingSenderReportError,
    UnsupportedCodecError,
)
from mediakit.sync import SenderReport, StreamState, av_offset_us, clock_rate_for


@pytest.mark.parametrize("codec,rate,expected", [
    ("opus", 48_000, 48_000),
    ("opus", 16_000, 48_000),  # SIP-gateway wideband Opus: RTP clock still 48 kHz (RFC 7587)
    ("opus", 8_000, 48_000),
    ("OPUS", 16_000, 48_000),
    ("pcmu", 8_000, 8_000),
    ("pcma", 8_000, 8_000),
    ("vp8", 90_000, 90_000),
    ("h264", 90_000, 90_000),
    ("vp9", 90_000, 90_000),
])
def test_clock_rate_for(codec, rate, expected):
    assert clock_rate_for(codec, rate) == expected


@pytest.mark.parametrize("codec,rate,err", [
    ("speex", 16_000, UnsupportedCodecError),
    (None, 16_000, UnsupportedCodecError),
    ("opus", 0, InvalidClockRateError),
    ("opus", -48_000, InvalidClockRateError),
    ("opus", 48_000.0, InvalidClockRateError),
    ("opus", True, InvalidClockRateError),
])
def test_clock_rate_for_rejects(codec, rate, err):
    with pytest.raises(err):
        clock_rate_for(codec, rate)


def _audio(sr, ts, rate=48_000):
    return StreamState("opus", rate, sr, ts)


def _video(sr, ts):
    return StreamState("vp8", 90_000, sr, ts)


def test_in_sync():
    a = _audio(SenderReport(1_000_000, 0), 960)        # +20 ms
    v = _video(SenderReport(1_000_000, 0), 1800)       # +20 ms
    assert av_offset_us(a, v) == 0


def test_audio_ahead_positive():
    a = _audio(SenderReport(1_000_000, 1000), 1000 + 4800)   # captured at +100 ms
    v = _video(SenderReport(1_000_000, 5000), 5000)          # captured at 0
    assert av_offset_us(a, v) == 100_000
    assert av_offset_us(_audio(SenderReport(0, 0), 0), _video(SenderReport(50_000, 0), 0)) == -50_000


def test_wideband_opus_uses_48k_clock():
    # 20 ms Opus packet advances RTP ts by 960 even when signalled at 16 kHz
    a = _audio(SenderReport(0, 0), 960, rate=16_000)
    v = _video(SenderReport(0, 0), 1800)
    assert av_offset_us(a, v) == 0


def test_packet_before_sender_report():
    a = _audio(SenderReport(1_000_000, 4800), 0)  # 100 ms before SR
    v = _video(SenderReport(1_000_000, 0), 0)
    assert av_offset_us(a, v) == -100_000


def test_rtp_timestamp_wrap():
    a = _audio(SenderReport(0, 0xFFFFFF00), 0x100)  # 0x200 ticks after SR
    v = _video(SenderReport(0, 0), 0)
    assert av_offset_us(a, v) == round(0x200 * 1_000_000 / 48_000)


def test_rounded_once_half_away_from_zero():
    # video 1 tick = 11.11.. us; audio exactly 0 -> -11.1 -> -11
    assert av_offset_us(_audio(SenderReport(0, 0), 0), _video(SenderReport(0, 0), 1)) == -11
    # opus 1 tick = 125/6 us, video 3 ticks = 300/9 us -> exactly -12.5 us
    assert av_offset_us(_audio(SenderReport(0, 0), 1), _video(SenderReport(0, 0), 3)) == -13
    # +25 us on audio wall clock -> exactly +12.5 us (banker's rounding would give 12)
    assert av_offset_us(_audio(SenderReport(25, 0), 1), _video(SenderReport(0, 0), 3)) == 13


def test_missing_sender_report():
    with pytest.raises(MissingSenderReportError):
        av_offset_us(_audio(None, 0), _video(SenderReport(0, 0), 0))
    with pytest.raises(MissingSenderReportError):
        av_offset_us(_audio(SenderReport(0, 0), 0), _video(None, 0))
    with pytest.raises(MediaError):
        av_offset_us(_audio(None, 0), _video(None, 0))


@pytest.mark.parametrize("ntp,ts,err", [
    (1.5, 0, InvalidTimeValueError),
    (True, 0, InvalidTimeValueError),
    (0, -1, InvalidRtpValueError),
    (0, 1 << 32, InvalidRtpValueError),
    (0, 1.0, InvalidRtpValueError),
])
def test_sender_report_validation(ntp, ts, err):
    with pytest.raises(err):
        SenderReport(ntp, ts)


def test_stream_state_validation():
    with pytest.raises(InvalidRtpValueError):
        _audio(SenderReport(0, 0), 1 << 32)
    with pytest.raises(UnsupportedCodecError):
        StreamState("g729", 8_000, None, 0)
    with pytest.raises(MediaError):
        StreamState("opus", 48_000, (0, 0), 0)


def test_errors_are_not_value_errors():
    assert not issubclass(MissingSenderReportError, ValueError)
