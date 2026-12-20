"""Frozen-video detection on decoded luma planes (MK-104)."""
from . import config
from .errors import (FrameOrderError, InvalidFrameError, InvalidRtpValueError,
                     InvalidTimeValueError, NoFramesError)
from .rtp import VIDEO_CLOCK_RATE, ts_delta

try:  # optional accelerator; pure-stdlib fallback below gives identical results
    import numpy as _np
except ImportError:  # pragma: no cover - exercised via monkeypatch in tests
    _np = None

_CHUNK = 256  # frames per numpy batch (~15 MB of luma at 320x180)


def _ticks_to_us(ticks):
    """Exact int conversion, rounded half away from zero (unlike rtp.ts_to_us)."""
    q, r = divmod(abs(ticks) * 1_000_000, VIDEO_CLOCK_RATE)
    if 2 * r >= VIDEO_CLOCK_RATE:
        q += 1
    return q if ticks >= 0 else -q


def _same_flags_stdlib(planes):
    n = len(planes[0])
    out = []
    for a, b in zip(planes, planes[1:]):
        if a == b:
            out.append(True)
        else:
            out.append(sum(abs(x - y) for x, y in zip(a, b)) <= n)
    return out


def _same_flags_numpy(planes):
    n = len(planes[0])
    out = []
    prev = _np.frombuffer(planes[0], dtype=_np.uint8)
    for start in range(1, len(planes), _CHUNK):
        chunk = planes[start:start + _CHUNK]
        cur = _np.frombuffer(b"".join(chunk), dtype=_np.uint8).reshape(len(chunk), n)
        stacked = _np.vstack((prev[None, :], cur)).astype(_np.int16)
        sad = _np.abs(_np.diff(stacked, axis=0)).sum(axis=1, dtype=_np.int64)
        out.extend((sad <= n).tolist())
        prev = cur[-1]
    return out


def _validate(frames, min_freeze_us):
    if min_freeze_us is None:
        min_freeze_us = config.FREEZE_MIN_US
    if isinstance(min_freeze_us, bool) or not isinstance(min_freeze_us, int) or min_freeze_us < 0:
        raise InvalidTimeValueError(f"min_freeze_us must be a non-negative int, got {min_freeze_us!r}")
    try:
        frames = list(frames)
    except TypeError:
        raise InvalidFrameError("frames must be a list of (rtp_ts, y_plane)") from None
    if not frames:
        raise NoFramesError("no frames")
    ts_list, planes = [], []
    size = None
    for i, fr in enumerate(frames):
        if not isinstance(fr, tuple) or len(fr) != 2:
            raise InvalidFrameError(f"frame {i} is not a (rtp_ts, y_plane) tuple")
        ts, plane = fr
        if isinstance(ts, bool) or not isinstance(ts, int) or not 0 <= ts < 2**32:
            raise InvalidRtpValueError(f"frame {i}: bad rtp_ts {ts!r}")
        if not isinstance(plane, (bytes, bytearray)):
            raise InvalidFrameError(f"frame {i}: y_plane must be bytes")
        if size is None:
            size = len(plane)
            if size == 0:
                raise InvalidFrameError("empty y_plane")
        elif len(plane) != size:
            raise InvalidFrameError(f"frame {i}: y_plane is {len(plane)} bytes, expected {size}")
        ts_list.append(ts)
        planes.append(bytes(plane))
    return ts_list, planes, min_freeze_us


def detect_freezes(frames, min_freeze_us=None):
    """Return ``[(start_us, duration_us), ...]`` for each freeze lasting >= min_freeze_us.

    ``frames`` is an ordered list of ``(rtp_ts, y_plane)`` for one video track
    (90 kHz clock; wraparound handled). Two consecutive frames are the same when
    the mean absolute luma difference is <= 1.0. ``start_us`` is relative to the
    first frame. Default minimum is ``config.FREEZE_MIN_US`` read at call time.
    """
    ts_list, planes, min_us = _validate(frames, min_freeze_us)

    # Unwrapped timeline in ticks relative to frame 0.
    t = [0]
    for prev, cur in zip(ts_list, ts_list[1:]):
        d = ts_delta(prev, cur)
        if d < 0:
            raise FrameOrderError(f"rtp_ts goes backwards ({prev} -> {cur})")
        t.append(t[-1] + d)

    same = (_same_flags_numpy if _np is not None else _same_flags_stdlib)(planes)

    result = []
    i = 0
    n = len(planes)
    while i < n - 1:
        if not same[i]:
            i += 1
            continue
        j = i + 1
        while j < n - 1 and same[j]:
            j += 1
        start_us = _ticks_to_us(t[i])
        duration_us = _ticks_to_us(t[j]) - start_us
        if duration_us >= min_us:
            result.append((start_us, duration_us))
        i = j
    return result
