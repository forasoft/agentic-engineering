"""Frozen-video detection on decoded luma planes (MK-104)."""
import numpy as np

from . import config
from .errors import InvalidInput
from .rtp import VIDEO_CLOCK_RATE, ts_delta, ts_to_us



def _check_int(name, v):
    if isinstance(v, bool) or not isinstance(v, int):
        raise InvalidInput(f"{name} must be int, got {type(v).__name__}")


def _same_flags(planes, size, max_mad):
    """same[k] is True when planes[k+1] equals planes[k] (mean abs diff <= max_mad).

    Pairwise on purpose: batching frames into large 2-D arrays was measured 3-6x
    slower (cache misses); |a-b| via max-min stays in uint8 (no int16 widening).
    """
    limit = max_mad * size  # compare the sum, avoids a division per frame
    out = np.empty(len(planes) - 1, dtype=bool)
    prev_b = planes[0]
    prev = np.frombuffer(prev_b, dtype=np.uint8)
    for k in range(1, len(planes)):
        cur_b = planes[k]
        cur = np.frombuffer(cur_b, dtype=np.uint8)
        if cur_b == prev_b:  # cheap memcmp fast path, common inside freezes
            out[k - 1] = True
        else:
            d = np.maximum(prev, cur)
            d -= np.minimum(prev, cur)
            out[k - 1] = int(d.sum(dtype=np.uint64)) <= limit
        prev_b, prev = cur_b, cur
    return out


def detect_freezes(frames, min_freeze_us=None):
    """Return [(start_us, duration_us), ...] for frozen runs of one video track.

    frames: ordered list of (rtp_ts, y_plane bytes). start_us is relative to the
    first frame; times come from 90 kHz RTP timestamps (wrap-safe).
    """
    if min_freeze_us is None:
        min_freeze_us = config.FREEZE_MIN_US
    _check_int("min_freeze_us", min_freeze_us)
    if min_freeze_us < 0:
        raise InvalidInput("min_freeze_us must be >= 0")
    if not frames:
        raise InvalidInput("no frames")

    planes, times = [], []
    cum = 0
    prev_ts = None
    size = None
    for item in frames:
        try:
            ts, plane = item
        except (TypeError, ValueError):
            raise InvalidInput("each frame must be (rtp_ts, y_plane)")
        _check_int("rtp_ts", ts)
        if not 0 <= ts < 1 << 32:
            raise InvalidInput(f"rtp_ts out of range: {ts}")
        if not isinstance(plane, (bytes, bytearray)):
            raise InvalidInput(f"y_plane must be bytes, got {type(plane).__name__}")
        if size is None:
            size = len(plane)
            if size == 0:
                raise InvalidInput("empty y_plane")
        elif len(plane) != size:
            raise InvalidInput(f"frame size {len(plane)} != {size}")
        if prev_ts is not None:
            d = ts_delta(prev_ts, ts)
            if d < 0:
                raise InvalidInput("rtp_ts goes backwards")
            cum += d
        prev_ts = ts
        planes.append(bytes(plane))
        times.append(cum)

    if len(planes) < 2:
        return []
    same = _same_flags(planes, size, config.FREEZE_MAX_MAD)

    result = []
    n = len(planes)
    i = 0
    while i < n - 1:
        if not same[i]:
            i += 1
            continue
        j = i + 1
        while j < n - 1 and same[j]:
            j += 1
        dur = ts_to_us(times[j] - times[i], VIDEO_CLOCK_RATE)
        if dur >= min_freeze_us:
            result.append((ts_to_us(times[i], VIDEO_CLOCK_RATE), dur))
        i = j
    return result
