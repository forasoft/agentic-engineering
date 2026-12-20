"""Frozen-video detection on decoded luma planes (MK-104)."""
from .errors import InvalidInput
from .rtp import VIDEO_CLOCK_RATE, ts_delta, ts_to_us

try:  # optional fast path; mediakit has no hard dependencies
    import numpy as _np
except ImportError:  # pragma: no cover - exercised only without numpy
    _np = None

# Two frames are "the same" when mean |a - b| <= SAME_MAD, i.e. sum <= SAME_MAD * n.
SAME_MAD = 1.0
_CHUNK = 4096


def _same_py(a: bytes, b: bytes) -> bool:
    if a == b:
        return True
    budget = int(SAME_MAD * len(a))
    total = 0
    for off in range(0, len(a), _CHUNK):
        total += sum(abs(x - y) for x, y in zip(a[off:off + _CHUNK], b[off:off + _CHUNK]))
        if total > budget:
            return False
    return True


def _same_np(a: bytes, b: bytes) -> bool:
    if a == b:
        return True
    x = _np.frombuffer(a, dtype=_np.uint8).astype(_np.int16)
    y = _np.frombuffer(b, dtype=_np.uint8).astype(_np.int16)
    return int(_np.abs(x - y).sum()) <= SAME_MAD * len(a)


_same = _same_np if _np is not None else _same_py


def detect_freezes(frames, min_freeze_us=None):
    """Find frozen-video runs in one video track.

    ``frames`` is a list of ``(rtp_ts, y_plane)`` in order, ``rtp_ts`` on the
    90 kHz video clock (32-bit wraparound handled), ``y_plane`` raw luma bytes.
    Returns a list of ``(start_us, duration_us)``; ``start_us`` is relative to
    the first frame. Freezes shorter than ``min_freeze_us`` (default
    ``config.FREEZE_MIN_US``, 500 ms) are dropped.
    """
    if min_freeze_us is None:
        from .config import FREEZE_MIN_US
        min_freeze_us = FREEZE_MIN_US
    if min_freeze_us < 0:
        raise InvalidInput(f"negative min_freeze_us {min_freeze_us}")
    if not frames:
        raise InvalidInput("no frames")
    size = len(frames[0][1])
    if size == 0:
        raise InvalidInput("empty luma plane")

    # Unwrapped tick offset of every frame relative to the first.
    times = [0]
    prev_ts = frames[0][0]
    for ts, plane in frames[1:]:
        if len(plane) != size:
            raise InvalidInput(f"frame size {len(plane)} != {size}")
        d = ts_delta(prev_ts, ts)
        if d < 0:
            raise InvalidInput(f"timestamp goes backwards: {prev_ts} -> {ts}")
        times.append(times[-1] + d)
        prev_ts = ts

    out = []
    run_start = 0

    def close(end):
        if end > run_start:
            start_us = ts_to_us(times[run_start], VIDEO_CLOCK_RATE)
            dur_us = ts_to_us(times[end] - times[run_start], VIDEO_CLOCK_RATE)
            if dur_us >= min_freeze_us:
                out.append((start_us, dur_us))

    for k in range(1, len(frames)):
        if not _same(frames[k - 1][1], frames[k][1]):
            close(k - 1)
            run_start = k
    close(len(frames) - 1)
    return out
