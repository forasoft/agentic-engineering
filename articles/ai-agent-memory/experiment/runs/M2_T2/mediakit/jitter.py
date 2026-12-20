"""RTP interarrival jitter (RFC 3550 section 6.4.1)."""
from . import config
from .errors import InvalidInput
from .rtp import ts_delta, ts_to_us


def _check_int(name, value, lo=None, hi=None):
    if isinstance(value, bool) or not isinstance(value, int):
        raise InvalidInput(f"{name} must be an int, got {type(value).__name__}")
    if lo is not None and value < lo:
        raise InvalidInput(f"{name} out of range: {value}")
    if hi is not None and value >= hi:
        raise InvalidInput(f"{name} out of range: {value}")


def _check_number(name, value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise InvalidInput(f"{name} must be a number, got {type(value).__name__}")
    if value != value or value < 0 or value == float("inf"):
        raise InvalidInput(f"{name} must be finite and >= 0, got {value}")


def interarrival_jitter_us(packets, clock_rate):
    """Final RFC 3550 interarrival jitter estimate, in microseconds (float).

    ``packets`` is a list of ``(arrival_us, rtp_ts)`` in arrival order for one
    stream. RTP timestamp wrap-around is handled; each timestamp delta is
    converted to microseconds with ``ts_to_us`` before computing D.
    """
    _check_int("clock_rate", clock_rate, lo=1)
    if not isinstance(packets, (list, tuple)) or len(packets) < 2:
        raise InvalidInput("need at least two packets")
    for i, p in enumerate(packets):
        if not isinstance(p, tuple) or len(p) != 2:
            raise InvalidInput(f"packet {i} must be an (arrival_us, rtp_ts) tuple")
        _check_int(f"packet {i} arrival_us", p[0], lo=0)
        _check_int(f"packet {i} rtp_ts", p[1], lo=0, hi=1 << 32)

    jitter = 0.0
    for (prev_arr, prev_ts), (arr, ts) in zip(packets, packets[1:]):
        if arr < prev_arr:
            raise InvalidInput("packets are not in arrival order")
        d = (arr - prev_arr) - ts_to_us(ts_delta(prev_ts, ts), clock_rate)
        jitter += (abs(d) - jitter) / 16
    return jitter


def jitter_alarm(jitter_us, threshold_us=None):
    """True when ``jitter_us`` is strictly above the threshold.

    ``threshold_us`` defaults to ``config.JITTER_ALARM_THRESHOLD_US``, read at
    call time so runtime tuning takes effect.
    """
    if threshold_us is None:
        threshold_us = config.JITTER_ALARM_THRESHOLD_US
    _check_number("jitter_us", jitter_us)
    _check_number("threshold_us", threshold_us)
    return jitter_us > threshold_us
