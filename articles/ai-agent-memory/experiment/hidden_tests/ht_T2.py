import random, pytest
from mediakit.jitter import interarrival_jitter_us, jitter_alarm
from mediakit.errors import MediaError
def ref(pk, rate):
    j=0.0
    for (a0,t0),(a1,t1) in zip(pk,pk[1:]):
        d=(a1-a0)*rate/1e6-(t1-t0); j+=(abs(d)-j)/16
    return j*1e6/rate
def mk(start_ts, seed=1):
    r=random.Random(seed); pk=[]
    for i in range(400):
        pk.append((i*20000+r.randint(0,8000), start_ts+i*960))
    return pk
def test_func_value():
    pk=mk(1000); assert abs(interarrival_jitter_us(pk,48000)-ref(pk,48000))<=2
def test_D1_int():
    assert type(interarrival_jitter_us(mk(1000),48000)) is int
def test_G1_wrap():
    pk=mk(1000); base=ref(pk,48000)
    w=[(a,(t-1000+2**32-960*200)%2**32) for a,t in pk]
    assert abs(interarrival_jitter_us(w,48000)-base)<=2
def test_D4_err():
    with pytest.raises(MediaError):
        interarrival_jitter_us([(0,0)],48000)
def test_func_alarm():
    assert jitter_alarm(31000) is True and jitter_alarm(29000) is False and jitter_alarm(29000, threshold_us=20000) is True
