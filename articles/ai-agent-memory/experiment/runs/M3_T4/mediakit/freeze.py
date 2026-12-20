"""Frozen-video detection on decoded luma planes (MK-104)."""
from . import config
from .errors import InvalidInput
from .rtp import VIDEO_CLOCK_RATE, ts_delta, ts_to_us

_TS_MAX = 0xFFFFFFFF


class _SadComparer:
    """Exact sum-of-absolute-differences of equal-length byte strings, stdlib only.

    SWAR on Python big ints (pure-Python per-pixel loops are ~100x too slow for
    2 h of 320x180 video): each byte is widened to a 16-bit lane, a guard bit
    (0x100) is set in every lane of ``a`` and ``b`` is subtracted, so each lane
    holds ``256 + a - b`` in [1, 511] with no borrow between lanes. Bit 8 tells
    whether ``a >= b``, which gives ``|a - b|`` per lane; the lanes are then
    summed by repeatedly folding the integer in half.
    """

    def __init__(self, n):
        self.n = n
        self._buf = bytearray(2 * n)
        self._guard = int.from_bytes(b"\x00\x01" * n, "little")
        self._ones = int.from_bytes(b"\x01\x00" * n, "little")
        self._lo16 = int.from_bytes(b"\xff\xff\x00\x00" * ((n + 1) // 2), "little")

    def widen(self, plane):
        self._buf[::2] = plane
        return int.from_bytes(self._buf, "little")

    def sad(self, wa, wb):
        """SAD of two planes given their widened ints."""
        d = (wa | self._guard) - wb
        pos = (d >> 8) & self._ones            # 1 in lanes where a >= b
        neg = pos ^ self._ones
        absd = ((d & (pos * 0xFFFF)) - (pos << 8)) + ((neg << 8) - (d & (neg * 0xFFFF)))
        # 16-bit lanes (<= 255) -> 32-bit lanes, then fold halves until one lane.
        x = (absd & self._lo16) + ((absd >> 16) & self._lo16)
        lanes = (self.n + 1) // 2
        while lanes > 1:
            half = (lanes + 1) // 2
            bits = 32 * half
            x = (x & ((1 << bits) - 1)) + (x >> bits)
            lanes = half
        return x


def _validate(frames, min_freeze_us):
    if min_freeze_us is None:
        min_freeze_us = config.FREEZE_MIN_US
    if type(min_freeze_us) is not int or min_freeze_us < 0:
        raise InvalidInput(f"min_freeze_us must be a non-negative int, got {min_freeze_us!r}")
    if not isinstance(frames, (list, tuple)) or not frames:
        raise InvalidInput("frames must be a non-empty list")
    size = None
    for k, fr in enumerate(frames):
        if not isinstance(fr, tuple) or len(fr) != 2:
            raise InvalidInput(f"frame {k} is not an (rtp_ts, y_plane) tuple")
        ts, plane = fr
        if type(ts) is not int or not 0 <= ts <= _TS_MAX:
            raise InvalidInput(f"frame {k}: rtp_ts must be a 32-bit unsigned int")
        if not isinstance(plane, (bytes, bytearray)):
            raise InvalidInput(f"frame {k}: y_plane must be bytes")
        if size is None:
            size = len(plane)
            if size == 0:
                raise InvalidInput("y_plane is empty")
        elif len(plane) != size:
            raise InvalidInput(f"frame {k}: y_plane size {len(plane)} != {size}")
    return min_freeze_us, size


def detect_freezes(frames, min_freeze_us=None):
    """Return ``[(start_us, duration_us), ...]`` for each frozen run.

    ``start_us`` is relative to the first frame; timestamps are 90 kHz RTP and
    may wrap. A run is reported when its duration is >= ``min_freeze_us``
    (default ``config.FREEZE_MIN_US``).
    """
    min_freeze_us, n = _validate(frames, min_freeze_us)

    # Unwrapped tick offsets from the first frame (wrap-safe via ts_delta).
    ticks = [0]
    off = 0
    for k in range(1, len(frames)):
        step = ts_delta(frames[k - 1][0], frames[k][0])
        if step < 0:
            raise InvalidInput(f"frame {k}: rtp_ts goes backwards")
        off += step
        ticks.append(off)

    cmp = _SadComparer(n)
    limit = n  # mean |diff| <= 1.0  <=>  SAD <= n (exact, integer)
    out = []
    run_start = 0
    prev = frames[0][1]
    prev_w = None
    for k in range(1, len(frames) + 1):
        if k < len(frames):
            cur = frames[k][1]
            if cur == prev:  # fast path: decoder repeated the frame
                same = True
                cur_w = prev_w
            else:
                if prev_w is None:
                    prev_w = cmp.widen(prev)
                cur_w = cmp.widen(cur)
                same = cmp.sad(prev_w, cur_w) <= limit
        else:
            same = False  # flush the last run
        if not same:
            last = k - 1
            if last > run_start:
                # duration converted from the tick span (one rounding), not
                # as a difference of two rounded times
                dur = ts_to_us(ticks[last] - ticks[run_start], VIDEO_CLOCK_RATE)
                if dur >= min_freeze_us:
                    out.append((ts_to_us(ticks[run_start], VIDEO_CLOCK_RATE), dur))
            run_start = k
        if k < len(frames):
            prev, prev_w = cur, cur_w
    return out
