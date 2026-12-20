"""Find which HLS segment contains a playback position."""

import math
from bisect import bisect_right


def _to_ms(seconds):
    return int(round(seconds * 1000))


def segment_for_time(t, durations):
    """Return the 0-based index of the segment containing t, or None.

    Everything is compared in whole milliseconds. Zero-length segments
    contain no position and are never returned. Negative durations raise
    ValueError. NaN positions return None.
    """
    if not durations:
        return None
    if t is None or isinstance(t, bool):
        raise TypeError("t must be a number")
    if math.isnan(t) or t < 0 or math.isinf(t):
        return None
    ends = []
    acc = 0
    for d in durations:
        if d < 0 or not math.isfinite(d):
            raise ValueError("invalid segment duration: %r" % (d,))
        acc += _to_ms(d)
        ends.append(acc)
    t_ms = _to_ms(t)
    if t_ms >= acc:
        return None
    return bisect_right(ends, t_ms)
