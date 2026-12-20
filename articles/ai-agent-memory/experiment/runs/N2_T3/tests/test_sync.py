import pytest

from mediakit.errors import InvalidInput, SyncUnavailable
from mediakit.sync import SenderReport, StreamState, av_offset_us, clock_rate_for


@pytest.mark.parametrize("codec,rate,expected", [
    ("opus", 48_000, 48_000),
    ("opus", 16_000, 48_000),  # SIP-bridged wideband Opus: RTP clock still 48k
    ("OPUS", 8_000, 48_000),
    ("pcmu", 8_000, 8_000),
    ("pcma", 8_000, 8_000),
    ("g722", 16_000, 8_000),
    ("vp8", 0, 90_000),
    ("h264", 48_000, 90_000),
    ("vp9", 90_000, 90_000),
    ("av1", 90_000, 90_000),
    ("l16", 44_100, 44_100),
])
def test_clock_rate_for(codec, rate, expected):
    assert clock_rate_for(codec, rate) == expected


@pytest.mark.parametrize("codec,rate", [("l16", 0), ("l16", -1), ("l16", None), ("", 8000), (None, 8000)])
def test_clock_rate_for_invalid(codec, rate):
    with pytest.raises(InvalidInput):
        clock_rate_for(codec, rate)


def _audio(rtp_ts, sr=SenderReport(ntp_us=1_000_000, rtp_ts=10_000), rate=48_000):
    return StreamState("opus", rate, sr, rtp_ts)


def _video(rtp_ts, sr=SenderReport(ntp_us=1_000_000, rtp_ts=500_000)):
    return StreamState("vp8", 90_000, sr, rtp_ts)


def test_in_sync():
    assert av_offset_us(_audio(10_000 + 4_800), _video(500_000 + 9_000)) == 0


def test_audio_ahead_positive():
    # audio captured 20 ms after video
    assert av_offset_us(_audio(10_000 + 960), _video(500_000)) == 20_000


def test_video_ahead_negative():
    assert av_offset_us(_audio(10_000), _video(500_000 + 3_000)) == -33_333


def test_different_sr_wallclocks():
    a = _audio(10_000, sr=SenderReport(ntp_us=2_000_000, rtp_ts=10_000))
    assert av_offset_us(a, _video(500_000)) == 1_000_000


def test_wideband_opus_uses_48k_clock():
    # 16 kHz-signalled Opus: 960 ticks are still 20 ms, not 60 ms.
    assert av_offset_us(_audio(10_000 + 960, rate=16_000), _video(500_000)) == 20_000


def test_packet_before_sender_report():
    assert av_offset_us(_audio(10_000 - 960), _video(500_000)) == -20_000


def test_rtp_timestamp_wrap():
    a = _audio(0x100, sr=SenderReport(ntp_us=1_000_000, rtp_ts=0xFFFFFFFF - 959 + 0x100))
    assert av_offset_us(a, _video(500_000)) == 20_000


@pytest.mark.parametrize("which", ["audio", "video"])
def test_no_sender_report(which):
    a = _audio(10_000, sr=None) if which == "audio" else _audio(10_000)
    v = _video(500_000, sr=None) if which == "video" else _video(500_000)
    with pytest.raises(SyncUnavailable, match=which):
        av_offset_us(a, v)
    with pytest.raises(InvalidInput):
        av_offset_us(a, v)
