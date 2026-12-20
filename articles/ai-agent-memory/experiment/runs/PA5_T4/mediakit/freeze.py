"""Frozen-video detection on decoded luma planes (MK-104)."""
import numpy as np

from . import config
from .errors import FrameOrderError, InvalidFrameError, InvalidTimeValueError
from .rtp import VIDEO_CLOCK_RATE, ts_delta

_BYTES_LIKE = (bytes, bytearray)


def _ticks_to_us(ticks):
    """Exact 90 kHz ticks -> µs, rounded half away from zero (integer math)."""
    q, r = divmod(abs(ticks) * 1_000_000 * 2 + VIDEO_CLOCK_RATE, 2 * VIDEO_CLOCK_RATE)
    return -q if ticks < 0 else q


def _check_ts(ts, idx):
    if isinstance(ts, bool) or not isinstance(ts, int) or not 0 <= ts < 2**32:
        raise InvalidTimeValueError(f"frame {idx}: rtp_ts must be int in [0, 2^32), got {ts!r}")


def _check_frame(frame, idx, size):
    if not isinstance(frame, tuple) or len(frame) != 2:
        raise InvalidFrameError(f"frame {idx}: expected (rtp_ts, y_plane) tuple")
    ts, plane = frame
    _check_ts(ts, idx)
    if not isinstance(plane, _BYTES_LIKE):
        raise InvalidFrameError(f"frame {idx}: y_plane must be bytes, got {type(plane).__name__}")
    n = len(plane)
    if n == 0:
        raise InvalidFrameError(f"frame {idx}: empty y_plane")
    if size is not None and n != size:
        raise InvalidFrameError(f"frame {idx}: y_plane has {n} bytes, expected {size}")
    return ts, plane, n


def _luma(plane):
    return np.frombuffer(plane, dtype=np.uint8).astype(np.int16)


def _same(a, b, n):
    """Mean absolute luma difference <= 1.0, compared exactly as sum <= n.

    a, b are int16 arrays (no uint8 wraparound in the subtraction).
    """
    return int(np.abs(a - b).sum(dtype=np.int64)) <= n


def detect_freezes(frames, min_freeze_us=None):
    """Return [(start_us, duration_us), ...] for freezes lasting >= min_freeze_us.

    start_us is relative to the first frame; RTP time uses the 90 kHz video
    clock with wraparound handled via ts_delta.
    """
    if min_freeze_us is None:
        min_freeze_us = config.FREEZE_MIN_US
    if isinstance(min_freeze_us, bool) or not isinstance(min_freeze_us, int) or min_freeze_us < 0:
        raise InvalidTimeValueError(f"min_freeze_us must be a non-negative int, got {min_freeze_us!r}")
    if not isinstance(frames, (list, tuple)) or len(frames) == 0:
        raise InvalidFrameError("frames must be a non-empty list")

    prev_ts, prev_plane, size = _check_frame(frames[0], 0, None)
    prev_luma = None     # lazily-built int16 array for prev_plane
    elapsed = 0          # ticks since first frame
    run_start = None     # ticks at frame i of current run, or None
    out = []

    def close(end_ticks):
        dur = _ticks_to_us(end_ticks - run_start)
        if dur >= min_freeze_us:
            out.append((_ticks_to_us(run_start), dur))

    for idx in range(1, len(frames)):
        ts, plane, _ = _check_frame(frames[idx], idx, size)
        d = ts_delta(prev_ts, ts)
        if d < 0:
            raise FrameOrderError(f"frame {idx}: rtp_ts goes backwards by {-d} ticks")
        prev_elapsed = elapsed
        elapsed += d
        if plane == prev_plane:
            same = True  # byte-identical: skip numpy (common in real freezes)
            # prev_luma still describes this plane's content
        else:
            if prev_luma is None:
                prev_luma = _luma(prev_plane)
            cur_luma = _luma(plane)
            same = _same(prev_luma, cur_luma, size)
            prev_luma = cur_luma
        if same:
            if run_start is None:
                run_start = prev_elapsed
        elif run_start is not None:
            close(prev_elapsed)
            run_start = None
        prev_ts, prev_plane = ts, plane
    if run_start is not None:
        close(elapsed)
    return out
