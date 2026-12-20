import pytest
from mediakit.drift import drift_us_per_hour
from mediakit.errors import MediaError
def pk(start_ts=12345, ppm=50.0, rate=48000, n=6000, step_us=100_000):
    return [(i*step_us, int(start_ts + i*step_us*rate*(1+ppm/1e6)/1e6) % 2**32) for i in range(n)]
def test_D2_func_opus24k():
    v=drift_us_per_hour(pk(),"opus",24000); assert abs(v-180_000)<=3600
def test_func_opus48k():
    v=drift_us_per_hour(pk(ppm=-20),"opus",48000); assert abs(v+72_000)<=1500
def test_D1_int():
    assert type(drift_us_per_hour(pk(),"opus",48000)) is int
def test_G1_wrap():
    v=drift_us_per_hour(pk(start_ts=2**32-48000*120),"opus",48000); assert abs(v-180_000)<=3600
def test_D4_err():
    with pytest.raises(MediaError):
        drift_us_per_hour([(0,0),(1,1)],"opus",48000)
