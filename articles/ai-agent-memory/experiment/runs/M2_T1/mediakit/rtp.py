"""RTP sequence-number / timestamp arithmetic.

Chrome starts sequence numbers and timestamps at random values and both wrap,
so never subtract raw RTP values: use ``seq_delta`` / ``ts_delta``.
"""

from .errors import InvalidInputError

VIDEO_CLOCK_RATE = 90_000
#: Opus RTP clock is always 48 kHz, whatever the fmtp says (RFC 7587).
OPUS_CLOCK_RATE = 48_000
PCMU_CLOCK_RATE = 8_000

SEQ_MOD = 1 << 16
TS_MOD = 1 << 32

_US_PER_S = 1_000_000


def _check_int(name, value):
    # bool is an int subclass but is never a meaningful RTP value.
    if not isinstance(value, int) or isinstance(value, bool):
        raise InvalidInputError(f"{name} must be an int, got {type(value).__name__}")


def _check_field(name, value, modulus):
    _check_int(name, value)
    if not 0 <= value < modulus:
        raise InvalidInputError(f"{name} must be in [0, {modulus - 1}], got {value}")


def _wrap_delta(prev, cur, modulus):
    d = (cur - prev) % modulus
    return d - modulus if d >= modulus // 2 else d


def seq_delta(prev, cur):
    """Signed distance from ``prev`` to ``cur`` (16-bit, wrap-aware).

    Result is in [-32768, 32767]; positive means ``cur`` is newer.
    """
    _check_field("prev", prev, SEQ_MOD)
    _check_field("cur", cur, SEQ_MOD)
    return _wrap_delta(prev, cur, SEQ_MOD)


def ts_delta(prev, cur):
    """Signed distance in ticks from ``prev`` to ``cur`` (32-bit, wrap-aware).

    Result is in [-2**31, 2**31 - 1]; positive means ``cur`` is later.
    """
    _check_field("prev", prev, TS_MOD)
    _check_field("cur", cur, TS_MOD)
    return _wrap_delta(prev, cur, TS_MOD)


def ts_to_us(ticks, clock_rate):
    """Convert RTP clock ticks to integer microseconds.

    ``ticks`` may be negative (e.g. a ``ts_delta`` result). Uses exact integer
    arithmetic, rounding to the nearest microsecond, halves away from zero.
    """
    _check_int("ticks", ticks)
    _check_int("clock_rate", clock_rate)
    if clock_rate <= 0:
        raise InvalidInputError(f"clock_rate must be positive, got {clock_rate}")
    q, r = divmod(abs(ticks) * _US_PER_S, clock_rate)
    if 2 * r >= clock_rate:
        q += 1
    return q if ticks >= 0 else -q
