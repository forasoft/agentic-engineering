"""RTP interarrival jitter (RFC 3550 section 6.4.1)."""
from fractions import Fraction

from . import config
from .errors import InvalidInput
from .rtp import ts_delta, ts_to_us

_TS_MAX = 0xFFFFFFFF


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _round_half_away(x: Fraction) -> int:
    n = abs(x)
    r = int(n + Fraction(1, 2))
    return r if x >= 0 else -r


def interarrival_jitter_us(packets, clock_rate: int) -> int:
    """Final RFC 3550 jitter estimate for one stream, in integer microseconds.

    ``packets`` is a sequence of ``(arrival_us, rtp_ts)`` in arrival order.
    The running estimate J += (|D| - J) / 16 is kept exactly (Fraction) and
    rounded to the nearest microsecond only at the end.
    """
    if not _is_int(clock_rate) or clock_rate <= 0:
        raise InvalidInput(f"bad clock rate {clock_rate!r}")
    try:
        pkts = list(packets)
    except TypeError:
        raise InvalidInput("packets must be a sequence of (arrival_us, rtp_ts)") from None
    if len(pkts) < 2:
        raise InvalidInput(f"need at least 2 packets, got {len(pkts)}")
    for i, p in enumerate(pkts):
        if not isinstance(p, (tuple, list)) or len(p) != 2:
            raise InvalidInput(f"packet {i} is not an (arrival_us, rtp_ts) pair: {p!r}")
        arrival, ts = p
        if not _is_int(arrival):
            raise InvalidInput(f"packet {i}: arrival_us must be int, got {arrival!r}")
        if not _is_int(ts) or not 0 <= ts <= _TS_MAX:
            raise InvalidInput(f"packet {i}: rtp_ts must be a 32-bit unsigned int, got {ts!r}")
        if i and arrival < pkts[i - 1][0]:
            raise InvalidInput(f"packet {i}: arrival_us goes backwards")

    j = Fraction(0)
    for (r_prev, s_prev), (r_cur, s_cur) in zip(pkts, pkts[1:]):
        d = (r_cur - r_prev) - ts_to_us(ts_delta(s_prev, s_cur), clock_rate)
        j += (abs(d) - j) / 16
    return _round_half_away(j)


def jitter_alarm(jitter_us: int, threshold_us: int | None = None) -> bool:
    """True when ``jitter_us`` is strictly above the threshold.

    ``threshold_us=None`` uses ``config.JITTER_ALARM_THRESHOLD_US`` (read at
    call time so runtime tuning takes effect).
    """
    if threshold_us is None:
        threshold_us = config.JITTER_ALARM_THRESHOLD_US
    if not _is_int(jitter_us) or jitter_us < 0:
        raise InvalidInput(f"jitter_us must be a non-negative int, got {jitter_us!r}")
    if not _is_int(threshold_us) or threshold_us < 0:
        raise InvalidInput(f"threshold_us must be a non-negative int, got {threshold_us!r}")
    return jitter_us > threshold_us
