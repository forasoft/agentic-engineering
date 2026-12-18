def segment_for_time(t, durations):
    acc = 0
    for i, d in enumerate(durations):
        acc += d
        if t <= acc:
            return i + 1
    return len(durations)
