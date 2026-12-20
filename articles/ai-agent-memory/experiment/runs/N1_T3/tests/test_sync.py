import pytest

from mediakit.errors import InvalidInput
from mediakit.sync import SenderReport, StreamState, av_offset_us, clock_rate_for


@pytest.mark.parametrize("codec,rate,expected", [
    ("opus", 48000, 48000),
    ("opus", 16000, 48000),   # SIP gateway wideband Opus: RTP clock still 48k
    ("OPUS", 8000, 48000),
    ("vp8", 90000, 90000),
    ("h264", 0, 90000),
    ("pcmu", 8000, 8000),
    ("g722", 16000, 8000),
])
def test_clock_rate_for(codec, rate, expected):
    assert clock_rate_for(codec, rate) == expected


def test_clock_rate_unknown_codec():
    with pytest.raises(InvalidInput):
        clock_rate_for("speex", 16000)


def _audio(rtp_ts, sr=SenderReport(1_000_000, 1000), rate=48000):
    return StreamState("opus", rate, sr, rtp_ts)


def _video(rtp_ts, sr=SenderReport(1_000_000, 5000)):
    return StreamState("vp8", 90000, sr, rtp_ts)


def test_in_sync():
    assert av_offset_us(_audio(1000 + 960), _video(5000 + 1800)) == 0


def test_audio_ahead_positive():
    # audio captured 20 ms after SR, video at SR time
    assert av_offset_us(_audio(1000 + 960), _video(5000)) == 20_000


def test_video_ahead_negative():
    assert av_offset_us(_audio(1000), _video(5000 + 3000)) == -33_333


def test_wideband_opus_uses_48k_clock():
    # 16 kHz signalled, but 960 ticks are still 20 ms
    assert av_offset_us(_audio(1000 + 960, rate=16000), _video(5000)) == 20_000


def test_different_sr_times_and_wrap():
    a = _audio(0x10, sr=SenderReport(2_000_000, 0xFFFFFFF0))  # +32 ticks across wrap
    v = _video(100, sr=SenderReport(1_990_000, 100))
    assert av_offset_us(a, v) == 10_000 + round(32 * 1e6 / 48000)


def test_packet_before_sr():
    assert av_offset_us(_audio(1000 - 480), _video(5000)) == -10_000


@pytest.mark.parametrize("which", ["audio", "video"])
def test_missing_sr(which):
    a = _audio(1000, sr=None) if which == "audio" else _audio(1000)
    v = _video(5000, sr=None) if which == "video" else _video(5000)
    with pytest.raises(InvalidInput):
        av_offset_us(a, v)
