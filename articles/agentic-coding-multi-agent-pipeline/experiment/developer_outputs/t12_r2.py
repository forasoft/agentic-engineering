def segment_for_time(t, durations):
    if not durations:
        return None
    t_ms = round(t * 1000)
    if t_ms < 0:
        return None
    seg_ms = [round(d * 1000) for d in durations]
    if t_ms >= sum(seg_ms):
        return None
    start = 0
    for i, d_ms in enumerate(seg_ms):
        end = start + d_ms
        if start <= t_ms < end:
            return i
        start = end
    return None
