def segment_for_time(t, durations):
    if not durations or t < 0:
        return None
    pos = t
    end = 0.0
    for i, d in enumerate(durations):
        end += d
        if pos < end:
            return i
    return None
