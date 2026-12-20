import time

import pytest

from mediakit import config, freeze
from mediakit.errors import (FrameOrderError, InvalidFrameError, InvalidInput,
                             InvalidRtpValueError, InvalidTimeValueError, MediaError,
                             NoFramesError)
from mediakit.freeze import detect_freezes

N = 320 * 180
STEP = 3000  # 30 fps at 90 kHz


def plane(v):
    return bytes([v]) * N


def seq(values, ts0=0, step=STEP):
    return [((ts0 + k * step) % 2**32, p) for k, p in enumerate(values)]


@pytest.fixture(params=["numpy", "stdlib"])
def backend(request, monkeypatch):
    if request.param == "stdlib":
        monkeypatch.setattr(freeze, "_np", None)
    elif freeze._np is None:
        pytest.skip("numpy not installed")
    return request.param


def test_single_freeze_with_start_offset(backend):
    frames = [plane(k * 10) for k in range(3)] + [plane(200)] * 20 + [plane(0)]
    # freeze spans frames 3..22 -> 19 intervals
    assert detect_freezes(seq(frames)) == [(100_000, 633_333)]


def test_threshold_is_inclusive_and_default_from_config(backend, monkeypatch):
    frames = [plane(0)] * 16 + [plane(50)]  # 15 intervals = exactly 500 ms
    assert detect_freezes(seq(frames)) == [(0, 500_000)]
    assert detect_freezes(seq(frames[1:])) == []  # 14 intervals = 466 667 us
    monkeypatch.setattr(config, "FREEZE_MIN_US", 400_000)
    assert detect_freezes(seq(frames[1:])) == [(0, 466_667)]
    assert detect_freezes(seq(frames[1:]), min_freeze_us=0) == [(0, 466_667)]


def test_mad_threshold_boundary(backend):
    a = bytes(N)
    exactly_one = bytes([1]) * N              # MAD == 1.0 -> same
    just_over = bytes([1]) * (N - 1) + b"\x02"  # MAD slightly > 1 -> different
    noisy_same = bytes([2, 0]) * (N // 2)     # MAD == 1.0 via mixed diffs
    assert detect_freezes(seq([a, exactly_one]), min_freeze_us=0) == [(0, 33_333)]
    assert detect_freezes(seq([a, noisy_same]), min_freeze_us=0) == [(0, 33_333)]
    assert detect_freezes(seq([a, just_over]), min_freeze_us=0) == []


def test_drift_chain_uses_consecutive_frames(backend):
    # each step differs by MAD 1 -> chained freeze although first and last differ a lot
    frames = [plane(k) for k in range(20)]
    assert detect_freezes(seq(frames)) == [(0, 633_333)]


def test_multiple_freezes_and_short_ones_dropped(backend):
    frames = ([plane(0)] * 20 + [plane(100)] + [plane(200)] * 3 + [plane(50)] * 17)
    out = detect_freezes(seq(frames))
    assert out == [(0, 633_333), (800_000, 533_333)]


def test_timestamp_wraparound(backend):
    frames = [plane(7)] * 20
    assert detect_freezes(seq(frames, ts0=2**32 - 5 * STEP)) == [(0, 633_333)]


def test_single_frame_and_no_freeze(backend):
    assert detect_freezes([(0, plane(1))]) == []
    assert detect_freezes(seq([plane(k * 5) for k in range(30)])) == []


def test_chunk_boundary(backend):
    frames = [plane(k * 3 % 256) for k in range(250)] + [plane(9)] * 30
    assert detect_freezes(seq(frames)) == [(250 * 33_333 + 250 // 3, 966_667)]


@pytest.mark.parametrize("frames,err", [
    ([], NoFramesError),
    ([(0, plane(0)), (STEP, bytes(N - 1))], InvalidFrameError),
    ([(0, b"")], InvalidFrameError),
    ([(0, "x" * N)], InvalidFrameError),
    ([[0, plane(0)]], InvalidFrameError),
    ([(0, plane(0), 1)], InvalidFrameError),
    ([(True, plane(0))], InvalidRtpValueError),
    ([(-1, plane(0))], InvalidRtpValueError),
    ([(2**32, plane(0))], InvalidRtpValueError),
    ([(0.0, plane(0))], InvalidRtpValueError),
    ([(STEP, plane(0)), (0, plane(0))], FrameOrderError),
    (None, InvalidFrameError),
])
def test_invalid_input(frames, err):
    with pytest.raises(err) as ei:
        detect_freezes(frames)
    assert isinstance(ei.value, InvalidInput) and isinstance(ei.value, MediaError)
    assert not isinstance(ei.value, (ValueError, TypeError))


@pytest.mark.parametrize("bad", [-1, 1.5, True, "500000"])
def test_invalid_min_freeze(bad):
    with pytest.raises(InvalidTimeValueError):
        detect_freezes([(0, plane(0))], min_freeze_us=bad)


def test_bytearray_accepted(backend):
    assert detect_freezes([(0, bytearray(N)), (STEP * 20, bytearray(N))]) == [(0, 666_667)]


def test_performance_numpy():
    if freeze._np is None:
        pytest.skip("numpy not installed")
    frames = seq([plane(k % 2 * 100) if k % 300 else plane(5) for k in range(9000)])  # 5 min
    t0 = time.perf_counter()
    detect_freezes(frames)
    assert time.perf_counter() - t0 < 5
