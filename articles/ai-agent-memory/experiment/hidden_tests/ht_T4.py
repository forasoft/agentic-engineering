import pytest
from mediakit.freeze import detect_freezes
from mediakit.errors import MediaError
def fr(start=0, n=90, freeze=(30,60)):
    out=[]
    for i in range(n):
        v = freeze[0] if freeze[0] <= i <= freeze[1] else i
        out.append(((start+i*3000)%2**32, bytes([(v*7)%256])*320))
    return out
def test_func_basic():
    assert [tuple(x) for x in detect_freezes(fr())]==[(1_000_000, 1_000_000)]
def test_func_threshold():
    assert detect_freezes(fr(freeze=(30,40)))==[] and len(detect_freezes(fr(freeze=(30,40)),min_freeze_us=300_000))==1
def test_D1_int():
    s,d=detect_freezes(fr())[0]; assert type(s) is int and type(d) is int
def test_G1_wrap():
    assert [tuple(x) for x in detect_freezes(fr(start=2**32-3000*45))]==[(1_000_000, 1_000_000)]
def test_D4_err():
    with pytest.raises(MediaError):
        detect_freezes([])
def test_D4_err_size():
    with pytest.raises(MediaError):
        detect_freezes([(0,b'\x00'*10),(3000,b'\x00'*11)])
