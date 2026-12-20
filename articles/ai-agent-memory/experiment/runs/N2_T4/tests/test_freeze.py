import pytest

import mediakit.freeze as freeze
from mediakit.errors import InvalidInput
from mediakit.freeze import detect_freezes

W, H = 32, 18
SIZE = W * H
STEP = 3000  # 90 kHz ticks per frame at 30 fps -> 33_333 us


def plane(v):
    return bytes([v]) * SIZE


def track(values, step=STEP, ts0=0):
    return [((ts0 + i * step) & 0xFFFFFFFF, plane(v) if isinstance(v, int) else v)
            for i, v in enumerate(values)]


@pytest.fixture(params=["numpy", "python"])
def backend(request, monkeypatch):
    if request.param == "python":
        monkeypatch.setattr(freeze, "_np", None)
    elif freeze._np is None:
        pytest.skip("numpy not installed")
    return request.param


def test_no_freeze(backend):
    assert detect_freezes(track(range(0, 200, 10))) == []


def test_single_freeze_default_threshold(backend):
    # frames 5..20 identical: duration 15 frames = 500 ms exactly
    vals = list(range(0, 50, 10)) + [100] * 16 + [200, 210]
    assert detect_freezes(track(vals)) == [(166_667, 500_000)]


def test_below_default_threshold(backend):
    vals = [0, 10] + [100] * 15 + [200]  # 14 frames = 466.7 ms
    assert detect_freezes(track(vals)) == []


def test_custom_threshold_and_multiple_runs(backend):
    vals = [1, 1, 1, 50, 60, 60, 90]
    assert detect_freezes(track(vals), min_freeze_us=0) == [(0, 66_667), (133_333, 33_333)]
    assert detect_freezes(track(vals), min_freeze_us=50_000) == [(0, 66_667)]


def test_mean_abs_diff_boundary(backend):
    base = bytes(SIZE)
    exactly_one = bytes([1]) * SIZE                   # mean 1.0 -> same
    just_over = bytes([1]) * (SIZE - 1) + bytes([2])  # mean > 1.0 -> different
    noisy = bytes([0, 2] * (SIZE // 2))              # mean 1.0 -> same
    assert detect_freezes(track([base, exactly_one]), 0) == [(0, 33_333)]
    assert detect_freezes(track([base, noisy]), 0) == [(0, 33_333)]
    assert detect_freezes(track([base, just_over]), 0) == []


def test_drift_is_judged_pairwise(backend):
    # each step differs by 1 from its predecessor -> one continuous freeze
    vals = list(range(0, 20))
    assert detect_freezes(track(vals), 0) == [(0, 633_333)]


def test_start_relative_to_first_frame_and_wraparound(backend):
    vals = [0, 50] + [100] * 20
    got = detect_freezes(track(vals, ts0=0xFFFFFFFF - 4 * STEP))
    assert got == [(66_667, 633_333)]


def test_irregular_timing(backend):
    frames = [(0, plane(0)), (9000, plane(9)), (99_000, plane(9)), (99_100, plane(70))]
    assert detect_freezes(frames) == [(100_000, 1_000_000)]


def test_single_frame():
    assert detect_freezes([(0, plane(0))]) == []


def test_bytearray_and_memoryview_accepted():
    frames = [(0, bytearray(plane(3))), (90_000, memoryview(plane(3)))]
    assert detect_freezes(frames) == [(0, 1_000_000)]


@pytest.mark.parametrize("frames", [
    [],
    [(0, plane(0)), (STEP, bytes(SIZE - 1))],
    [(0, b"")],
    [(0, "not bytes")],
    [(0,)],
    [(STEP, plane(0)), (0, plane(0))],
])
def test_invalid_input(frames):
    with pytest.raises(InvalidInput):
        detect_freezes(frames)


def test_negative_threshold_rejected():
    with pytest.raises(InvalidInput):
        detect_freezes(track([0, 0]), min_freeze_us=-1)


def test_default_comes_from_config(monkeypatch):
    import mediakit.config as config
    monkeypatch.setattr(config, "FREEZE_MIN_US", 30_000)
    assert detect_freezes(track([5, 5])) == [(0, 33_333)]
