"""Audio media-clock drift estimate (MK-105)."""
from .errors import (InsufficientPacketsError, InvalidClockRateError, InvalidRtpValueError,
                     InvalidTimeValueError, PacketOrderError, StreamKindError)
from .rtp import VIDEO_CLOCK_RATE, ts_delta
from .sync import clock_rate_for

US_PER_HOUR = 3_600_000_000
_MIN_PACKETS = 3


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _round_half_away(num: int, den: int) -> int:
    """Round num/den to nearest int, halves away from zero (den != 0)."""
    if den < 0:
        num, den = -num, -den
    q, r = divmod(abs(num), den)
    if 2 * r >= den:
        q += 1
    return q if num >= 0 else -q


def drift_us_per_hour(packets, codec, sample_rate_hz) -> int:
    """Least-squares drift of the sender's media clock vs our arrival clock.

    ``packets``: list of ``(arrival_us, rtp_ts)`` for one audio stream, in
    non-decreasing arrival order. Returns int µs of media time gained per hour
    of arrival time; positive = sender's media clock runs faster.

    The RTP clock comes from ``sync.clock_rate_for`` (Opus is always 48 kHz,
    whatever ``sample_rate_hz`` says). RTP ts are unwrapped with ``ts_delta``
    between consecutive packets, so consecutive packets must be less than
    2^31 ticks apart (~12.4 h at 48 kHz).
    """
    if not _is_int(sample_rate_hz) or sample_rate_hz <= 0:
        raise InvalidClockRateError(f"bad sample_rate_hz {sample_rate_hz!r}")
    rate = clock_rate_for(codec, sample_rate_hz)
    if rate == VIDEO_CLOCK_RATE:
        raise StreamKindError(f"{codec!r} is a video codec; drift needs an audio stream")
    try:
        packets = list(packets)
    except TypeError:
        raise InsufficientPacketsError("packets must be a list of (arrival_us, rtp_ts)")
    if len(packets) < _MIN_PACKETS:
        raise InsufficientPacketsError(f"need at least {_MIN_PACKETS} packets, got {len(packets)}")

    # Integer least-squares sums over x = arrival (µs, rel. to first) and
    # y = unwrapped RTP ticks (rel. to first); exact, no floats.
    n = sx = sy = sxx = sxy = 0
    first_arrival = prev_arrival = prev_ts = None
    y = 0
    for i, pkt in enumerate(packets):
        if not isinstance(pkt, (tuple, list)) or len(pkt) != 2:
            raise InvalidTimeValueError(f"packet {i} is not an (arrival_us, rtp_ts) pair")
        arrival, ts = pkt
        if not _is_int(arrival) or arrival < 0:
            raise InvalidTimeValueError(f"packet {i}: bad arrival_us {arrival!r}")
        if not _is_int(ts) or not 0 <= ts < 2**32:
            raise InvalidRtpValueError(f"packet {i}: bad rtp_ts {ts!r}")
        if prev_arrival is None:
            first_arrival = arrival
        else:
            if arrival < prev_arrival:
                raise PacketOrderError(f"packet {i}: arrival_us goes backwards")
            y += ts_delta(prev_ts, ts)
        x = arrival - first_arrival
        n += 1
        sx += x
        sy += y
        sxx += x * x
        sxy += x * y
        prev_arrival, prev_ts = arrival, ts

    den_xx = n * sxx - sx * sx
    if den_xx == 0:
        raise InsufficientPacketsError("all packets have the same arrival time")
    num_xy = n * sxy - sx * sy
    # slope (ticks per arrival-µs) = num_xy / den_xx; media µs per arrival µs
    # = slope * 1e6 / rate; drift per hour = (that - 1) * US_PER_HOUR.
    return _round_half_away((num_xy * 1_000_000 - den_xx * rate) * US_PER_HOUR, den_xx * rate)
