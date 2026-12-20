import pytest

from mediakit.errors import (
    InvalidClockRateError, InvalidRtpValueError, InvalidTimeValueError,
    MediaError, MissingSenderReportError, UnknownCodecError,
)
from mediakit.sync import SenderReport, StreamState, av_offset_us, clock_rate_for


@pytest.mark.parametrize("codec,rate,expected", [
    ("opus", 48_000, 48_000),
    ("opus", 16_000, 48_000),   # SIP-gateway wideband: RTP clock is still 48k (RFC 7587)
    ("opus", 8_000, 48_000),
    ("OPUS", 16_000, 48_000),
    ("vp8", 90_000, 90_000),
    ("h264", 90_000, 90_000),
    ("pcmu", 8_000, 8_000),
])
def test_clock_rate_for(codec, rate, expected):
    assert clock_rate_for(codec, rate) == expected


@pytest.mark.parametrize("codec,rate,err", [
    ("speex", 16_000, UnknownCodecError),
    (None, 16_000, UnknownCodecError),
    ("opus", 0, InvalidClockRateError),
    ("opus", True, InvalidClockRateError),
    ("opus", 16_000.0, InvalidClockRateError),
])
def test_clock_rate_for_rejects(codec, rate, err):
    with pytest.raises(err):
        clock_rate_for(codec, rate)
    assert issubclass(err, MediaError) and not issubclass(err, ValueError)


def audio(ts, sr=SenderReport(ntp_us=1_000_000, rtp_ts=1000), rate=48_000):
    return StreamState("opus", rate, sr, ts)


def video(ts, sr=SenderReport(ntp_us=1_000_000, rtp_ts=5000)):
    return StreamState("vp8", 90_000, sr, ts)


def test_in_sync():
    assert av_offset_us(audio(1000 + 960), video(5000 + 1800)) == 0


def test_audio_ahead_positive():
    # audio packet captured 20 ms after the video packet
    assert av_offset_us(audio(1000 + 960), video(5000)) == 20_000
    assert av_offset_us(audio(1000), video(5000 + 1800)) == -20_000


def test_sip_gateway_wideband_opus_uses_48k_clock():
    # 960 ticks is 20 ms at 48 kHz (would be 60 ms if 16 kHz were used)
    assert av_offset_us(audio(1000 + 960, rate=16_000), video(5000)) == 20_000


def test_different_sr_wallclocks():
    a = audio(0, sr=SenderReport(ntp_us=10_500_000, rtp_ts=0))
    v = video(90_000, sr=SenderReport(ntp_us=10_000_000, rtp_ts=0))
    assert av_offset_us(a, v) == -500_000


def test_rtp_timestamp_wrap():
    a = audio(0x100, sr=SenderReport(ntp_us=0, rtp_ts=0xFFFFFFFF - 0xFF))  # +512 ticks
    v = video(0, sr=SenderReport(ntp_us=0, rtp_ts=0))
    assert av_offset_us(a, v) == 10_667  # 512/48000 s = 10666.67 µs


def test_packet_before_sender_report():
    assert av_offset_us(audio(1000 - 480), video(5000)) == -10_000


def test_rounded_once_half_away_from_zero():
    # audio +1 tick @48k = 20.833 µs; video +1 tick @90k = 11.111 µs -> 9.72 -> 10
    assert av_offset_us(audio(1001), video(5001)) == 10
    # exact halves: 1 tick @48k - 3 ticks @90k = 20.8333 - 33.3333 = -12.5 -> -13
    assert av_offset_us(audio(1001), video(5003)) == -13
    assert av_offset_us(audio(1003), video(5001)) == 51  # 62.5 - 11.11 = 51.39
    assert av_offset_us(audio(1003), video(5000)) == 63  # +62.5 -> 63 (not banker's 62)


def test_no_sender_report():
    with pytest.raises(MissingSenderReportError):
        av_offset_us(audio(0, sr=None), video(0))
    with pytest.raises(MissingSenderReportError):
        av_offset_us(audio(0), video(0, sr=None))


@pytest.mark.parametrize("a,err", [
    (StreamState("opus", 48_000, SenderReport(1.5, 0), 0), InvalidTimeValueError),
    (StreamState("opus", 48_000, SenderReport(True, 0), 0), InvalidTimeValueError),
    (StreamState("opus", 48_000, SenderReport(0, -1), 0), InvalidRtpValueError),
    (StreamState("opus", 48_000, SenderReport(0, 0), 1 << 32), InvalidRtpValueError),
    (StreamState("opus", 48_000, SenderReport(0, 0), False), InvalidRtpValueError),
    (StreamState("g729", 8_000, SenderReport(0, 0), 0), UnknownCodecError),
])
def test_invalid_input(a, err):
    with pytest.raises(err):
        av_offset_us(a, video(0))
