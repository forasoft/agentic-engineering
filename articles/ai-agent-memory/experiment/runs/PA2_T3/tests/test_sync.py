import pytest

from mediakit.errors import (
    InvalidClockRateError, InvalidRtpValueError, InvalidTimeValueError,
    MediaError, MissingSenderReportError, UnsupportedCodecError,
)
from mediakit.sync import SenderReport, StreamState, av_offset_us, clock_rate_for


@pytest.mark.parametrize("codec,rate,expected", [
    ("opus", 48000, 48000),
    ("opus", 16000, 48000),   # SIP-gateway wideband Opus: RTP clock still 48k
    ("OPUS", 8000, 48000),
    ("pcmu", 8000, 8000),
    ("pcma", 8000, 8000),
    ("g722", 16000, 8000),
    ("vp8", 90000, 90000),
    ("h264", 90000, 90000),
    ("vp9", 90000, 90000),
])
def test_clock_rate_for(codec, rate, expected):
    assert clock_rate_for(codec, rate) == expected


@pytest.mark.parametrize("rate", [0, -1, True, 16000.0, "16000", None])
def test_clock_rate_bad_rate(rate):
    with pytest.raises(InvalidClockRateError):
        clock_rate_for("opus", rate)


@pytest.mark.parametrize("codec", ["speex", "", None, 5])
def test_clock_rate_unknown_codec(codec):
    with pytest.raises(UnsupportedCodecError):
        clock_rate_for(codec, 8000)


def audio(ts, sr=SenderReport(1_000_000, 0), codec="opus", rate=48000):
    return StreamState(codec, rate, sr, ts)


def video(ts, sr=SenderReport(1_000_000, 0)):
    return StreamState("vp8", 90000, sr, ts)


def test_in_sync():
    # 20 ms after each SR on both streams
    assert av_offset_us(audio(960), video(1800)) == 0


def test_audio_ahead_positive():
    assert av_offset_us(audio(48_000), video(0)) == 1_000_000
    assert av_offset_us(audio(0), video(90_000)) == -1_000_000


def test_different_sr_wallclocks():
    a = audio(0, SenderReport(5_040_000, 100))
    v = video(0, SenderReport(5_000_000, 0))
    # audio packet is 100 ticks before its SR
    assert av_offset_us(a, v) == 37_917  # 40 000 - 2083.33


def test_sip_gateway_wideband_opus_uses_48k():
    a = audio(48_000, codec="opus", rate=16000)
    assert av_offset_us(a, video(0)) == 1_000_000


def test_rtp_ts_wrap():
    a = audio(100, SenderReport(1_000_000, 2**32 - 860))  # +960 ticks across wrap
    assert av_offset_us(a, video(1800)) == 0


def test_packet_before_sr():
    a = audio(0, SenderReport(1_000_000, 4800))  # 100 ms before SR
    assert av_offset_us(a, video(0)) == -100_000


def test_exact_math_rounded_once():
    # audio 1 tick = 20.833.. µs, video 1 tick = 11.111.. µs -> 9.722.. -> 10
    assert av_offset_us(audio(1), video(1)) == 10
    assert av_offset_us(audio(0), video(3)) == -33  # -33.333..


def test_half_rounds_away_from_zero():
    v = StreamState("vp8", 90000, SenderReport(0, 0), 0)
    a = StreamState("opus", 48000, SenderReport(0, 0), 3)  # 62.5 µs
    assert av_offset_us(a, v) == 63
    a = StreamState("opus", 48000, SenderReport(0, 3), 0)  # -62.5 µs
    assert av_offset_us(a, v) == -63


def test_missing_sr():
    with pytest.raises(MissingSenderReportError):
        av_offset_us(audio(0, sr=None), video(0))
    with pytest.raises(MissingSenderReportError):
        av_offset_us(audio(0), video(0, sr=None))
    assert issubclass(MissingSenderReportError, MediaError)
    assert not issubclass(MissingSenderReportError, ValueError)


@pytest.mark.parametrize("ts", [-1, 2**32, True, 1.0])
def test_bad_rtp_ts(ts):
    with pytest.raises(InvalidRtpValueError):
        av_offset_us(audio(ts), video(0))
    with pytest.raises(InvalidRtpValueError):
        av_offset_us(audio(0, SenderReport(0, ts)), video(0))


@pytest.mark.parametrize("ntp", [-1, 1.5, True, None])
def test_bad_ntp(ntp):
    with pytest.raises(InvalidTimeValueError):
        av_offset_us(audio(0, SenderReport(ntp, 0)), video(0))


def test_bad_stream_type():
    with pytest.raises(MediaError):
        av_offset_us(None, video(0))


def test_unknown_codec_in_stream():
    with pytest.raises(UnsupportedCodecError):
        av_offset_us(audio(0, codec="speex"), video(0))
