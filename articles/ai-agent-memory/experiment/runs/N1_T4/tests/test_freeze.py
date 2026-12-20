import os
import random

import pytest

from mediakit.errors import InvalidInput
from mediakit.freeze import _StdlibSad, detect_freezes

N = 320 * 180
TICK = 3000  # 90 kHz / 30 fps -> 33_333 us per frame


def plane(v):
    return bytes([v]) * N


def track(values, start_ts=0, step=TICK):
    return [((start_ts + i * step) & 0xFFFFFFFF, plane(v)) for i, v in enumerate(values)]


@pytest.fixture(params=[True, False], ids=["numpy", "stdlib"])
def detect(request):
    return lambda frames, *a, **kw: detect_freezes(frames, *a, _use_numpy=request.param, **kw)


def test_no_freeze(detect):
    assert detect(track([i * 5 for i in range(40)])) == []


def test_single_freeze(detect):
    # frames 10..30 identical -> 20 intervals = 666.7 ms
    vals = [i * 5 for i in range(10)] + [100] * 21 + [200, 210, 220]
    assert detect(track(vals)) == [(333_333, 666_667)]


def test_short_freeze_dropped_and_threshold_inclusive(detect):
    vals = [0, 50, 50, 50, 100, 150]  # 2 intervals = 66_667 us
    assert detect(track(vals)) == []
    assert detect(track(vals), min_freeze_us=66_667) == [(33_333, 66_667)]
    assert detect(track(vals), min_freeze_us=66_668) == []


def test_exact_500ms_default_reported(detect):
    vals = [7] * 16  # 15 intervals * 3000 ticks = 45000 ticks = 500 ms
    assert detect(track(vals)) == [(0, 500_000)]


def test_mad_threshold_boundary(detect):
    a = plane(10)
    exactly_one = plane(11)                     # MAD == 1.0 -> same
    over = bytes([12]) + bytes([11]) * (N - 1)  # MAD slightly > 1.0 -> different
    below = bytes([9, 11]) * (N // 2)           # MAD == 1.0, mixed signs -> same
    fr = [(0, a), (TICK, exactly_one), (2 * TICK, below)]
    assert detect(fr, min_freeze_us=0) == [(0, 66_667)]
    assert detect([(0, a), (TICK, over)], min_freeze_us=0) == []


def test_drifting_frames_chain(detect):
    # each frame differs from its predecessor by MAD 1.0, so the run continues
    # even though first and last frames differ a lot
    vals = list(range(0, 20))
    assert detect(track(vals), min_freeze_us=0) == [(0, 633_333)]


def test_multiple_freezes_and_trailing(detect):
    vals = [0] * 20 + [100] + [150] * 25
    assert detect(track(vals)) == [(0, 633_333), (700_000, 800_000)]


def test_rtp_wraparound(detect):
    start = 0xFFFFFFFF - 10 * TICK + 1
    vals = [i * 5 for i in range(5)] + [99] * 20
    assert detect(track(vals, start_ts=start)) == [(166_667, 633_333)]


def test_irregular_timing_uses_timestamps(detect):
    fr = [(0, plane(1)), (90_000, plane(1)), (90_001, plane(50))]
    assert detect(fr) == [(0, 1_000_000)]


def test_single_frame(detect):
    assert detect([(0, plane(0))]) == []


def test_invalid_input(detect):
    with pytest.raises(InvalidInput):
        detect([])
    with pytest.raises(InvalidInput):
        detect([(0, plane(0)), (TICK, b"\x00" * 10)])
    with pytest.raises(InvalidInput):
        detect([(0, b""), (TICK, b"")])
    with pytest.raises(InvalidInput):
        detect([(TICK, plane(0)), (0, plane(0))])
    with pytest.raises(InvalidInput):
        detect(track([0, 0]), min_freeze_us=-1)


def test_config_default_used(detect, monkeypatch):
    import mediakit.config as cfg
    monkeypatch.setattr(cfg, "FREEZE_MIN_US", 0)
    assert detect(track([3, 3])) == [(0, 33_333)]


def test_stdlib_sad_matches_reference():
    rng = random.Random(1)
    for n in (1, 7, 1000):
        impl = _StdlibSad(n)
        for _ in range(20):
            a = bytes(rng.randrange(256) for _ in range(n))
            b = bytes(rng.randrange(256) for _ in range(n))
            ref = sum(abs(x - y) for x, y in zip(a, b))
            assert impl.sad(impl.prepare(a), impl.prepare(b)) == ref
    impl = _StdlibSad(4)
    assert impl.sad(impl.prepare(b"\x00\xff\x00\xff"), impl.prepare(b"\xff\x00\xff\x00")) == 1020


def test_numpy_and_stdlib_agree_on_noise():
    rng = random.Random(2)
    base = bytearray(os.urandom(N))
    frames = []
    for i in range(60):
        if i % 7:
            for _ in range(rng.randrange(0, 2 * N)):  # small noise -> mostly "same"
                p = rng.randrange(N)
                base[p] = (base[p] + rng.choice((-1, 1))) % 256
        else:
            base = bytearray(os.urandom(N))
        frames.append((i * TICK, bytes(base)))
    assert detect_freezes(frames, 0, _use_numpy=True) == detect_freezes(frames, 0, _use_numpy=False)
