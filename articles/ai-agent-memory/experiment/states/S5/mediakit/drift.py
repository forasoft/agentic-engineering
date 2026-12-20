from .errors import InvalidInput
from .sync import clock_rate_for
from .rtp import ts_delta


def drift_us_per_hour(packets, codec, sample_rate_hz):
    if len(packets) < 3:
        raise InvalidInput("need at least three packets")
    rate = clock_rate_for(codec, sample_rate_hz)
    a0, t0 = packets[0]
    xs, ys, acc, prev = [], [], 0, t0
    for arr, ts in packets:
        acc += ts_delta(prev, ts)
        prev = ts
        xs.append(arr - a0)
        ys.append(acc * 1_000_000 / rate - (arr - a0))
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx == 0:
        raise InvalidInput("arrival times do not advance")
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    return round(slope * 3_600_000_000)
