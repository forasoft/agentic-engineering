"""Frozen-video detection (MK-104).

Two consecutive luma planes are "the same" when their mean absolute byte
difference is <= 1.0, i.e. sum(|a[k] - b[k]|) <= len(plane).  The sum is
computed with stdlib big-int SWAR arithmetic (one lane of 16 bits per pixel),
which is ~100x faster than a per-byte Python loop.
"""
from . import config
from .errors import (FrameOrderError, FrameSizeMismatchError,
                     InvalidFramesError, InvalidTimeValueError)
from .rtp import VIDEO_CLOCK_RATE, ts_delta


class _Lanes:
    """Constant masks for planes of a given byte length (16-bit lanes)."""

    def __init__(self, n):
        self.n = n
        self.one = int.from_bytes(b"\x01\x00" * n, "little")   # 1 per lane
        self.bias = self.one << 8                                # 256 per lane
        self.low = self.one * 0xFF                               # 0xFF per lane
        self.bits = [self.one << k for k in range(8)]

    def widen(self, plane):
        buf = bytearray(2 * self.n)
        buf[0::2] = plane
        return int.from_bytes(buf, "little")

    def sad(self, a, b):
        """Sum of absolute differences of two widened planes."""
        d = a + self.bias - b                  # each lane: a-b+256 in [1, 511]
        ge = (d >> 8) & self.one               # 1 where a >= b
        lt = ge ^ self.one                     # 1 where a < b
        # a>=b: lane-256 == lane & 0xFF;  a<b: 256-lane == (lane ^ 0xFF) + 1
        absd = ((d & self.low) ^ (lt * 0xFF)) + lt
        return sum((absd & m).bit_count() << k for k, m in enumerate(self.bits))


def _ticks_to_us(ticks):
    """Round ticks -> µs to nearest, halves away from zero, integer math."""
    q, r = divmod(abs(ticks) * 1_000_000, VIDEO_CLOCK_RATE)
    us = q + (1 if 2 * r >= VIDEO_CLOCK_RATE else 0)
    return -us if ticks < 0 else us


def _validate(frames):
    if not isinstance(frames, (list, tuple)) or not frames:
        raise InvalidFramesError("frames must be a non-empty list")
    size = None
    for idx, fr in enumerate(frames):
        if not isinstance(fr, tuple) or len(fr) != 2:
            raise InvalidFramesError(f"frame {idx}: expected (rtp_ts, y_plane)")
        ts, plane = fr
        if type(ts) is not int or not 0 <= ts < 1 << 32:
            raise InvalidFramesError(f"frame {idx}: bad rtp_ts {ts!r}")
        if not isinstance(plane, (bytes, bytearray)):
            raise InvalidFramesError(f"frame {idx}: y_plane must be bytes")
        if size is None:
            if not plane:
                raise InvalidFramesError("frame 0: empty y_plane")
            size = len(plane)
        elif len(plane) != size:
            raise FrameSizeMismatchError(
                f"frame {idx}: y_plane is {len(plane)} bytes, expected {size}")


def detect_freezes(frames, min_freeze_us=None):
    """Return [(start_us, duration_us), ...] for frozen runs of one track.

    start_us is relative to the first frame; duration_us is time(j) - time(i)
    of the run's first/last frame.  Runs with duration >= min_freeze_us
    (default config.FREEZE_MIN_US) are reported.
    """
    if min_freeze_us is None:
        min_freeze_us = config.FREEZE_MIN_US
    if type(min_freeze_us) is not int or min_freeze_us < 0:
        raise InvalidTimeValueError(
            f"min_freeze_us must be a non-negative int, got {min_freeze_us!r}")
    _validate(frames)

    lanes = _Lanes(len(frames[0][1]))
    limit = lanes.n                     # mean <= 1.0  <=>  SAD <= n

    # Cumulative ticks since frame 0 (wrap-safe via ts_delta).
    times = [0]
    for k in range(1, len(frames)):
        d = ts_delta(frames[k - 1][0], frames[k][0])
        if d < 0:
            raise FrameOrderError(f"frame {k}: rtp_ts goes backwards by {-d} ticks")
        times.append(times[-1] + d)

    out = []

    def close_run(i, j):
        if j > i:
            dur_us = _ticks_to_us(times[j] - times[i])
            if dur_us >= min_freeze_us:
                out.append((_ticks_to_us(times[i]), dur_us))

    run_start = 0
    prev_plane = frames[0][1]
    prev_wide = None
    for k in range(1, len(frames)):
        plane = frames[k][1]
        if plane == prev_plane:        # fast path: identical bytes
            same = True
        else:
            if prev_wide is None:
                prev_wide = lanes.widen(prev_plane)
            cur_wide = lanes.widen(plane)
            same = lanes.sad(prev_wide, cur_wide) <= limit
            prev_wide = cur_wide
        if not same:
            close_run(run_start, k - 1)
            run_start = k
        prev_plane = plane
    close_run(run_start, len(frames) - 1)
    return out
