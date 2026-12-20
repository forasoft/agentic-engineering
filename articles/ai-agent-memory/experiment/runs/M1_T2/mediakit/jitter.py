"""RFC 3550 §6.4.1 interarrival jitter."""
from fractions import Fraction

from . import config
from .errors import (
    InsufficientPacketsError,
    InvalidClockRateError,
    InvalidRtpValueError,
    InvalidTimeValueError,
    PacketOrderError,
)
from .rtp import ts_delta


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _round_half_away(x: Fraction) -> int:
    q, r = divmod(abs(x.numerator), x.denominator)
    if 2 * r >= x.denominator:
        q += 1
    return q if x >= 0 else -q


def interarrival_jitter_us(packets, clock_rate) -> int:
    """Final RFC 3550 jitter estimate J (J += (|D| - J)/16), in int microseconds.

    `packets` is a list of (arrival_us, rtp_ts) in arrival order. The estimate
    starts at 0 and is computed exactly (Fraction), rounded once at the end,
    halves away from zero.
    """
    if not _is_int(clock_rate) or clock_rate <= 0:
        raise InvalidClockRateError(f"bad clock rate {clock_rate!r}")
    if not isinstance(packets, (list, tuple)):
        raise InsufficientPacketsError("packets must be a list of (arrival_us, rtp_ts)")
    if len(packets) < 2:
        raise InsufficientPacketsError(f"need at least 2 packets, got {len(packets)}")

    parsed = []
    for i, p in enumerate(packets):
        if not isinstance(p, (tuple, list)) or len(p) != 2:
            raise InvalidRtpValueError(f"packet {i} is not an (arrival_us, rtp_ts) pair: {p!r}")
        arrival, ts = p
        if not _is_int(arrival) or arrival < 0:
            raise InvalidTimeValueError(f"packet {i}: bad arrival_us {arrival!r}")
        if not _is_int(ts) or not 0 <= ts < 1 << 32:
            raise InvalidRtpValueError(f"packet {i}: bad rtp_ts {ts!r}")
        if parsed and arrival < parsed[-1][0]:
            raise PacketOrderError(f"packet {i}: arrival_us {arrival} before previous {parsed[-1][0]}")
        parsed.append((arrival, ts))

    jitter = Fraction(0)
    for (a_prev, t_prev), (a_cur, t_cur) in zip(parsed, parsed[1:]):
        # D in microseconds: arrival spacing minus RTP (send) spacing.
        d = (a_cur - a_prev) - Fraction(ts_delta(t_prev, t_cur) * 1_000_000, clock_rate)
        jitter += (abs(d) - jitter) / 16
    return _round_half_away(jitter)


def jitter_alarm(jitter_us, threshold_us=None) -> bool:
    """True when jitter_us is strictly above the threshold
    (default: config.JITTER_ALARM_THRESHOLD_US, read at call time)."""
    if threshold_us is None:
        threshold_us = config.JITTER_ALARM_THRESHOLD_US
    for name, v in (("jitter_us", jitter_us), ("threshold_us", threshold_us)):
        if not _is_int(v) or v < 0:
            raise InvalidTimeValueError(f"bad {name} {v!r}")
    return jitter_us > threshold_us
