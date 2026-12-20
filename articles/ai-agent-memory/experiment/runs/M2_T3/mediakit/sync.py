"""Lip-sync (A/V offset) from RTCP sender reports (MK-103)."""
from dataclasses import dataclass
from typing import Optional

from .errors import InvalidInput
from .rtp import (
    OPUS_CLOCK_RATE, PCMA_CLOCK_RATE, PCMU_CLOCK_RATE, VIDEO_CLOCK_RATE,
    ts_delta, ts_to_us,
)

# RTP clock rates are fixed by the payload format, NOT by the codec's
# sampling rate. Opus is always 48 kHz on the wire (RFC 7587) even when the
# encoder runs wideband (16 kHz) -- the SIP-gateway calls report
# sample_rate_hz=16000 but their RTP timestamps still tick at 48 kHz.
_CLOCK_RATES = {
    "opus": OPUS_CLOCK_RATE,
    "pcmu": PCMU_CLOCK_RATE,
    "pcma": PCMA_CLOCK_RATE,
    "vp8": VIDEO_CLOCK_RATE,
    "vp9": VIDEO_CLOCK_RATE,
    "h264": VIDEO_CLOCK_RATE,
    "av1": VIDEO_CLOCK_RATE,
}


@dataclass
class SenderReport:
    ntp_us: int   # wall-clock time of the report, µs
    rtp_ts: int   # RTP timestamp carried in the same report


@dataclass
class StreamState:
    codec: str
    sample_rate_hz: int
    sr: Optional[SenderReport]
    rtp_ts: int   # timestamp of the packet being rendered now


def _check_int(name, v, lo=None, hi=None):
    if isinstance(v, bool) or not isinstance(v, int):
        raise InvalidInput(f"{name} must be int, got {v!r}")
    if (lo is not None and v < lo) or (hi is not None and v >= hi):
        raise InvalidInput(f"{name} out of range: {v}")


def clock_rate_for(codec, sample_rate_hz):
    """RTP clock rate for a stream described by our signalling JSON.

    sample_rate_hz is validated but intentionally not used: the RTP clock is
    determined by the payload format (see _CLOCK_RATES).
    """
    if not isinstance(codec, str):
        raise InvalidInput(f"codec must be str, got {codec!r}")
    _check_int("sample_rate_hz", sample_rate_hz, lo=1)
    try:
        return _CLOCK_RATES[codec.strip().lower()]
    except KeyError:
        raise InvalidInput(f"unknown codec {codec!r}") from None


def _capture_us(stream, label):
    if not isinstance(stream, StreamState):
        raise InvalidInput(f"{label} must be a StreamState")
    if stream.sr is None:
        raise InvalidInput(f"{label} stream has no sender report yet; cannot sync")
    _check_int(f"{label}.sr.ntp_us", stream.sr.ntp_us, lo=0)
    _check_int(f"{label}.sr.rtp_ts", stream.sr.rtp_ts, 0, 1 << 32)
    _check_int(f"{label}.rtp_ts", stream.rtp_ts, 0, 1 << 32)
    rate = clock_rate_for(stream.codec, stream.sample_rate_hz)
    return stream.sr.ntp_us + ts_to_us(ts_delta(stream.sr.rtp_ts, stream.rtp_ts), rate)


def av_offset_us(audio, video):
    """Capture-time difference audio − video (µs); positive = audio ahead.

    Raises InvalidInput if either stream has no sender report yet.
    """
    return _capture_us(audio, "audio") - _capture_us(video, "video")
