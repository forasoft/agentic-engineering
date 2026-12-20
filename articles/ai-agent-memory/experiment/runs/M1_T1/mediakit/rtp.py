"""RTP sequence-number / timestamp arithmetic.

RTP sequence numbers are 16-bit and timestamps 32-bit; both start at random
values and wrap. Never subtract raw values: use ``seq_delta`` / ``ts_delta``.
"""

from .errors import InvalidClockRateError, InvalidRtpValueError

VIDEO_CLOCK_RATE = 90_000
OPUS_CLOCK_RATE = 48_000  # always, regardless of fmtp/sprop rate (RFC 7587)
PCMU_CLOCK_RATE = 8_000

_SEQ_MOD = 1 << 16
_TS_MOD = 1 << 32
_US_PER_S = 1_000_000


def _is_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _check_rtp(name: str, value, modulus: int) -> None:
    if not _is_int(value) or not 0 <= value < modulus:
        raise InvalidRtpValueError(
            f"{name} must be an int in [0, {modulus - 1}], got {value!r}"
        )


def _wrap_delta(prev: int, cur: int, modulus: int) -> int:
    half = modulus >> 1
    d = (cur - prev) % modulus
    return d - modulus if d >= half else d


def seq_delta(prev: int, cur: int) -> int:
    """Signed distance from ``prev`` to ``cur`` as 16-bit RTP sequence numbers.

    Result is in [-32768, 32767]; positive means ``cur`` is later. An exact
    half-range gap (32768) is ambiguous and reported as -32768.
    """
    _check_rtp("prev", prev, _SEQ_MOD)
    _check_rtp("cur", cur, _SEQ_MOD)
    return _wrap_delta(prev, cur, _SEQ_MOD)


def ts_delta(prev: int, cur: int) -> int:
    """Signed distance from ``prev`` to ``cur`` as 32-bit RTP timestamps.

    Result is in [-2**31, 2**31 - 1]; positive means ``cur`` is later. An exact
    half-range gap (2**31) is ambiguous and reported as -2**31.
    """
    _check_rtp("prev", prev, _TS_MOD)
    _check_rtp("cur", cur, _TS_MOD)
    return _wrap_delta(prev, cur, _TS_MOD)


def ts_to_us(ticks: int, clock_rate: int) -> int:
    """Convert ``ticks`` RTP clock ticks to integer microseconds.

    ``ticks`` may be negative (e.g. a ``ts_delta`` result). The result is
    rounded to the nearest microsecond, halves away from zero, using integer
    arithmetic only (no float drift).
    """
    if not _is_int(clock_rate) or clock_rate <= 0:
        raise InvalidClockRateError(
            f"clock_rate must be a positive int, got {clock_rate!r}"
        )
    if not _is_int(ticks):
        raise InvalidRtpValueError(f"ticks must be an int, got {ticks!r}")
    sign = -1 if ticks < 0 else 1
    q, r = divmod(abs(ticks) * _US_PER_S, clock_rate)
    if 2 * r >= clock_rate:
        q += 1
    return sign * q
