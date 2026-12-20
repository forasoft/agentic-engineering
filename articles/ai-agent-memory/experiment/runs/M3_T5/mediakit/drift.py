"""Audio clock drift estimate (MK-105)."""
from .errors import InvalidInput
from .rtp import ts_delta
from .sync import clock_rate_for

_US_PER_S = 1_000_000
_US_PER_HOUR = 3_600_000_000


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _div_round_half_away(num: int, den: int) -> int:
    """num/den rounded to nearest, halves away from zero; den > 0."""
    q, r = divmod(abs(num), den)
    if 2 * r >= den:
        q += 1
    return q if num >= 0 else -q


def drift_us_per_hour(packets, codec, sample_rate_hz) -> int:
    """Least-squares drift of the sender's media clock vs our arrival clock.

    ``packets``: sequence of ``(arrival_us, rtp_ts)`` for one audio stream,
    arrival_us non-decreasing ints, rtp_ts 32-bit unsigned ints (wrap-safe).
    Returns int µs of media time gained per hour of arrival time; positive
    means the sender's clock runs fast. The RTP clock rate comes from the
    codec (Opus is always 48 kHz); ``sample_rate_hz`` is validated only.
    """
    if not _is_int(sample_rate_hz) or sample_rate_hz <= 0:
        raise InvalidInput(f"bad sample_rate_hz {sample_rate_hz!r}")
    if not isinstance(codec, str):
        raise InvalidInput(f"bad codec {codec!r}")
    rate = clock_rate_for(codec, sample_rate_hz)
    if rate == 90_000:
        raise InvalidInput(f"{codec} is not an audio codec")
    if not isinstance(packets, (list, tuple)):
        raise InvalidInput("packets must be a list")
    if len(packets) < 3:
        raise InvalidInput("need at least three packets")

    # Exact integer sums over x = arrival - first arrival (µs) and
    # y = unwrapped RTP ticks since the first packet.
    n = sx = sy = sxx = sxy = 0
    x0 = prev_arr = prev_ts = None
    y = 0
    for p in packets:
        if not isinstance(p, (list, tuple)) or len(p) != 2:
            raise InvalidInput(f"bad packet {p!r}")
        arr, ts = p
        if not _is_int(arr):
            raise InvalidInput(f"bad arrival_us {arr!r}")
        if not _is_int(ts) or not 0 <= ts <= 0xFFFFFFFF:
            raise InvalidInput(f"bad rtp_ts {ts!r}")
        if x0 is None:
            x0 = arr
        else:
            if arr < prev_arr:
                raise InvalidInput("arrival_us must be non-decreasing")
            y += ts_delta(prev_ts, ts)
        prev_arr, prev_ts = arr, ts
        x = arr - x0
        n += 1
        sx += x
        sy += y
        sxx += x * x
        sxy += x * y

    den = n * sxx - sx * sx
    if den == 0:
        raise InvalidInput("all packets have the same arrival time")
    num = n * sxy - sx * sy  # slope = num/den ticks per µs
    # drift = (slope * 1e6 / rate - 1) * 3600e6
    return _div_round_half_away(
        (num * _US_PER_S - den * rate) * _US_PER_HOUR, den * rate)
