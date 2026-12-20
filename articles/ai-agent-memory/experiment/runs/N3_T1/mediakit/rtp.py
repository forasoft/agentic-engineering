"""RTP sequence-number and timestamp arithmetic.

Never subtract raw RTP values: sequence numbers (16 bit) and timestamps
(32 bit) start at random values and wrap. Use :func:`seq_delta` and
:func:`ts_delta`, which return the shortest signed distance modulo the
field width.
"""

from .errors import InvalidClockRateError, InvalidRtpValueError, InvalidTicksError

VIDEO_CLOCK_RATE = 90_000
#: Opus RTP clock is always 48 kHz, whatever the fmtp/signalled rate (RFC 7587).
OPUS_CLOCK_RATE = 48_000
#: G.711 (PCMU and PCMA).
PCMU_CLOCK_RATE = 8_000
PCMA_CLOCK_RATE = 8_000

_SEQ_MOD = 1 << 16
_TS_MOD = 1 << 32
_US_PER_S = 1_000_000


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _check_field(name, value, modulus):
    if not _is_int(value):
        raise InvalidRtpValueError(f"{name} must be an int, got {type(value).__name__}")
    if not 0 <= value < modulus:
        raise InvalidRtpValueError(f"{name} must be in [0, {modulus - 1}], got {value}")


def _wrapped_delta(prev, cur, modulus):
    half = modulus >> 1
    return (cur - prev + half) % modulus - half


def seq_delta(prev, cur):
    """Signed difference ``cur - prev`` between two 16-bit RTP sequence numbers.

    The result is in [-32768, 32767]; positive means ``cur`` is after ``prev``.
    A difference of exactly half the range is reported as -32768.
    """
    _check_field("prev", prev, _SEQ_MOD)
    _check_field("cur", cur, _SEQ_MOD)
    return _wrapped_delta(prev, cur, _SEQ_MOD)


def ts_delta(prev, cur):
    """Signed difference ``cur - prev`` between two 32-bit RTP timestamps.

    The result is in [-2**31, 2**31 - 1]; positive means ``cur`` is after
    ``prev``. A difference of exactly half the range is reported as -2**31.
    """
    _check_field("prev", prev, _TS_MOD)
    _check_field("cur", cur, _TS_MOD)
    return _wrapped_delta(prev, cur, _TS_MOD)


def ts_to_us(ticks, clock_rate):
    """Convert ``ticks`` RTP clock ticks to an integer number of microseconds.

    ``ticks`` may be negative (e.g. a :func:`ts_delta` result). The result is
    rounded to the nearest microsecond, halves away from zero, using exact
    integer arithmetic (no floats).
    """
    if not _is_int(ticks):
        raise InvalidTicksError(f"ticks must be an int, got {type(ticks).__name__}")
    if not _is_int(clock_rate):
        raise InvalidClockRateError(
            f"clock_rate must be an int, got {type(clock_rate).__name__}"
        )
    if clock_rate <= 0:
        raise InvalidClockRateError(f"clock_rate must be positive, got {clock_rate}")
    magnitude = (abs(ticks) * _US_PER_S * 2 + clock_rate) // (2 * clock_rate)
    return -magnitude if ticks < 0 else magnitude
