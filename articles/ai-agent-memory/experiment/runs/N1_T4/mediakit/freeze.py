"""Frozen-video detection on decoded luma planes (MK-104)."""
from .errors import InvalidInput
from .rtp import VIDEO_CLOCK_RATE, ts_delta, ts_to_us

# Two frames are "the same" when mean |a - b| over luma bytes is <= this.
SAME_MAD_THRESHOLD = 1.0

try:  # optional fast path; the package itself has no hard dependencies
    import numpy as _np
except ImportError:  # pragma: no cover - depends on environment
    _np = None


class _StdlibSad:
    """Sum of absolute byte differences using big-int SWAR (no numpy).

    Each byte is spread into a 32-bit lane of one big int, so a whole frame
    is processed with a handful of C-level big-int operations.
    """

    def __init__(self, n):
        self.n = n
        self.ones = int.from_bytes(b"\x01\x00\x00\x00" * n, "little")
        self.off = self.ones << 8
        self.ff = self.ones * 0xFF
        self.lane_mod = (1 << 32) - 1  # lane sum via mod (2^32 - 1); sum <= 255*n fits

    def prepare(self, plane):
        buf = bytearray(4 * len(plane))
        buf[::4] = plane
        return int.from_bytes(buf, "little")

    def sad(self, a, b):
        t = a + self.off - b               # lane = a - b + 256, in [1, 511]
        m = (t >> 8) & self.ones           # 1 where a >= b
        notm = m ^ self.ones
        # a >= b: |d| = t & 0xFF ; a < b: |d| = (~t & 0xFF) + 1
        u = (t ^ (notm * 0xFF)) & self.ff
        return u % self.lane_mod + notm.bit_count()


class _NumpySad:
    def __init__(self, n):
        self.n = n

    def prepare(self, plane):
        return _np.frombuffer(plane, dtype=_np.uint8).astype(_np.int16)

    def sad(self, a, b):
        return int(_np.abs(a - b).sum(dtype=_np.int64))


def _make_sad(n, use_numpy):
    if use_numpy and _np is not None:
        return _NumpySad(n)
    return _StdlibSad(n)


def detect_freezes(frames, min_freeze_us=None, *, _use_numpy=True):
    """Find frozen-video periods in one video track.

    frames: list of (rtp_ts, y_plane) in decode order; rtp_ts on the 90 kHz
    video clock (32-bit wraparound handled), y_plane the raw luma bytes.
    Returns a list of (start_us, duration_us), start measured from the first
    frame's timestamp. Freezes shorter than min_freeze_us (default
    config.FREEZE_MIN_US = 500 ms) are dropped.
    """
    from .config import FREEZE_MIN_US
    min_us = FREEZE_MIN_US if min_freeze_us is None else min_freeze_us
    if min_us < 0:
        raise InvalidInput(f"negative min_freeze_us {min_us}")
    if not frames:
        raise InvalidInput("no frames")

    size = len(frames[0][1])
    if size == 0:
        raise InvalidInput("empty luma plane")
    sad_impl = _make_sad(size, _use_numpy)
    max_sad = size * SAME_MAD_THRESHOLD  # mean <= 1.0  <=>  sum <= n (exact, integer)

    # Unwrap RTP timestamps to ticks relative to the first frame.
    ticks = [0] * len(frames)
    prev_ts = frames[0][0]
    prev_plane = None
    prev_prep = None
    run_start = None  # index i of the current freeze run, if any
    freezes = []

    def close(i, j):
        if j > i:
            dur = ts_to_us(ticks[j] - ticks[i], VIDEO_CLOCK_RATE)
            if dur >= min_us:
                freezes.append((ts_to_us(ticks[i], VIDEO_CLOCK_RATE), dur))

    for k, (ts, plane) in enumerate(frames):
        if len(plane) != size:
            raise InvalidInput(f"frame {k} has {len(plane)} luma bytes, expected {size}")
        if k:
            d = ts_delta(prev_ts, ts)
            if d < 0:
                raise InvalidInput(f"frame {k} timestamp goes backwards")
            ticks[k] = ticks[k - 1] + d
        prev_ts = ts

        if k == 0:
            same = False
            prep = None
        elif plane == prev_plane:
            same = True  # byte-identical: the common frozen case, skip SAD
            prep = prev_prep
        else:
            if prev_prep is None:
                prev_prep = sad_impl.prepare(prev_plane)
            prep = sad_impl.prepare(plane)
            same = sad_impl.sad(prev_prep, prep) <= max_sad

        if same:
            if run_start is None:
                run_start = k - 1
        elif run_start is not None:
            close(run_start, k - 1)
            run_start = None
        prev_plane, prev_prep = plane, prep

    if run_start is not None:
        close(run_start, len(frames) - 1)
    return freezes
