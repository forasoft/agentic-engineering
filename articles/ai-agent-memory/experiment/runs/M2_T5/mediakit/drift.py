"""Audio media-clock drift estimate (MK-105)."""
from .errors import InvalidInput
from .rtp import ts_delta
from .sync import clock_rate_for

_US_PER_S = 1_000_000
_US_PER_HOUR = 3_600 * _US_PER_S


def _check_int(name, v, lo=None, hi=None):
    if isinstance(v, bool) or not isinstance(v, int):
        raise InvalidInput(f"{name} must be int, got {v!r}")
    if (lo is not None and v < lo) or (hi is not None and v >= hi):
        raise InvalidInput(f"{name} out of range: {v}")


def drift_us_per_hour(packets, codec, sample_rate_hz):
    """Least-squares drift of the sender's RTP media clock vs our arrival clock.

    ``packets`` is a list of ``(arrival_us, rtp_ts)`` in arrival order.
    Returns microseconds of media time gained per hour of arrival time:
    positive means the sender's clock runs faster than ours.

    The RTP clock rate comes from the codec (Opus is always 48 kHz), not from
    the signalled ``sample_rate_hz``. RTP timestamps are unwrapped across
    2^32 wraps (an Opus stream wraps every ~24.9 h) using consecutive
    wrap-safe deltas, so consecutive packets must be < 2^31 ticks apart.
    The fit is computed with exact integer arithmetic (no float
    cancellation on multi-day calls); only the final result is a float.
    """
    if not isinstance(packets, (list, tuple)):
        raise InvalidInput("packets must be a list")
    if len(packets) < 3:
        raise InvalidInput("need at least three packets")
    if not isinstance(codec, str):
        raise InvalidInput(f"codec must be str, got {codec!r}")
    _check_int("sample_rate_hz", sample_rate_hz, lo=1)
    rate = clock_rate_for(codec, sample_rate_hz)

    n = len(packets)
    sx = sy = sxx = sxy = 0
    prev_arr = prev_ts = None
    y = 0
    for p in packets:
        if not isinstance(p, (tuple, list)) or len(p) != 2:
            raise InvalidInput(f"packet must be (arrival_us, rtp_ts), got {p!r}")
        arr, ts = p
        _check_int("arrival_us", arr)
        _check_int("rtp_ts", ts, lo=0, hi=1 << 32)
        if prev_arr is not None:
            if arr < prev_arr:
                raise InvalidInput("arrival_us must be non-decreasing")
            y += ts_delta(prev_ts, ts)
            x = arr - x0
        else:
            x0 = arr  # shift origin; keeps integers small, slope unchanged
            x = 0
        prev_arr, prev_ts = arr, ts
        sx += x
        sy += y
        sxx += x * x
        sxy += x * y

    den = n * sxx - sx * sx
    if den == 0:
        raise InvalidInput("all packets arrived at the same time")
    num = n * sxy - sx * sy
    # slope (ticks per arrival-µs) = num / den; media µs per arrival µs =
    # slope * 1e6 / rate. drift = (that - 1) * µs_per_hour.
    return (num * _US_PER_S - den * rate) * _US_PER_HOUR / (den * rate)
