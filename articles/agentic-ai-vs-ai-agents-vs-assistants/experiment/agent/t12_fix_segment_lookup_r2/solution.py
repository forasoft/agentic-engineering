from decimal import Decimal, ROUND_HALF_UP


def _to_ms(x):
    """Round a number of seconds to whole milliseconds (half up), exactly.

    Going through str() keeps decimal inputs like 0.3 exact instead of
    picking up binary floating-point error. Returns None for non-finite input.
    """
    d = Decimal(str(x))
    if not d.is_finite():
        return None
    return int(d.scaleb(3).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def segment_for_time(t, durations):
    """Return the 0-based index of the HLS segment containing position t.

    Segment i covers the half-open interval [start_i, start_i + durations[i]).
    t and the durations are rounded to whole milliseconds before comparing.
    Returns None if durations is empty, t < 0, or t >= total duration.
    """
    if not durations:
        return None
    t_ms = _to_ms(t)
    if t_ms is None or t_ms < 0:
        return None

    start = 0
    for i, d in enumerate(durations):
        d_ms = _to_ms(d)
        end = start + d_ms
        if start <= t_ms < end:
            return i
        start = end
    # t is at or past the end of the last segment.
    return None
