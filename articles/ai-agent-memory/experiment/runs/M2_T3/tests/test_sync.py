import pytest

from mediakit.errors import InvalidInput, MediaError
from mediakit.sync import SenderReport, StreamState, av_offset_us, clock_rate_for


@pytest.mark.parametrize("codec,sr,rate", [
    ("opus", 48000, 48000), ("opus", 16000, 48000), ("OPUS", 16000, 48000),
    ("pcmu", 8000, 8000), ("pcma", 8000, 8000),
    ("vp8", 90000, 90000), ("h264", 90000, 90000), ("vp9", 90000, 90000),
])
def test_clock_rate_for(codec, sr, rate):
    assert clock_rate_for(codec, sr) == rate


@pytest.mark.parametrize("codec,sr", [("g729", 8000), (None, 8000), ("opus", 0),
                                      ("opus", True), ("opus", 16000.0)])
def test_clock_rate_for_bad(codec, sr):
    with pytest.raises(InvalidInput):
        clock_rate_for(codec, sr)


def A(sr, ts, rate_hz=48000):
    return StreamState("opus", rate_hz, sr, ts)


def V(sr, ts):
    return StreamState("vp8", 90000, sr, ts)


def test_in_sync():
    a = A(SenderReport(1_000_000, 1000), 1000 + 4800)     # +100 ms
    v = V(SenderReport(1_000_000, 5000), 5000 + 9000)     # +100 ms
    assert av_offset_us(a, v) == 0


def test_audio_ahead_positive():
    a = A(SenderReport(1_000_000, 0), 9600)               # +200 ms
    v = V(SenderReport(1_000_000, 0), 9000)               # +100 ms
    assert av_offset_us(a, v) == 100_000
    assert av_offset_us(A(SenderReport(1_000_000, 0), 0), v) == -100_000


def test_wideband_opus_from_sip_gateway_uses_48k_clock():
    # sample_rate_hz=16000 in signalling, but RTP still ticks at 48 kHz
    a = A(SenderReport(2_000_000, 0), 48_000, rate_hz=16000)   # +1 s
    v = V(SenderReport(2_000_000, 0), 90_000)                  # +1 s
    assert av_offset_us(a, v) == 0


def test_different_sr_wallclocks():
    a = A(SenderReport(5_000_000, 100), 100)
    v = V(SenderReport(4_960_000, 0), 0)
    assert av_offset_us(a, v) == 40_000


def test_rtp_wraparound_and_packet_before_sr():
    a = A(SenderReport(1_000_000, 0xFFFFFF00), 0x100)     # +512 ticks across wrap
    v = V(SenderReport(1_000_000, 900), 0)                # -900 ticks = -10 ms
    assert av_offset_us(a, v) == round(512 * 1e6 / 48000) + 10_000


def test_pcmu_audio():
    a = StreamState("pcmu", 8000, SenderReport(0, 0), 160)    # 20 ms
    v = V(SenderReport(0, 0), 0)
    assert av_offset_us(a, v) == 20_000


@pytest.mark.parametrize("which", ["audio", "video"])
def test_missing_sender_report(which):
    a = A(SenderReport(0, 0), 0)
    v = V(SenderReport(0, 0), 0)
    if which == "audio":
        a.sr = None
    else:
        v.sr = None
    with pytest.raises(InvalidInput):
        av_offset_us(a, v)
    with pytest.raises(MediaError):
        av_offset_us(a, v)


@pytest.mark.parametrize("bad", [
    A(SenderReport(0, 1 << 32), 0), A(SenderReport(0, 0), -1),
    A(SenderReport(0.5, 0), 0), A(SenderReport(0, True), 0),
    StreamState("g729", 8000, SenderReport(0, 0), 0),
])
def test_bad_inputs(bad):
    with pytest.raises(InvalidInput):
        av_offset_us(bad, V(SenderReport(0, 0), 0))
