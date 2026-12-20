"""Audio media-clock drift estimation (MK-105)."""
from .errors import InvalidInput
from .rtp import ts_delta
from .sync import clock_rate_for

US_PER_HOUR = 3_600_000_000


def drift_us_per_hour(packets, codec, sample_rate_hz):
    """Least-squares drift of the sender's media clock vs. our arrival clock.

    ``packets`` is a list of ``(arrival_us, rtp_ts)``. Returns microseconds of
    media time gained (positive) or lost (negative) per hour of arrival time.

    The RTP clock rate comes from the codec, not from the signalled
    ``sample_rate_hz`` (Opus RTP always uses a 48 kHz clock, RFC 7587).
    RTP timestamps are unwrapped across 32-bit wraparound, so recordings
    longer than one wrap period (~24.8 h at 48 kHz) are handled, as long as
    consecutive packets are less than 2**31 ticks apart.
    """
    if packets is None or len(packets) < 3:
        raise InvalidInput("need at least three packets")
    rate = clock_rate_for(codec, sample_rate_hz)

    arr0, ts_prev = packets[0]
    xs, ys = [], []
    ticks = 0
    for i, (arr, ts) in enumerate(packets):
        if i:
            ticks += ts_delta(ts_prev, ts)
            ts_prev = ts
        xs.append(float(arr - arr0))
        ys.append(ticks * 1_000_000 / rate)

    n = len(xs)
    mx = sum(xs) / n
    my = sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx == 0:
        raise InvalidInput("arrival times do not vary")
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    return (sxy / sxx - 1.0) * US_PER_HOUR
