"""RFC 3550 §6.4.1 interarrival jitter."""
from . import config
from .errors import InvalidInput
from .rtp import ts_delta


def interarrival_jitter_us(packets, clock_rate) -> float:
    """Final RFC 3550 interarrival jitter estimate, in microseconds.

    ``packets`` is a list of ``(arrival_us, rtp_ts)`` tuples in arrival order
    for one RTP stream. RTP timestamp wraparound is handled. The estimate
    starts at 0 and is updated as J += (|D| - J) / 16 for each consecutive
    pair. Computed in floating-point microseconds (no intermediate rounding).
    """
    if clock_rate is None or isinstance(clock_rate, bool) or clock_rate <= 0:
        raise InvalidInput(f"bad clock rate {clock_rate}")
    if packets is None or len(packets) < 2:
        raise InvalidInput("need at least two packets to compute jitter")

    jitter = 0.0
    prev_arrival, prev_ts = packets[0]
    for arrival, ts in packets[1:]:
        rtp_us = ts_delta(prev_ts, ts) * 1_000_000 / clock_rate
        d = (arrival - prev_arrival) - rtp_us
        jitter += (abs(d) - jitter) / 16
        prev_arrival, prev_ts = arrival, ts
    return jitter


def jitter_alarm(jitter_us, threshold_us=None) -> bool:
    """True when ``jitter_us`` is strictly above the threshold.

    The default threshold is read from ``config.JITTER_ALARM_THRESHOLD_US``
    at call time, so runtime tuning of the config takes effect.
    """
    if threshold_us is None:
        threshold_us = config.JITTER_ALARM_THRESHOLD_US
    return jitter_us > threshold_us
