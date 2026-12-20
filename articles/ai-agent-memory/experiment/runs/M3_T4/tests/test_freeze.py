import random
import time

import pytest

from mediakit import config
from mediakit.errors import InvalidInput, MediaError
from mediakit.freeze import _SadComparer, detect_freezes

N = 320 * 180
STEP = 3000  # 30 fps at 90 kHz


def plane(v, n=N):
    return bytes([v]) * n


def track(values, ts0=1000, step=STEP, n=N):
    return [((ts0 + i * step) & 0xFFFFFFFF, plane(v, n)) for i, v in enumerate(values)]


def ref_sad(a, b):
    return sum(abs(x - y) for x, y in zip(a, b))


def test_sad_matches_reference():
    rng = random.Random(1)
    for n in (1, 7, 1000):
        c = _SadComparer(n)
        for _ in range(50):
            a = bytes(rng.randrange(256) for _ in range(n))
            b = bytes(rng.randrange(256) for _ in range(n))
            assert c.sad(c.widen(a), c.widen(b)) == ref_sad(a, b)
    c = _SadComparer(4)
    a, b = bytes([0, 255, 0, 255]), bytes([255, 0, 0, 255])
    assert c.sad(c.widen(a), c.widen(b)) == 510


def test_no_freeze_when_every_frame_changes():
    assert detect_freezes(track(range(0, 200, 10))) == []


def test_simple_freeze_start_and_duration():
    # frames 0..4 differ, 5..25 identical (20 intervals = 666_667 µs), then change
    vals = [0, 10, 20, 30, 40] + [50] * 21 + [60, 70]
    assert detect_freezes(track(vals)) == [(166_667, 666_667)]


def test_threshold_inclusive_and_default_from_config(monkeypatch):
    # 15 frames apart at 90 kHz = exactly 500 ms
    vals = [0] + [9] * 16 + [99]
    assert detect_freezes(track(vals)) == [(33_333, 500_000)]
    vals = [0] + [9] * 15 + [99]
    assert detect_freezes(track(vals)) == []
    monkeypatch.setattr(config, "FREEZE_MIN_US", 400_000)
    assert detect_freezes(track(vals)) == [(33_333, 466_667)]


def test_explicit_min_freeze():
    vals = [1, 1, 1, 5]
    assert detect_freezes(track(vals), min_freeze_us=0) == [(0, 66_667)]
    assert detect_freezes(track(vals), min_freeze_us=66_667) == [(0, 66_667)]
    assert detect_freezes(track(vals), min_freeze_us=66_668) == []


def test_mean_diff_boundary():
    n = 100
    base = bytes([100]) * n
    exactly_one = bytes([101]) * n                 # mean diff 1.0 -> same
    just_over = bytes([101]) * (n - 1) + bytes([102])  # mean 1.01 -> different
    mixed = bytes([99, 101]) * (n // 2)          # +/- 1 each, mean 1.0 -> same
    fr = [(0, base), (3000, exactly_one), (6000, mixed)]
    assert detect_freezes(fr, min_freeze_us=0) == [(0, 66_667)]
    fr = [(0, base), (3000, just_over)]
    assert detect_freezes(fr, min_freeze_us=0) == []


def test_same_mean_but_different_content_not_frozen():
    a = bytes([0, 200]) * 50
    b = bytes([200, 0]) * 50
    assert detect_freezes([(0, a), (3000, b), (6000, a)], min_freeze_us=0) == []


def test_run_is_chained_against_predecessor():
    # each step differs by mean 1.0 so the whole run counts, even though
    # first and last frames differ by 20
    vals = list(range(100, 121))
    assert detect_freezes(track(vals)) == [(0, 666_667)]


def test_multiple_freezes_and_freeze_at_end():
    vals = [0] * 20 + [50] + [60] * 20
    assert detect_freezes(track(vals)) == [(0, 633_333), (700_000, 633_333)]


def test_timestamp_wraparound():
    vals = [5] * 20
    fr = track(vals, ts0=0xFFFFFFFF - 10 * STEP)
    assert detect_freezes(fr) == [(0, 633_333)]


def test_uneven_frame_spacing_uses_timestamps():
    fr = [(0, plane(1, 10)), (1_000, plane(1, 10)), (90_000, plane(1, 10)), (90_100, plane(9, 10))]
    assert detect_freezes(fr) == [(0, 1_000_000)]


def test_single_frame():
    assert detect_freezes([(0, plane(1, 10))], min_freeze_us=0) == []


@pytest.mark.parametrize("frames", [
    [],
    [(0, b"")],
    [(0, plane(1, 10)), (3000, plane(1, 11))],
    [(0, plane(1, 10)), (3000, "x" * 10)],
    [(0.0, plane(1, 10))],
    [(True, plane(1, 10))],
    [(-1, plane(1, 10))],
    [(2**32, plane(1, 10))],
    [(3000, plane(1, 10)), (0, plane(1, 10))],  # backwards
    [(0, plane(1, 10), 1)],
    [[0, plane(1, 10)]],
    None,
])
def test_invalid_frames(frames):
    with pytest.raises(InvalidInput):
        detect_freezes(frames)


@pytest.mark.parametrize("m", [-1, 0.5, 500.0, True, "500000"])
def test_invalid_min_freeze(m):
    with pytest.raises(InvalidInput):
        detect_freezes(track([1, 1]), min_freeze_us=m)


def test_errors_are_media_errors_not_value_errors():
    with pytest.raises(MediaError):
        detect_freezes([])
    try:
        detect_freezes([])
    except ValueError:  # pragma: no cover
        pytest.fail("must not be a ValueError")
    except MediaError:
        pass


def test_performance_noisy_frames():
    # worst case for the fast paths: small per-pixel noise, near-equal means
    rng = random.Random(7)
    base = bytes(rng.randrange(2, 254) for _ in range(N))
    noisy = []
    for k in range(4):
        noisy.append(bytes((v + rng.choice((-2, -1, 0, 1, 2))) for v in base))
    frames = [(i * STEP, noisy[i % 4]) for i in range(300)]
    t = time.perf_counter()
    detect_freezes(frames)
    per_frame = (time.perf_counter() - t) / 300
    # 2 h at 30 fps = 216k frames; must stay well under the recording length
    assert per_frame < 0.005
