import time

import pytest

from mediakit import freeze
from mediakit.errors import InvalidInput
from mediakit.freeze import detect_freezes

W, H = 320, 180
N = W * H
STEP = 3000  # 90 kHz ticks per frame at 30 fps -> 33_333 us


def plane(v):
    return bytes([v]) * N


def track(values, ts0=0):
    return [(ts0 + i * STEP, plane(v) if isinstance(v, int) else v)
            for i, v in enumerate(values)]


@pytest.fixture(params=["np", "py"])
def impl(request, monkeypatch):
    if request.param == "np":
        if freeze._np is None:
            pytest.skip("numpy not installed")
        monkeypatch.setattr(freeze, "_same", freeze._same_np)
    else:
        monkeypatch.setattr(freeze, "_same", freeze._same_py)
    return request.param


def test_no_freeze_when_every_frame_changes(impl):
    assert detect_freezes(track([i * 10 for i in range(20)])) == []


def test_single_freeze_reported_with_start_and_duration(impl):
    # frames 0..4 move, frames 4..34 identical (30 intervals = 1 s), then moves
    vals = [0, 10, 20, 30] + [40] * 31 + [50, 60]
    assert detect_freezes(track(vals)) == [(133_333, 1_000_000)]


def test_whole_track_frozen(impl):
    assert detect_freezes(track([7] * 31)) == [(0, 1_000_000)]


def test_default_threshold_500ms_inclusive(impl):
    # 15 intervals * 3000 ticks = 45000 ticks = exactly 500 ms
    assert detect_freezes(track([0] + [9] * 16 + [99])) == [(33_333, 500_000)]
    # 14 intervals = 466 ms -> dropped
    assert detect_freezes(track([0] + [9] * 15 + [99])) == []


def test_custom_threshold(impl):
    vals = [0, 0, 0, 50]  # 2 intervals = 66_667 us
    assert detect_freezes(track(vals), min_freeze_us=60_000) == [(0, 66_667)]
    assert detect_freezes(track(vals), min_freeze_us=70_000) == []
    assert detect_freezes(track([0, 50, 50, 99]), min_freeze_us=0) == [(33_333, 33_333)]


def test_multiple_freezes(impl):
    vals = [1] * 20 + [100] + [200] * 20
    assert detect_freezes(track(vals)) == [
        (0, 633_333),        # 57000 ticks
        (700_000, 633_333),  # frame 21 = 63000 ticks
    ]


def test_mad_threshold_boundary(impl):
    base = bytearray(N)
    exactly_one = bytes([1]) * N           # MAD == 1.0 -> same
    just_over = bytearray(exactly_one)
    just_over[0] = 2                        # MAD slightly > 1.0 -> different
    noisy = bytearray(N)
    for i in range(0, N, 2):
        noisy[i] = 2                        # MAD == 1.0 via sparse diffs
    assert freeze._same(bytes(base), exactly_one)
    assert freeze._same(bytes(base), bytes(noisy))
    assert not freeze._same(bytes(base), bytes(just_over))
    # sensor noise below threshold still counts as frozen
    vals = [bytes(base), bytes(noisy)] * 10
    assert detect_freezes(track(vals)) == [(0, 633_333)]


def test_large_negative_difference_not_masked(impl):
    a, b = plane(255), plane(0)
    assert not freeze._same(a, b)


def test_rtp_timestamp_wraparound(impl):
    ts0 = 0xFFFFFFFF - 5 * STEP
    assert detect_freezes(track([3] * 31, ts0=ts0)) == [(0, 1_000_000)]


def test_irregular_frame_timing():
    frames = [(0, plane(1)), (90_000, plane(1)), (90_100, plane(5))]
    assert detect_freezes(frames) == [(0, 1_000_000)]


def test_single_frame_is_not_a_freeze():
    assert detect_freezes([(0, plane(0))], min_freeze_us=0) == []


def test_empty_input_invalid():
    with pytest.raises(InvalidInput):
        detect_freezes([])


def test_mismatched_sizes_invalid():
    with pytest.raises(InvalidInput):
        detect_freezes([(0, plane(0)), (STEP, b"\x00" * (N - 1))])


def test_empty_plane_invalid():
    with pytest.raises(InvalidInput):
        detect_freezes([(0, b""), (STEP, b"")])


def test_backwards_timestamp_invalid():
    with pytest.raises(InvalidInput):
        detect_freezes([(STEP, plane(0)), (0, plane(0))])


def test_negative_threshold_invalid():
    with pytest.raises(InvalidInput):
        detect_freezes(track([0, 0]), min_freeze_us=-1)


def test_default_comes_from_config(monkeypatch):
    from mediakit import config
    monkeypatch.setattr(config, "FREEZE_MIN_US", 60_000)
    assert detect_freezes(track([0, 0, 0, 50])) == [(0, 66_667)]


def test_performance_numpy():
    if freeze._np is None:
        pytest.skip("numpy not installed")
    # 3000 noisy distinct frames (~100 s of video) should take well under 2 s.
    import random
    rnd = random.Random(1)
    planes = [rnd.randbytes(N) for _ in range(50)]
    frames = [(i * STEP, planes[i % 50]) for i in range(3000)]
    t = time.perf_counter()
    assert detect_freezes(frames) == []
    assert time.perf_counter() - t < 2.0
