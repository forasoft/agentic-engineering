"""Find the HLS segment containing a playback position."""

import math
from decimal import Decimal, ROUND_HALF_UP

__all__ = ["segment_for_time"]


def _to_ms(x) -> int:
    """Round seconds to whole milliseconds (half up), avoiding float error."""
    return int((Decimal(str(x)) * 1000).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def segment_for_time(t, durations):
    """Index of the segment whose [start, start+duration) contains t, else None."""
    if not durations:
        return None
    if isinstance(t, float) and not math.isfinite(t):
        return None
    if t < 0:
        return None
    t_ms = _to_ms(t)
    start = 0
    for i, d in enumerate(durations):
        end = start + _to_ms(d)
        if start <= t_ms < end:
            return i
        start = end
    return None
