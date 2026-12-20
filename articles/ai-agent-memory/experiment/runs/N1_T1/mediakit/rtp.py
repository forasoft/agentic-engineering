"""RTP sequence-number and timestamp arithmetic.

RTP sequence numbers are 16-bit and timestamps 32-bit unsigned values that
start at random offsets and wrap around. Never subtract raw values; use
``seq_delta`` / ``ts_delta``.
"""

from .errors import InvalidArgumentError, InvalidClockRateError

VIDEO_CLOCK_RATE = 90_000
# Opus always uses a 48 kHz RTP clock, regardless of fmtp/signalled rate (RFC 7587).
OPUS_CLOCK_RATE = 48_000
# G.711 (PCMU and PCMA) uses an 8 kHz RTP clock.
PCMU_CLOCK_RATE = 8_000

_SEQ_MOD = 1 << 16
_TS_MOD = 1 << 32
_US_PER_S = 1_000_000


def _check_int(name, value):
    # bool is a subclass of int but is never a meaningful RTP value.
    if isinstance(value, bool) or not isinstance(value, int):
        raise InvalidArgumentError(
            f"{name} must be an int, got {type(value).__name__}"
        )


def _wrap_delta(prev, cur, modulus, kind):
    _check_int("prev", prev)
    _check_int("cur", cur)
    for name, v in (("prev", prev), ("cur", cur)):
        if not 0 <= v < modulus:
            raise InvalidArgumentError(
                f"{name} {kind} {v} out of range [0, {modulus - 1}]"
            )
    half = modulus >> 1
    d = (cur - prev) % modulus
    return d - modulus if d >= half else d


def seq_delta(prev, cur):
    """Signed difference ``cur - prev`` between two 16-bit RTP sequence numbers.

    Accounts for wraparound. The result lies in ``[-32768, 32767]``; a gap of
    exactly half the range is reported as negative.
    """
    return _wrap_delta(prev, cur, _SEQ_MOD, "sequence number")


def ts_delta(prev, cur):
    """Signed difference ``cur - prev`` between two 32-bit RTP timestamps.

    Accounts for wraparound. The result lies in ``[-2**31, 2**31 - 1]``; a gap
    of exactly half the range is reported as negative.
    """
    return _wrap_delta(prev, cur, _TS_MOD, "timestamp")


def ts_to_us(ticks, clock_rate):
    """Convert ``ticks`` RTP clock ticks to integer microseconds.

    ``ticks`` may be negative (e.g. a ``ts_delta`` result). Uses exact integer
    arithmetic and rounds to the nearest microsecond, ties away from zero, so
    ``ts_to_us(-t, r) == -ts_to_us(t, r)``.

    Raises ``InvalidClockRateError`` if ``clock_rate`` is not a positive int.
    """
    _check_int("ticks", ticks)
    if isinstance(clock_rate, bool) or not isinstance(clock_rate, int):
        raise InvalidClockRateError(
            f"clock_rate must be an int, got {type(clock_rate).__name__}"
        )
    if clock_rate <= 0:
        raise InvalidClockRateError(f"clock_rate must be positive, got {clock_rate}")
    sign = -1 if ticks < 0 else 1
    q, r = divmod(abs(ticks) * _US_PER_S, clock_rate)
    if 2 * r >= clock_rate:
        q += 1
    return sign * q
