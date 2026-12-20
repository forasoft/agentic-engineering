def segment_for_time(t, durations):
    if not durations or t < 0:
        return None
    pos = round(t * 1000)
    end = 0
    for i, d in enumerate(durations):
        end += round(d * 1000)
        if pos <= end:
            return i
    return None
