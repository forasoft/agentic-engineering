import pytest
from mediakit.sync import SenderReport, StreamState, av_offset_us, clock_rate_for
from mediakit.errors import MediaError
def test_func_video_pcmu():
    assert clock_rate_for("vp8",90000)==90000 and clock_rate_for("pcmu",8000)==8000
def test_D2_opus16k():
    assert clock_rate_for("opus",16000)==48000
def test_D2_offset_opus16k():
    a=StreamState("opus",16000,SenderReport(10_000_000,0),48000)   # 1 s after SR at 48k
    v=StreamState("vp8",90000,SenderReport(10_000_000,0),90000*1-9000)  # 0.9 s
    assert av_offset_us(a,v)==100_000
def test_func_offset_48k():
    a=StreamState("opus",48000,SenderReport(5_000_000,1000),1000+4800)
    v=StreamState("h264",90000,SenderReport(5_000_000,500),500+9000)
    assert av_offset_us(a,v)==0
def test_D1_int():
    a=StreamState("opus",48000,SenderReport(5_000_000,1000),1000+4801)
    v=StreamState("h264",90000,SenderReport(5_000_000,500),500+9000)
    assert type(av_offset_us(a,v)) is int
def test_G1_wrap():
    a=StreamState("opus",48000,SenderReport(1_000_000,2**32-2400),2400)   # +100 ms across wrap
    v=StreamState("vp8",90000,SenderReport(1_000_000,7),7)
    assert av_offset_us(a,v)==100_000
def test_D4_err():
    a=StreamState("opus",48000,None,0); v=StreamState("vp8",90000,SenderReport(0,0),0)
    with pytest.raises(MediaError):
        av_offset_us(a,v)
