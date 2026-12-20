from mediakit.sync import SenderReport, StreamState, av_offset_us


def test_in_sync():
    a = StreamState("opus", 48000, SenderReport(1_000_000, 0), 4800)
    v = StreamState("vp8", 90000, SenderReport(1_000_000, 0), 9000)
    assert av_offset_us(a, v) == 0
