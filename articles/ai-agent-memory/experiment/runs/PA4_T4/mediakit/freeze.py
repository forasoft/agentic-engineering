"""Frozen-video detection on decoded luma planes (MK-104)."""
from . import config
from .errors import (FrameOrderError, FrameSizeMismatchError, InvalidFrameError,
                     InvalidRtpValueError, InvalidTimeValueError, NoFramesError)
from .rtp import VIDEO_CLOCK_RATE, ts_delta

# Two frames are "the same" when mean |dY| <= 1, i.e. SAD <= number of pixels.
# Stdlib only: each plane is spread into 16-bit lanes of one big int so the
# per-pixel |a-b| is done with a handful of C-level big-int operations.


def _lanes(n, value):
    return int.from_bytes(value.to_bytes(2, "little") * n, "little")


class _SadKernel:
    def __init__(self, n):
        self.n = n
        self.bias = _lanes(n, 0x100)
        self.one = _lanes(n, 1)

    def spread(self, plane):
        buf = bytearray(2 * self.n)
        buf[0::2] = plane
        return int.from_bytes(buf, "little")

    def sad(self, a, b):
        x = a + self.bias - b                  # lane = a - b + 256, no borrows
        m = ((x >> 8) & self.one) * 0xFF       # 0xFF in lanes where a >= b
        mx = (a & m) | (b ^ (b & m))           # lane-wise max
        d = (mx << 1) - a - b                  # lane-wise max - min, each <= 255
        return sum(d.to_bytes(2 * self.n, "little")[0::2])


def _ticks_to_us(ticks):
    """Exact integer ticks -> µs, rounded half away from zero (ticks >= 0)."""
    q, r = divmod(ticks * 1_000_000, VIDEO_CLOCK_RATE)
    return q + (1 if 2 * r >= VIDEO_CLOCK_RATE else 0)


def _check_frame(idx, frame):
    if not isinstance(frame, tuple) or len(frame) != 2:
        raise InvalidFrameError(f"frame {idx}: expected (rtp_ts, y_plane) tuple")
    ts, plane = frame
    if isinstance(ts, bool) or not isinstance(ts, int) or not 0 <= ts < 2**32:
        raise InvalidRtpValueError(f"frame {idx}: bad rtp_ts {ts!r}")
    if not isinstance(plane, (bytes, bytearray)):
        raise InvalidFrameError(f"frame {idx}: y_plane must be bytes")
    if not plane:
        raise InvalidFrameError(f"frame {idx}: empty y_plane")
    return ts, plane


def detect_freezes(frames, min_freeze_us=None):
    """Return ``[(start_us, duration_us), ...]`` for frozen runs of one video track.

    ``start_us`` is relative to the first frame; RTP timestamps use the
    90 kHz video clock and may wrap. Runs with duration >= the minimum
    (default ``config.FREEZE_MIN_US``) are reported.
    """
    if min_freeze_us is None:
        min_freeze_us = config.FREEZE_MIN_US
    if isinstance(min_freeze_us, bool) or not isinstance(min_freeze_us, int) or min_freeze_us < 0:
        raise InvalidTimeValueError(f"min_freeze_us must be a non-negative int, got {min_freeze_us!r}")
    if not isinstance(frames, (list, tuple)):
        raise InvalidFrameError("frames must be a list of (rtp_ts, y_plane)")
    if not frames:
        raise NoFramesError("no frames")

    # Validate everything up front so bad input never yields a partial result.
    ts0, plane0 = _check_frame(0, frames[0])
    size = len(plane0)
    offsets = [0]                     # cumulative ticks since frame 0 (wrap-safe)
    prev_ts = ts0
    for idx in range(1, len(frames)):
        ts, plane = _check_frame(idx, frames[idx])
        if len(plane) != size:
            raise FrameSizeMismatchError(f"frame {idx}: {len(plane)} bytes, expected {size}")
        d = ts_delta(prev_ts, ts)
        if d < 0:
            raise FrameOrderError(f"frame {idx}: rtp_ts goes backwards by {-d} ticks")
        offsets.append(offsets[-1] + d)
        prev_ts = ts

    kernel = _SadKernel(size)
    result = []
    run_start = None
    prev_plane, prev_int = plane0, None
    for idx in range(1, len(frames) + 1):
        same = False
        if idx < len(frames):
            plane = frames[idx][1]
            if plane == prev_plane:   # fast path: exact duplicate (typical freeze)
                same = True
                cur_int = prev_int
            else:
                if prev_int is None:
                    prev_int = kernel.spread(prev_plane)
                cur_int = kernel.spread(plane)
                same = kernel.sad(prev_int, cur_int) <= size
            prev_plane, prev_int = plane, cur_int
        if same:
            if run_start is None:
                run_start = idx - 1
        elif run_start is not None:
            end = idx - 1
            duration = _ticks_to_us(offsets[end] - offsets[run_start])
            if duration >= min_freeze_us:
                result.append((_ticks_to_us(offsets[run_start]), duration))
            run_start = None
    return result
