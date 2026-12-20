"""RTP sequence-number and timestamp arithmetic.

RTP sequence numbers are 16-bit and timestamps 32-bit unsigned counters that
start at random values and wrap. Never subtract raw values; use
``seq_delta``/``ts_delta``.
"""

from .errors import InvalidArgumentError

VIDEO_CLOCK_RATE = 90_000
#: Always 48 kHz regardless of the signalled sample rate (RFC 7587).
OPUS_CLOCK_RATE = 48_000
PCMU_CLOCK_RATE = 8_000

_SEQ_MOD = 1 << 16
_TS_MOD = 1 << 32


def _check_int(name, value):
    # bool is a subclass of int but never a meaningful RTP value.
    if not isinstance(value, int) or isinstance(value, bool):
        raise InvalidArgumentError(
            f"{name} must be an int, got {type(value).__name__}"
        )


def _check_unsigned(name, value, modulus):
    _check_int(name, value)
    if not 0 <= value < modulus:
        raise InvalidArgumentError(
            f"{name} must be in [0, {modulus - 1}], got {value}"
        )


def _wrap_delta(prev, cur, modulus):
    half = modulus // 2
    d = (cur - prev) % modulus
    return d - modulus if d >= half else d


def seq_delta(prev, cur):
    """Signed distance from ``prev`` to ``cur`` as 16-bit RTP sequence numbers.

    Result is in [-32768, 32767]; a distance of exactly 32768 is ambiguous
    and reported as -32768.
    """
    _check_unsigned("prev", prev, _SEQ_MOD)
    _check_unsigned("cur", cur, _SEQ_MOD)
    return _wrap_delta(prev, cur, _SEQ_MOD)


def ts_delta(prev, cur):
    """Signed distance in ticks from ``prev`` to ``cur`` as 32-bit RTP timestamps.

    Result is in [-2**31, 2**31 - 1]; a distance of exactly 2**31 is
    ambiguous and reported as -2**31.
    """
    _check_unsigned("prev", prev, _TS_MOD)
    _check_unsigned("cur", cur, _TS_MOD)
    return _wrap_delta(prev, cur, _TS_MOD)


def ts_to_us(ticks, clock_rate):
    """Convert ``ticks`` RTP clock ticks to integer microseconds.

    ``ticks`` may be negative (e.g. a ``ts_delta`` result). The result is
    computed with exact integer arithmetic and rounded to the nearest
    microsecond, halves away from zero, so ``ts_to_us(-t, r) == -ts_to_us(t, r)``.
    """
    _check_int("ticks", ticks)
    _check_int("clock_rate", clock_rate)
    if clock_rate <= 0:
        raise InvalidArgumentError(f"clock_rate must be positive, got {clock_rate}")
    sign = -1 if ticks < 0 else 1
    q, r = divmod(abs(ticks) * 1_000_000, clock_rate)
    if 2 * r >= clock_rate:
        q += 1
    return sign * q
