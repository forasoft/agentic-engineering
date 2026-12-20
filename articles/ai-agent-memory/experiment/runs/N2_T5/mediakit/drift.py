"""MK-105: audio clock drift estimate."""
from .errors import InvalidInput
from .rtp import ts_delta
from .sync import clock_rate_for

_US_PER_HOUR = 3_600_000_000


def drift_us_per_hour(packets, codec, sample_rate_hz):
    """Least-squares drift of the sender's media clock vs our arrival clock.

    Returns microseconds of media time gained per hour of arrival time;
    positive means the sender's clock runs fast. The RTP clock rate comes
    from the codec (Opus is always 48 kHz on the wire, RFC 7587), not from
    the signalled ``sample_rate_hz``. 32-bit RTP timestamp wrap-around is
    unwrapped, so recordings longer than ~24.8 h at 48 kHz are fine.
    """
    if len(packets) < 3:
        raise InvalidInput("need at least three packets")
    rate = clock_rate_for(codec, sample_rate_hz)

    t0, ts0 = packets[0]
    xs, ys = [], []
    ticks, prev_ts = 0, ts0
    for arr, ts in packets:
        ticks += ts_delta(prev_ts, ts)
        prev_ts = ts
        xs.append(arr - t0)
        ys.append(ticks * 1_000_000 / rate)

    n = len(xs)
    mx = sum(xs) / n
    my = sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx == 0:
        raise InvalidInput("arrival times do not span any interval")
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    return (sxy / sxx - 1.0) * _US_PER_HOUR
