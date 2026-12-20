from .config import FREEZE_MAD_MAX, FREEZE_MIN_US
from .errors import InvalidInput
from .rtp import VIDEO_CLOCK_RATE, ts_delta, ts_to_us


def _mad(a: bytes, b: bytes) -> float:
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


def detect_freezes(frames, min_freeze_us=None):
    if not frames:
        raise InvalidInput("no frames")
    size = len(frames[0][1])
    if size == 0 or any(len(f[1]) != size for f in frames):
        raise InvalidInput("frame sizes differ")
    min_us = FREEZE_MIN_US if min_freeze_us is None else min_freeze_us
    t0 = frames[0][0]
    times = [ts_to_us(ts_delta(t0, ts), VIDEO_CLOCK_RATE) for ts, _ in frames]
    out, start = [], None
    for k in range(1, len(frames)):
        same = _mad(frames[k][1], frames[k - 1][1]) <= FREEZE_MAD_MAX
        if same and start is None:
            start = k - 1
        if (not same or k == len(frames) - 1) and start is not None:
            end = k if same else k - 1
            dur = times[end] - times[start]
            if dur >= min_us:
                out.append((times[start], dur))
            start = None
    return out
