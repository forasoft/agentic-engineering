"""RTP sequence-number and timestamp arithmetic.

Never subtract raw RTP values: sequence numbers (16 bit) and timestamps
(32 bit) start at random values and wrap. Use ``seq_delta``/``ts_delta``.
"""

from mediakit.errors import InvalidInputError

VIDEO_CLOCK_RATE = 90_000
# RFC 7587: the Opus RTP clock is always 48 kHz, whatever fmtp/signalling says.
OPUS_CLOCK_RATE = 48_000
# G.711 (PCMU and PCMA).
PCMU_CLOCK_RATE = 8_000
PCMA_CLOCK_RATE = 8_000

_SEQ_MOD = 1 << 16
_TS_MOD = 1 << 32
_US_PER_S = 1_000_000


def _check_int(name, value):
    # bool is an int subclass but never a valid RTP value.
    if isinstance(value, bool) or not isinstance(value, int):
        raise InvalidInputError(f"{name} must be an int, got {type(value).__name__}")


def _check_unsigned(name, value, modulus):
    _check_int(name, value)
    if not 0 <= value < modulus:
        raise InvalidInputError(f"{name} must be in [0, {modulus - 1}], got {value}")


def _wrapped_delta(prev, cur, modulus):
    d = (cur - prev) % modulus
    # Exactly half the range is ambiguous (RFC 1982); treat it as negative.
    return d - modulus if d >= modulus // 2 else d


def seq_delta(prev, cur):
    """Signed distance from sequence number ``prev`` to ``cur``.

    Result is in [-32768, 32767]; positive means ``cur`` is newer.
    """
    _check_unsigned("prev", prev, _SEQ_MOD)
    _check_unsigned("cur", cur, _SEQ_MOD)
    return _wrapped_delta(prev, cur, _SEQ_MOD)


def ts_delta(prev, cur):
    """Signed distance in clock ticks from RTP timestamp ``prev`` to ``cur``.

    Result is in [-2**31, 2**31 - 1]; positive means ``cur`` is later.
    """
    _check_unsigned("prev", prev, _TS_MOD)
    _check_unsigned("cur", cur, _TS_MOD)
    return _wrapped_delta(prev, cur, _TS_MOD)


def ts_to_us(ticks, clock_rate):
    """Convert ``ticks`` RTP clock ticks to integer microseconds.

    ``ticks`` may be negative (e.g. a ``ts_delta`` result). Uses exact integer
    arithmetic, rounding to the nearest microsecond, halves away from zero.
    """
    _check_int("ticks", ticks)
    _check_int("clock_rate", clock_rate)
    if clock_rate <= 0:
        raise InvalidInputError(f"clock_rate must be positive, got {clock_rate}")
    sign = -1 if ticks < 0 else 1
    q, r = divmod(abs(ticks) * _US_PER_S, clock_rate)
    if 2 * r >= clock_rate:
        q += 1
    return sign * q
