def segment_for_time(t, durations):
    if not durations or t < 0:
        return None
    acc = 0.0
    for i, d in enumerate(durations):
        acc += d
        if t < acc:
            return i
    return None
