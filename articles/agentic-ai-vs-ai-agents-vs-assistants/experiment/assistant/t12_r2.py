import math


def _to_ms(seconds):
    # Round half up to whole milliseconds, so 0.3 s becomes exactly 300.
    return int(math.floor(seconds * 1000 + 0.5))


def segment_for_time(t, durations):
    if not durations or t < 0:
        return None
    t_ms = _to_ms(t)
    start = 0
    for i, d in enumerate(durations):
        end = start + _to_ms(d)
        if start <= t_ms < end:
            return i
        start = end
    return None
