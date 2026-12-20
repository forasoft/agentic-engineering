"""Frozen-video detection on decoded luma planes (MK-104).

Stdlib only. The per-frame mean-absolute-difference test is the hot loop
(2 h @ 30 fps = 216 000 comparisons of 57 600 bytes), so the sum of absolute
differences is computed with big-int SIMD-within-a-register arithmetic
instead of a per-byte Python loop (~4x faster), with cheap exits first.
"""
from . import config
from .errors import FrameOrderError, InvalidFrameError, InvalidTimeValueError
from .rtp import VIDEO_CLOCK_RATE, ts_delta, ts_to_us

_LANE = 4  # bytes per lane in the packed big-int representation
# Lane sums must stay below 2**32 (255 * n); larger planes use the plain path.
_MAX_PACKED_PIXELS = 1 << 24


class _Packer:
    """Packs equal-sized planes into ints with one pixel per 32-bit lane."""

    def __init__(self, n):
        self.n = n
        self.nbytes = n * _LANE
        one = int.from_bytes(b"\x01\x00\x00\x00" * n, "little")
        self.bit8 = one << 8          # 0x100 in every lane
        self.ones = one               # 0x001 in every lane
        self.low8 = one * 0xFF        # 0x0FF in every lane

    def pack(self, plane):
        buf = bytearray(self.nbytes)
        buf[::_LANE] = plane
        return int.from_bytes(buf, "little")

    def sad(self, a, b):
        """Sum of |a_k - b_k| over all lanes of two packed planes."""
        d = (a | self.bit8) - b          # lane = 256 + a - b, in [1, 511]
        sel = ((d >> 8) & self.ones) * 0xFF   # 0xFF where a >= b
        d2 = (b | self.bit8) - a         # lane = 256 + b - a
        r = (d & sel) | (d2 & self.low8 & ~sel)
        lanes, bits = self.n, 8 * _LANE
        while lanes > 1:                 # fold halves together: log2(n) steps
            keep = lanes - lanes // 2
            r = (r & ((1 << (bits * keep)) - 1)) + (r >> (bits * keep))
            lanes = keep
        return r


def _plain_sad(a, b):
    return sum(abs(x - y) for x, y in zip(a, b))


def _validate_frames(frames):
    if not isinstance(frames, (list, tuple)) or not frames:
        raise InvalidFrameError("frames must be a non-empty list of (rtp_ts, y_plane)")
    size = None
    for idx, fr in enumerate(frames):
        if not isinstance(fr, tuple) or len(fr) != 2:
            raise InvalidFrameError(f"frame {idx} is not an (rtp_ts, y_plane) tuple")
        ts, plane = fr
        if isinstance(ts, bool) or not isinstance(ts, int) or not 0 <= ts < 1 << 32:
            raise InvalidFrameError(f"frame {idx}: rtp_ts must be an int in [0, 2^32)")
        if not isinstance(plane, (bytes, bytearray)):
            raise InvalidFrameError(f"frame {idx}: y_plane must be bytes")
        if size is None:
            size = len(plane)
            if size == 0:
                raise InvalidFrameError("frame 0: y_plane is empty")
        elif len(plane) != size:
            raise InvalidFrameError(
                f"frame {idx}: y_plane has {len(plane)} bytes, expected {size}")
    return size


def detect_freezes(frames, min_freeze_us=None):
    """Return [(start_us, duration_us), ...] for frozen runs of video.

    Consecutive frames are "the same" when the mean absolute difference of
    their luma bytes is <= 1.0 (checked exactly as SAD <= n, integer math).
    A freeze is a maximal run i..j (j > i) of same-as-predecessor frames;
    it is reported when t_j - t_i >= min_freeze_us (inclusive). Times are
    90 kHz RTP ticks converted to int microseconds; start is relative to
    the first frame of the list. min_freeze_us defaults to
    config.FREEZE_MIN_US, read at call time.
    """
    if min_freeze_us is None:
        min_freeze_us = config.FREEZE_MIN_US
    if (isinstance(min_freeze_us, bool) or not isinstance(min_freeze_us, int)
            or min_freeze_us < 0):
        raise InvalidTimeValueError("min_freeze_us must be a non-negative int")
    n = _validate_frames(frames)

    # Elapsed 90 kHz ticks since the first frame, wrap-safe via ts_delta.
    elapsed = [0] * len(frames)
    for k in range(1, len(frames)):
        step = ts_delta(frames[k - 1][0], frames[k][0])
        if step < 0:
            raise FrameOrderError(f"frame {k}: rtp_ts goes backwards by {-step} ticks")
        elapsed[k] = elapsed[k - 1] + step

    packer = _Packer(n) if n < _MAX_PACKED_PIXELS else None
    sums = [None] * len(frames)
    packed_prev = None  # (index, packed int) cache so each frame is packed once

    def same(k):
        nonlocal packed_prev
        a, b = frames[k - 1][1], frames[k][1]
        if a == b:
            return True
        for idx in (k - 1, k):
            if sums[idx] is None:
                sums[idx] = sum(frames[idx][1])
        if abs(sums[k - 1] - sums[k]) > n:   # |sum a - sum b| <= SAD
            return False
        if packer is None:
            return _plain_sad(a, b) <= n
        pa = packed_prev[1] if packed_prev and packed_prev[0] == k - 1 else packer.pack(a)
        pb = packer.pack(b)
        packed_prev = (k, pb)
        return packer.sad(pa, pb) <= n

    out = []
    start = None
    for k in range(1, len(frames) + 1):
        if k < len(frames) and same(k):
            if start is None:
                start = k - 1
            continue
        if start is not None:
            dur_ticks = elapsed[k - 1] - elapsed[start]
            dur_us = ts_to_us(dur_ticks, VIDEO_CLOCK_RATE)
            if dur_us >= min_freeze_us:
                out.append((ts_to_us(elapsed[start], VIDEO_CLOCK_RATE), dur_us))
            start = None
    return out
