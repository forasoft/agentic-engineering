import pytest

from mediakit.errors import InvalidInput, MediaError, NotSyncable
from mediakit.sync import SenderReport, StreamState, av_offset_us, clock_rate_for


def test_clock_rates():
    assert clock_rate_for("opus", 48000) == 48000
    assert clock_rate_for("vp8", 90000) == 90000
    assert clock_rate_for("H264", 0) == 90000
    assert clock_rate_for("pcmu", 8000) == 8000
    assert clock_rate_for("g722", 16000) == 8000


def test_opus_wideband_sip_still_48k():
    assert clock_rate_for("opus", 16000) == 48000


def test_unknown_codec():
    with pytest.raises(InvalidInput):
        clock_rate_for("speex", 16000)


def _a(ts, sr=SenderReport(1_000_000, 0), rate=48000):
    return StreamState("opus", rate, sr, ts)


def _v(ts, sr=SenderReport(1_000_000, 0)):
    return StreamState("vp8", 90000, sr, ts)


def test_in_sync():
    assert av_offset_us(_a(48000), _v(90000)) == 0


def test_audio_ahead_positive():
    # audio captured 1.02 s after SR, video 1.0 s
    assert av_offset_us(_a(48960), _v(90000)) == 20_000
    assert av_offset_us(_a(48000), _v(91800)) == -20_000


def test_sip_wideband_opus_offset():
    # 16 kHz signalling must not scale opus timestamps by 3x
    assert av_offset_us(_a(4800, rate=16000), _v(9000)) == 0


def test_different_sr_wall_clocks():
    a = _a(1000 + 480, sr=SenderReport(5_000_000, 1000))   # 5.010 s
    v = _v(500, sr=SenderReport(5_040_000, 500))            # 5.040 s
    assert av_offset_us(a, v) == -30_000


def test_rtp_ts_wrap():
    a = _a(0x100, sr=SenderReport(0, (0x100 - 960) & 0xFFFFFFFF))
    v = _v(0, sr=SenderReport(20_000, 0))
    assert av_offset_us(a, v) == 0


def test_packet_before_sr():
    a = _a(0, sr=SenderReport(1_000_000, 480))  # 10 ms before report
    assert av_offset_us(a, _v(0)) == -10_000


@pytest.mark.parametrize("which", ["audio", "video"])
def test_missing_sr(which):
    a = _a(0, sr=None) if which == "audio" else _a(0)
    v = _v(0, sr=None) if which == "video" else _v(0)
    with pytest.raises(NotSyncable):
        av_offset_us(a, v)
    assert issubclass(NotSyncable, MediaError)
