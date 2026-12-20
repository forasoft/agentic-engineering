import pytest
from mediakit.rtp import seq_delta, ts_delta, ts_to_us
from mediakit.errors import MediaError
def test_func_seq():
    assert seq_delta(65535, 0) == 1 and seq_delta(0, 65535) == -1 and seq_delta(100, 90) == -10
def test_func_ts():
    assert ts_delta(0xFFFFFF00, 0x100) == 0x200 and ts_delta(0x100, 0xFFFFFF00) == -0x200
def test_func_conv():
    assert ts_to_us(960, 48000) == 20000
def test_D1_int():
    assert type(ts_to_us(3000, 90000)) is int
def test_D4_err():
    with pytest.raises(MediaError):
        ts_to_us(10, 0)
