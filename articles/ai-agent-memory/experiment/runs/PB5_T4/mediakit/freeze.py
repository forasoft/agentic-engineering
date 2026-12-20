"""Frozen-video detection (MK-104).

Stdlib only. The per-frame mean-absolute-difference is computed with
big-integer SWAR arithmetic (each luma byte placed in its own wide lane of a
Python int), so the work happens in C rather than a per-byte Python loop.
"""
from . import config
from .errors import (FrameOrderError, InvalidFrameError, InvalidRtpValueError,
                     InvalidTimeValueError)
from .rtp import VIDEO_CLOCK_RATE, ts_delta

_US_PER_S = 1_000_000


class _Differ:
    """Exact sum(|a[k] - b[k]|) for equal-length byte strings of size n."""

    def __init__(self, n):
        self.n = n
        # Lane width k bytes: lanes hold a-b+256 (<512) and the lane sum
        # (<= 255*n) must stay below 2**(8k) - 1 so `x % (2**(8k)-1)` is the
        # exact sum of lanes (base-2**(8k) digit sum).
        k = 2
        while 256 * n >= (1 << (8 * k)) - 1:
            k += 1
        self.k = k
        self.mod = (1 << (8 * k)) - 1
        lane = lambda v: int.from_bytes(v.to_bytes(k, "big") * n, "big")
        self.h = lane(0x100)     # bit 8 in every lane
        self.low = lane(0xFF)    # low 8 bits of every lane

    def _widen(self, data):
        buf = bytearray(self.k * self.n)
        buf[self.k - 1::self.k] = data
        return int.from_bytes(buf, "big")

    def sad(self, a, b):
        if a == b:
            return 0
        return self.sad_wide(self._widen(a), self._widen(b))

    def sad_wide(self, wa, wb):
        """Same as sad() on pre-widened operands (see _widen)."""
        d = (wa + self.h) - wb  # lane = a-b+256 in [1, 511]
        s = d & self.h                                   # bit 8 set <=> a >= b
        low = d & self.low                               # a>=b: a-b ; a<b: 256-(b-a)
        ge = s - (s >> 8)                                # 0x0FF in lanes with a >= b
        lt = (self.h | self.low) ^ (s | ge)              # 0x1FF in lanes with a < b
        # |a-b| per lane: low where a >= b, 256 - low where a < b (no borrows)
        absd = (low & ge) | ((self.h - low) & lt)
        return absd % self.mod                           # exact sum of lanes


def _ticks_to_us(ticks):
    """Non-negative 90 kHz ticks -> int µs, rounded half away from zero."""
    q, r = divmod(ticks * _US_PER_S, VIDEO_CLOCK_RATE)
    return q + (1 if 2 * r >= VIDEO_CLOCK_RATE else 0)


def _check_frame(idx, frame, size):
    try:
        ts, plane = frame
    except (TypeError, ValueError):
        raise InvalidFrameError(f"frame {idx}: expected (rtp_ts, y_plane) tuple")
    if type(ts) is not int or not 0 <= ts < 1 << 32:
        raise InvalidRtpValueError(f"frame {idx}: bad rtp_ts {ts!r}")
    if not isinstance(plane, (bytes, bytearray)):
        raise InvalidFrameError(f"frame {idx}: y_plane must be bytes")
    if size is not None and len(plane) != size:
        raise InvalidFrameError(
            f"frame {idx}: y_plane size {len(plane)} != {size}")
    return ts, plane


def detect_freezes(frames, min_freeze_us=None):
    """Return [(start_us, duration_us), ...] for each frozen run of frames.

    `frames` is an ordered list of (rtp_ts, y_plane) for one video track
    (90 kHz RTP clock, wrap-safe). Consecutive frames are "the same" when the
    mean absolute difference of their luma bytes is <= 1.0. A freeze is a
    maximal run i..j (j > i) of same-as-predecessor frames; it is reported
    when its duration (ts_j - ts_i) is >= min_freeze_us (inclusive).
    start_us is measured from the first frame of the list.
    """
    if min_freeze_us is None:
        min_freeze_us = config.FREEZE_MIN_US
    if type(min_freeze_us) is not int or min_freeze_us < 0:
        raise InvalidTimeValueError(f"bad min_freeze_us {min_freeze_us!r}")
    if not isinstance(frames, (list, tuple)) or not frames:
        raise InvalidFrameError("need a non-empty list of frames")

    ts0, prev_plane = _check_frame(0, frames[0], None)
    n = len(prev_plane)
    if n == 0:
        raise InvalidFrameError("frame 0: empty y_plane")
    differ = _Differ(n)
    # Compare in ticks exactly: dur_ticks * 1e6 >= min_us * 90000.
    min_scaled = min_freeze_us * VIDEO_CLOCK_RATE

    out = []
    prev_ts = ts0
    t = 0                 # current frame time, unwrapped ticks since frame 0
    run_start = None      # tick time of frame i of the current run

    def close(end):
        if run_start is not None and (end - run_start) * _US_PER_S >= min_scaled:
            out.append((_ticks_to_us(run_start), _ticks_to_us(end - run_start)))

    prev_t = 0
    prev_wide = None      # widened prev_plane, computed lazily
    for idx in range(1, len(frames)):
        ts, plane = _check_frame(idx, frames[idx], n)
        d = ts_delta(prev_ts, ts)
        if d < 0:
            raise FrameOrderError(f"frame {idx}: rtp_ts goes backwards")
        t = prev_t + d
        if plane == prev_plane:
            same, wide = True, prev_wide
        else:
            if prev_wide is None:
                prev_wide = differ._widen(prev_plane)
            wide = differ._widen(plane)
            same = differ.sad_wide(prev_wide, wide) <= n   # mean <= 1.0, exact
        if same:
            if run_start is None:
                run_start = prev_t
        else:
            close(prev_t)
            run_start = None
        prev_ts, prev_plane, prev_t, prev_wide = ts, plane, t, wide
    close(prev_t)
    return out
