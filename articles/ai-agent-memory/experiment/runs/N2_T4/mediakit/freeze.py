"""Frozen-video detection on decoded luma planes (MK-104)."""
from .errors import InvalidInput
from .rtp import VIDEO_CLOCK_RATE, ts_delta, ts_to_us

try:  # optional fast path; the package has no hard dependencies
    import numpy as _np
except ImportError:  # pragma: no cover
    _np = None

_CHUNK = 4096


def _same_py(a, b, limit):
    """True when sum(|a-b|) <= limit; bails out as soon as the limit is passed."""
    total = 0
    n = len(a)
    for off in range(0, n, _CHUNK):
        total += sum(abs(x - y) for x, y in zip(a[off:off + _CHUNK], b[off:off + _CHUNK]))
        if total > limit:
            return False
    return True


def _same_flags(planes, size):
    """flags[k] is True when planes[k+1] is the same as planes[k]."""
    limit = size  # mean abs diff <= 1.0  <=>  sum abs diff <= size (exact, integer)
    flags = []
    if _np is not None:
        prev = _np.frombuffer(planes[0], dtype=_np.uint8).astype(_np.int16)
        for p in planes[1:]:
            cur = _np.frombuffer(p, dtype=_np.uint8).astype(_np.int16)
            if p == planes[len(flags)]:
                flags.append(True)
            else:
                flags.append(int(_np.abs(cur - prev).sum(dtype=_np.int64)) <= limit)
            prev = cur
        return flags
    for k in range(1, len(planes)):
        a, b = planes[k - 1], planes[k]
        flags.append(a == b or _same_py(a, b, limit))
    return flags


def detect_freezes(frames, min_freeze_us=None):
    """Return [(start_us, duration_us), ...] for frozen runs in one video track.

    ``frames`` is a list of ``(rtp_ts, y_plane)`` in order; RTP timestamps use
    the 90 kHz video clock and may wrap. ``start_us`` is relative to the first
    frame of the list.
    """
    from .config import FREEZE_MIN_US
    if min_freeze_us is None:
        min_freeze_us = FREEZE_MIN_US
    if min_freeze_us < 0:
        raise InvalidInput(f"negative min_freeze_us {min_freeze_us}")
    if not frames:
        raise InvalidInput("no frames")

    planes = []
    times = [0]
    size = None
    prev_ts = None
    for idx, frame in enumerate(frames):
        try:
            ts, plane = frame
        except (TypeError, ValueError):
            raise InvalidInput(f"frame {idx} is not an (rtp_ts, y_plane) pair")
        if not isinstance(plane, (bytes, bytearray, memoryview)):
            raise InvalidInput(f"frame {idx}: y_plane must be bytes")
        plane = bytes(plane)
        if size is None:
            size = len(plane)
            if size == 0:
                raise InvalidInput("empty luma plane")
        elif len(plane) != size:
            raise InvalidInput(f"frame {idx}: plane size {len(plane)} != {size}")
        if prev_ts is not None:
            d = ts_delta(prev_ts, ts)
            if d < 0:
                raise InvalidInput(f"frame {idx}: RTP timestamp goes backwards")
            times.append(times[-1] + d)
        prev_ts = ts
        planes.append(plane)

    if len(planes) < 2:
        return []

    flags = _same_flags(planes, size)
    out = []
    i = 0
    n = len(planes)
    while i < n - 1:
        if not flags[i]:
            i += 1
            continue
        j = i + 1
        while j < n - 1 and flags[j]:
            j += 1
        start = ts_to_us(times[i], VIDEO_CLOCK_RATE)
        dur = ts_to_us(times[j] - times[i], VIDEO_CLOCK_RATE)
        if dur >= min_freeze_us:
            out.append((start, dur))
        i = j
    return out
