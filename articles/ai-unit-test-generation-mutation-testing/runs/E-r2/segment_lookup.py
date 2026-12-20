"""Find the HLS segment that contains a playback position."""
import bisect
import math


def _ms(x):
    return int(round(x * 1000))


def segment_for_time(t, durations):
    """Index of the segment whose [start, end) contains t, or None.

    All values are compared in whole milliseconds to avoid float drift.
    """
    if not durations or t is None:
        return None
    if isinstance(t, float) and math.isnan(t):
        return None
    if t < 0:
        return None
    t_ms = _ms(t) if not math.isinf(t) else None
    if t_ms is None:
        return None
    ends = []
    total = 0
    for d in durations:
        total += _ms(d)
        ends.append(total)
    if t_ms >= total:
        return None
    idx = bisect.bisect_right(ends, t_ms)
    # Skip zero-length segments (end == start) - bisect_right already does,
    # since t_ms < ends[idx] strictly.
    return idx
