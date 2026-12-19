import math


def _to_ms(x):
    """Round a seconds value to whole milliseconds (half up)."""
    return int(math.floor(float(x) * 1000 + 0.5))


def segment_for_time(t, durations):
    """Return the 0-based index of the HLS segment containing time t (seconds).

    Segment i covers the half-open interval [start_i, start_i + durations[i]).
    Returns None if durations is empty, t < 0, or t >= total duration.
    Positions are compared at millisecond precision to avoid floating-point
    accumulation errors at exact segment boundaries.
    """
    if not durations:
        return None

    target = _to_ms(t)
    if target < 0:
        return None

    start = 0
    for i, d in enumerate(durations):
        end = start + _to_ms(d)
        if start <= target < end:
            return i
        start = end

    # target >= total duration (or no segment covered it)
    return None
