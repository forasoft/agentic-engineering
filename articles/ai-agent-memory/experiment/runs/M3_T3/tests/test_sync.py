import pytest

from mediakit.errors import InvalidInput, MediaError, NoSenderReport
from mediakit.sync import SenderReport, StreamState, av_offset_us, clock_rate_for


@pytest.mark.parametrize("codec,rate,expected", [
    ("opus", 48000, 48000),
    ("opus", 16000, 48000),  # SIP-gateway wideband: RTP clock is still 48 kHz
    ("OPUS", 16000, 48000),
    ("vp8", 90000, 90000),
    ("h264", 90000, 90000),
    ("pcmu", 8000, 8000),
    ("pcma", 8000, 8000),
])
def test_clock_rate_for(codec, rate, expected):
    assert clock_rate_for(codec, rate) == expected


@pytest.mark.parametrize("codec,rate", [
    ("speex", 16000), ("", 48000), (None, 48000), ("opus", 0), ("opus", -1),
    ("opus", 48000.0), ("opus", True), ("opus", "48000"),
])
def test_clock_rate_for_bad_input(codec, rate):
    with pytest.raises(InvalidInput):
        clock_rate_for(codec, rate)


def audio(sr, ts, rate=48000):
    return StreamState("opus", rate, sr, ts)


def video(sr, ts):
    return StreamState("vp8", 90000, sr, ts)


def test_in_sync():
    a = audio(SenderReport(1_000_000, 1000), 1000 + 48_000)  # +1 s
    v = video(SenderReport(1_000_000, 5000), 5000 + 90_000)  # +1 s
    assert av_offset_us(a, v) == 0


def test_audio_ahead_positive():
    a = audio(SenderReport(1_000_000, 0), 48 * 100)  # +100 ms
    v = video(SenderReport(1_000_000, 0), 0)
    assert av_offset_us(a, v) == 100_000
    assert av_offset_us(audio(SenderReport(1_000_000, 0), 0),
                        video(SenderReport(1_000_000, 0), 90 * 40)) == -40_000


def test_sr_ntp_difference_counts():
    a = audio(SenderReport(2_000_000, 0), 0)
    v = video(SenderReport(1_500_000, 0), 0)
    assert av_offset_us(a, v) == 500_000


def test_wideband_opus_uses_48k_clock():
    # 960 ticks = 20 ms at 48 kHz (would be 60 ms if 16 kHz were wrongly used)
    a = audio(SenderReport(0, 0), 960, rate=16000)
    v = video(SenderReport(0, 0), 0)
    assert av_offset_us(a, v) == 20_000


def test_packet_before_sr_and_wraparound():
    a = audio(SenderReport(10_000_000, 100), (100 - 4800) % 2**32)  # -4800 ticks = -100 ms, wraps
    v = video(SenderReport(10_000_000, 0xFFFFFFF0), 0xFFFFFFF0 + 9000 - 2**32)  # +9000, wraps
    assert av_offset_us(a, v) == -100_000 - 100_000


def test_pcmu_and_h264():
    a = StreamState("pcmu", 8000, SenderReport(0, 0), 80)  # 10 ms
    v = StreamState("h264", 90000, SenderReport(0, 0), 0)
    assert av_offset_us(a, v) == 10_000


@pytest.mark.parametrize("a_sr,v_sr", [(None, SenderReport(0, 0)), (SenderReport(0, 0), None), (None, None)])
def test_no_sender_report(a_sr, v_sr):
    with pytest.raises(NoSenderReport) as e:
        av_offset_us(audio(a_sr, 0), video(v_sr, 0))
    assert isinstance(e.value, MediaError)


@pytest.mark.parametrize("a,v", [
    (video(SenderReport(0, 0), 0), audio(SenderReport(0, 0), 0)),  # swapped
    (audio(SenderReport(0, 0), -1), video(SenderReport(0, 0), 0)),
    (audio(SenderReport(0, 0), 2**32), video(SenderReport(0, 0), 0)),
    (audio(SenderReport(0.5, 0), 0), video(SenderReport(0, 0), 0)),
    (audio(SenderReport(-1, 0), 0), video(SenderReport(0, 0), 0)),
    (audio(SenderReport(0, True), 0), video(SenderReport(0, 0), 0)),
    (audio((0, 0), 0), video(SenderReport(0, 0), 0)),
    ("audio", video(SenderReport(0, 0), 0)),
])
def test_bad_input(a, v):
    with pytest.raises(InvalidInput):
        av_offset_us(a, v)
