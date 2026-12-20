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


@pytest.mark.parametrize(
    "codec,rate,expected",
    [
        ("opus", 48_000, 48_000),
        ("opus", 16_000, 48_000),  # SIP-gateway wideband: RFC 7587 clock is still 48k
        ("OPUS", 8_000, 48_000),
        ("vp8", 90_000, 90_000),
        ("h264", 90_000, 90_000),
        ("pcmu", 8_000, 8_000),
        ("pcma", 8_000, 8_000),
    ],
)
def test_clock_rate_for(codec, rate, expected):
    assert clock_rate_for(codec, rate) == expected


@pytest.mark.parametrize("bad", [0, -1, True, 16000.0, "16000", None])
def test_clock_rate_for_bad_rate(bad):
    with pytest.raises(InvalidClockRateError):
        clock_rate_for("opus", bad)


@pytest.mark.parametrize("bad", ["speex", "", None, 5])
def test_clock_rate_for_unknown_codec(bad):
    with pytest.raises(UnsupportedCodecError):
        clock_rate_for(bad, 8_000)


def audio(rtp_ts, sr=SenderReport(1_000_000, 0), codec="opus", rate=48_000):
    return StreamState(codec, rate, sr, rtp_ts)


def video(rtp_ts, sr=SenderReport(1_000_000, 0)):
    return StreamState("vp8", 90_000, sr, rtp_ts)


def test_in_sync():
    assert av_offset_us(audio(48_000), video(90_000)) == 0


def test_audio_ahead_positive():
    # audio packet captured 40 ms later than the video packet
    assert av_offset_us(audio(48_000 + 1_920), video(90_000)) == 40_000
    assert av_offset_us(audio(48_000), video(90_000 + 3_600)) == -40_000


def test_different_sr_wallclocks():
    a = audio(960, sr=SenderReport(5_000_000, 0))      # captured at 5.020 s
    v = video(0, sr=SenderReport(5_100_000, 0))        # captured at 5.100 s
    assert av_offset_us(a, v) == -80_000


def test_wideband_opus_uses_48k_clock():
    # 16 kHz signalled, but RTP ts advances at 48 kHz: 960 ticks == 20 ms
    a = audio(960, codec="opus", rate=16_000)
    assert av_offset_us(a, video(0)) == 20_000


def test_pcmu_audio():
    assert av_offset_us(audio(160, codec="pcmu", rate=8_000), video(0)) == 20_000


def test_wraparound_and_packet_before_sr():
    sr_a = SenderReport(10_000_000, 0xFFFFFF00)
    a = audio(0x100, sr=sr_a)  # 512 ticks after SR, across the wrap
    v = video(0, sr=SenderReport(10_000_000, 0))
    assert av_offset_us(a, v) == round(512 * 1_000_000 / 48_000)
    # packet earlier than its SR
    v2 = video(0xFFFFFFFF - 8_999, sr=SenderReport(1_000_000, 0))  # -9000 ticks
    assert av_offset_us(audio(0), v2) == 100_000


def test_exact_sum_rounded_once():
    # 1 tick @48k = 20.833 µs, 1 tick @90k = 11.111 µs -> 9.722 µs, rounded once
    assert av_offset_us(audio(1), video(1)) == 10


def test_half_rounds_away_from_zero():
    # 3 ticks @48k = 62.5 µs exactly
    assert av_offset_us(audio(3), video(0)) == 63
    a = StreamState("opus", 48_000, SenderReport(0, 3), 0)  # -62.5 µs
    v = StreamState("vp8", 90_000, SenderReport(0, 0), 0)
    assert av_offset_us(a, v) == -63


@pytest.mark.parametrize("which", ["audio", "video"])
def test_no_sender_report(which):
    a = audio(0, sr=None) if which == "audio" else audio(0)
    v = video(0, sr=None) if which == "video" else video(0)
    with pytest.raises(MissingSenderReportError):
        av_offset_us(a, v)


def test_errors_are_media_errors_not_valueerror():
    with pytest.raises(MediaError):
        av_offset_us(audio(0, sr=None), video(0))
    assert not issubclass(MissingSenderReportError, ValueError)


@pytest.mark.parametrize("bad", [-1, 1 << 32, True, 1.0])
def test_bad_rtp_ts(bad):
    with pytest.raises(InvalidRtpValueError):
        av_offset_us(audio(bad), video(0))
    with pytest.raises(InvalidRtpValueError):
        av_offset_us(audio(0, sr=SenderReport(0, bad)), video(0))


@pytest.mark.parametrize("bad", [1.5, True, "0", None])
def test_bad_ntp(bad):
    with pytest.raises(InvalidTimeValueError):
        av_offset_us(audio(0, sr=SenderReport(bad, 0)), video(0))


def test_not_a_stream():
    with pytest.raises(MediaError):
        av_offset_us(None, video(0))
