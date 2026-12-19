from decimal import Decimal, ROUND_HALF_UP
def _to_ms(x):
    return int((Decimal(str(x)) * 1000).quantize(Decimal(1), rounding=ROUND_HALF_UP))
def segment_for_time(t, durations):
    if not durations:
        return None
    if t < 0:
        return None
    t_ms = _to_ms(t)
    ms_durations = [_to_ms(d) for d in durations]
    total_ms = sum(ms_durations)
    if t_ms >= total_ms:
        return None
    start = 0
    for i, d in enumerate(ms_durations):
        if start <= t_ms < start + d:
            return i
        start += d
    return None
