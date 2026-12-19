def _to_ms(x):
    return int(round(x * 1000))


def segment_for_time(t, durations):
    if not durations:
        return None
    t_ms = _to_ms(t)
    if t_ms < 0:
        return None
    start = 0
    for i, d in enumerate(durations):
        end = start + _to_ms(d)
        if start <= t_ms < end:
            return i
        start = end
    return None
