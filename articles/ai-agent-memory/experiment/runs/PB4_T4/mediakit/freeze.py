"""Frozen-video detection on decoded luma planes (MK-104).

Stdlib only. Per-pixel |a - b| is computed with big-int SWAR arithmetic
(16-bit lanes), which runs at C speed instead of a per-byte Python loop.
"""
from .errors import InvalidFrameError
from .rtp import VIDEO_CLOCK_RATE, ts_delta

__all__ = ["detect_freezes"]


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _ticks_to_us(ticks, clock_rate):
    """Exact integer ticks -> µs, rounded half away from zero."""
    q, r = divmod(abs(ticks) * 1_000_000, clock_rate)
    if 2 * r >= clock_rate:
        q += 1
    return q if ticks >= 0 else -q


class _Lanes:
    """Pre-computed masks for planes of n bytes widened to 16-bit lanes."""

    def __init__(self, n):
        self.n = n
        self.high = int.from_bytes(b"\x00\x01" * n, "little")   # 0x0100 per lane
        self.low = int.from_bytes(b"\xff\x00" * n, "little")    # 0x00FF per lane
        self.one = int.from_bytes(b"\x01\x00" * n, "little")    # 0x0001 per lane
        self.bits = [self.one << k for k in range(8)]           # bit k per lane

    def widen(self, plane):
        buf = bytearray(2 * self.n)
        buf[0::2] = plane
        return int.from_bytes(buf, "little")

    def sad(self, xa, xb):
        """Sum of |a_i - b_i| over all lanes of two widened planes."""
        d = (xa | self.high) - xb              # a - b + 256 per lane, no borrows
        neg = ((d >> 8) & self.one) ^ self.one  # 1 where a < b
        low = d & self.low                     # (a - b) mod 256
        absd = (low ^ (neg * 0xFF)) + neg      # |a - b|, always <= 255
        # Sum lanes per bit plane: popcount runs in C, unlike sum(bytes).
        return sum((absd & m).bit_count() << k for k, m in enumerate(self.bits))


def detect_freezes(frames, min_freeze_us=None, clock_rate=VIDEO_CLOCK_RATE):
    """Return [(start_us, duration_us), ...] for each frozen run.

    ``frames``: list of ``(rtp_ts, y_plane)`` in order. Two consecutive frames
    are the same when the mean absolute luma difference is <= 1.0. A freeze
    is a maximal run i..j (j > i) of same frames; it is reported when
    duration (time j - time i) >= ``min_freeze_us`` (default
    ``config.FREEZE_MIN_US``). ``start_us`` is relative to the first frame.
    """
    from . import config

    if min_freeze_us is None:
        min_freeze_us = config.FREEZE_MIN_US
    if not _is_int(min_freeze_us) or min_freeze_us < 0:
        raise InvalidFrameError(f"bad min_freeze_us {min_freeze_us!r}")
    if not _is_int(clock_rate) or clock_rate <= 0:
        raise InvalidFrameError(f"bad clock_rate {clock_rate!r}")
    if not isinstance(frames, (list, tuple)) or not frames:
        raise InvalidFrameError("need at least one frame")

    # Validate everything and unwrap timestamps up front.
    times = []  # ticks relative to first frame
    planes = []
    size = None
    t = 0
    prev_ts = None
    for k, fr in enumerate(frames):
        if not isinstance(fr, tuple) or len(fr) != 2:
            raise InvalidFrameError(f"frame {k} is not (rtp_ts, y_plane)")
        ts, plane = fr
        if not _is_int(ts) or not 0 <= ts < 1 << 32:
            raise InvalidFrameError(f"frame {k}: bad rtp_ts {ts!r}")
        if not isinstance(plane, (bytes, bytearray)):
            raise InvalidFrameError(f"frame {k}: y_plane must be bytes")
        if size is None:
            size = len(plane)
            if size == 0:
                raise InvalidFrameError("empty y_plane")
        elif len(plane) != size:
            raise InvalidFrameError(
                f"frame {k}: plane size {len(plane)} != {size}")
        if prev_ts is not None:
            d = ts_delta(prev_ts, ts)
            if d < 0:
                raise InvalidFrameError(f"frame {k}: rtp_ts goes backwards")
            t += d
        times.append(t)
        planes.append(plane)
        prev_ts = ts

    lanes = _Lanes(size)
    freezes = []
    run_start = None
    prev_plane = planes[0]
    prev_wide = None

    def close(i, j):
        dur = _ticks_to_us(times[j] - times[i], clock_rate)
        if dur >= min_freeze_us:
            freezes.append((_ticks_to_us(times[i], clock_rate), dur))

    for k in range(1, len(planes)):
        cur = planes[k]
        if cur == prev_plane:
            same = True
            cur_wide = prev_wide  # identical content, reuse if available
        else:
            if prev_wide is None:
                prev_wide = lanes.widen(prev_plane)
            cur_wide = lanes.widen(cur)
            same = lanes.sad(prev_wide, cur_wide) <= size  # mean <= 1.0
        if same:
            if run_start is None:
                run_start = k - 1
        elif run_start is not None:
            close(run_start, k - 1)
            run_start = None
        prev_plane, prev_wide = cur, cur_wide
    if run_start is not None:
        close(run_start, len(planes) - 1)
    return freezes
