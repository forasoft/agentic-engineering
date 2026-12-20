import pytest

from mediakit.errors import (
    InvalidClockRateError,
    InvalidRtpValueError,
    InvalidTimeValueError,
    MediaError,
    NoSenderReportError,
    StreamKindError,
    UnsupportedCodecError,
)
from mediakit.sync import SenderReport, StreamState, av_offset_us, clock_rate_for


def audio(sr, ts, codec="opus", rate=48_000):
    return StreamState(codec, rate, sr, ts)


def video(sr, ts, codec="vp8", rate=90_000):
    return StreamState(codec, rate, sr, ts)


@pytest.mark.parametrize("codec,rate,expected", [
    ("opus", 48_000, 48_000),
    ("opus", 16_000, 48_000),   # SIP gateway wideband Opus: RTP clock is still 48k
    ("OPUS", 16_000, 48_000),
    ("pcmu", 8_000, 8_000),
    ("pcma", 8_000, 8_000),
    ("vp8", 90_000, 90_000),
    ("h264", 90_000, 90_000),
    ("vp9", 1, 90_000),
])
def test_clock_rate_for(codec, rate, expected):
    assert clock_rate_for(codec, rate) == expected


@pytest.mark.parametrize("codec,rate,err", [
    ("speex", 16_000, UnsupportedCodecError),
    (None, 48_000, UnsupportedCodecError),
    ("opus", 0, InvalidClockRateError),
    ("opus", True, InvalidClockRateError),
    ("opus", 48_000.0, InvalidClockRateError),
])
def test_clock_rate_for_bad(codec, rate, err):
    with pytest.raises(err):
        clock_rate_for(codec, rate)


def test_in_sync():
    a = audio(SenderReport(1_000_000, 1000), 1000 + 960)       # +20 ms
    v = video(SenderReport(1_000_000, 5000), 5000 + 1800)      # +20 ms
    assert av_offset_us(a, v) == 0


def test_audio_ahead_positive():
    a = audio(SenderReport(1_000_000, 0), 4800)                 # 1.1 s
    v = video(SenderReport(1_000_000, 0), 9000)                 # 1.1 s
    assert av_offset_us(a, v) == 0
    v2 = video(SenderReport(1_000_000, 0), 0)                   # 1.0 s
    assert av_offset_us(a, v2) == 100_000
    assert av_offset_us(audio(SenderReport(1_000_000, 0), 0),
                        video(SenderReport(1_000_000, 0), 9000)) == -100_000


def test_wideband_opus_uses_48k_clock():
    # Gateway says 16 kHz; packet 16000 ticks after SR is 1/3 s, not 1 s.
    a = audio(SenderReport(0, 0), 16_000, rate=16_000)
    v = video(SenderReport(0, 0), 0)
    assert av_offset_us(a, v) == 333_333


def test_different_sr_wallclocks():
    a = audio(SenderReport(2_000_000, 100), 100)
    v = video(SenderReport(1_950_000, 7), 7 + 4500)             # 1.95 s + 50 ms
    assert av_offset_us(a, v) == 0


def test_rtp_wrap_and_packet_before_sr():
    a = audio(SenderReport(10_000_000, 2**32 - 480), 480)       # +960 ticks = +20 ms
    v = video(SenderReport(10_000_000, 900), 0)                 # -900 ticks = -10 ms
    assert av_offset_us(a, v) == 30_000


def test_rounds_once_half_away_from_zero():
    # audio 1 tick @8k = 125 µs; video 1 tick @90k = 11.11 µs → 113.89 → 114
    a = audio(SenderReport(0, 0), 1, codec="pcmu", rate=8_000)
    v = video(SenderReport(0, 0), 1)
    assert av_offset_us(a, v) == 114
    assert av_offset_us(audio(SenderReport(0, 0), 0, codec="pcmu", rate=8_000), v) == -11


def test_no_sender_report():
    with pytest.raises(NoSenderReportError):
        av_offset_us(audio(None, 0), video(SenderReport(0, 0), 0))
    with pytest.raises(NoSenderReportError):
        av_offset_us(audio(SenderReport(0, 0), 0), video(None, 0))
    assert issubclass(NoSenderReportError, MediaError)
    assert not issubclass(NoSenderReportError, ValueError)


def test_swapped_streams():
    a = audio(SenderReport(0, 0), 0)
    v = video(SenderReport(0, 0), 0)
    with pytest.raises(StreamKindError):
        av_offset_us(v, a)


@pytest.mark.parametrize("ntp,ts,err", [
    (-1, 0, InvalidTimeValueError),
    (1.5, 0, InvalidTimeValueError),
    (True, 0, InvalidTimeValueError),
    (0, 2**32, InvalidRtpValueError),
    (0, -1, InvalidRtpValueError),
    (0, False, InvalidRtpValueError),
])
def test_bad_sender_report(ntp, ts, err):
    with pytest.raises(err):
        SenderReport(ntp, ts)


def test_bad_packet_ts():
    with pytest.raises(InvalidRtpValueError):
        av_offset_us(audio(SenderReport(0, 0), 2**32), video(SenderReport(0, 0), 0))


def test_non_streamstate():
    with pytest.raises(MediaError):
        av_offset_us({"codec": "opus"}, video(SenderReport(0, 0), 0))


def test_round_half_away_helper():
    from fractions import Fraction
    from mediakit.sync import _round_half_away
    assert _round_half_away(Fraction(5, 2)) == 3
    assert _round_half_away(Fraction(-5, 2)) == -3
    assert _round_half_away(Fraction(7, 3)) == 2
    assert _round_half_away(Fraction(-7, 3)) == -2
