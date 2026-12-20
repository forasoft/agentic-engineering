from .errors import InvalidInput
from .rtp import ts_delta, ts_to_us


def interarrival_jitter_us(packets, clock_rate):
    if len(packets) < 2:
        raise InvalidInput("need at least two packets")
    j = 0.0
    prev_arr, prev_ts = packets[0]
    for arr, ts in packets[1:]:
        arr_ticks = (arr - prev_arr) * clock_rate / 1_000_000
        d = arr_ticks - ts_delta(prev_ts, ts)
        j += (abs(d) - j) / 16
        prev_arr, prev_ts = arr, ts
    return ts_to_us(j, clock_rate)


def jitter_alarm(jitter_us, threshold_us=None):
    from .config import JITTER_ALARM_US
    return jitter_us > (JITTER_ALARM_US if threshold_us is None else threshold_us)
