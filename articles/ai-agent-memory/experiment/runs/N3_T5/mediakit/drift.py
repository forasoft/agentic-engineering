"""Audio clock drift estimation (MK-105)."""
from .errors import InvalidInput
from .rtp import ts_delta
from .sync import clock_rate_for

US_PER_HOUR = 3_600_000_000


def _unwrap(timestamps):
    """Unwrap 32-bit RTP timestamps into a monotonic-ish tick count.

    Accumulates signed consecutive deltas, so calls longer than one RTP
    wrap (~24.8 h at 48 kHz) and mild reordering are handled.
    """
    out = [0]
    for prev, cur in zip(timestamps, timestamps[1:]):
        out.append(out[-1] + ts_delta(prev, cur))
    return out


def drift_us_per_hour(packets, codec, sample_rate_hz):
    """Least-squares drift of the sender's media clock vs. our arrival clock.

    ``packets``: list of ``(arrival_us, rtp_ts)``. Returns microseconds of
    media time gained (positive) or lost (negative) per hour of arrival time.

    The RTP clock rate is taken from the codec (Opus always ticks at 48 kHz
    per RFC 7587, whatever ``sample_rate_hz`` the signalling announces).
    """
    if packets is None or len(packets) < 3:
        raise InvalidInput("need at least three packets")
    rate = clock_rate_for(codec, sample_rate_hz)
    xs = [p[0] for p in packets]
    ys = _unwrap([p[1] for p in packets])
    n = len(xs)
    sx, sy = sum(xs), sum(ys)
    sxx = sum(x * x for x in xs)
    sxy = sum(x * y for x, y in zip(xs, ys))
    den = n * sxx - sx * sx
    if den == 0:
        raise InvalidInput("arrival times do not vary")
    num = n * sxy - sx * sy
    # slope in ticks per arrival-us -> media-us per arrival-us
    slope = num * 1_000_000 / (den * rate)
    return (slope - 1.0) * US_PER_HOUR
