"""Lip-sync (audio/video capture-time offset) from RTCP sender reports (MK-103)."""
from dataclasses import dataclass
from fractions import Fraction
from typing import Optional

from .errors import (
    InvalidClockRateError,
    InvalidRtpValueError,
    InvalidTimeValueError,
    MissingSenderReportError,
    UnsupportedCodecError,
)
from .rtp import OPUS_CLOCK_RATE, PCMU_CLOCK_RATE, VIDEO_CLOCK_RATE, ts_delta

# RTP clock rates are fixed by the payload-format specs, independent of the
# sample rate reported by signalling:
#   Opus: always 48 kHz, even for narrow/wideband (RFC 7587 §4.1)
#   video (VP8 RFC 7741, VP9, H.264 RFC 6184, AV1): 90 kHz
#   G.711 PCMU/PCMA: 8 kHz; G.722: 8 kHz despite 16 kHz sampling (RFC 3551 §4.5.2)
_FIXED_CLOCK_RATES = {
    "opus": OPUS_CLOCK_RATE,
    "vp8": VIDEO_CLOCK_RATE,
    "vp9": VIDEO_CLOCK_RATE,
    "h264": VIDEO_CLOCK_RATE,
    "av1": VIDEO_CLOCK_RATE,
    "pcmu": PCMU_CLOCK_RATE,
    "pcma": PCMU_CLOCK_RATE,
    "g722": 8_000,
}


@dataclass(frozen=True)
class SenderReport:
    ntp_us: int  # wall-clock time of the report, µs
    rtp_ts: int  # RTP timestamp carried in the same report


@dataclass(frozen=True)
class StreamState:
    codec: str
    sample_rate_hz: int  # as given by signalling JSON
    sr: Optional[SenderReport]
    rtp_ts: int  # timestamp of the packet being rendered now


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _check_rtp_ts(v, what: str) -> None:
    if not _is_int(v) or not 0 <= v < 1 << 32:
        raise InvalidRtpValueError(f"{what} must be an int in [0, 2^32), got {v!r}")


def clock_rate_for(codec, sample_rate_hz) -> int:
    """RTP clock rate (Hz) for a stream described by our signalling JSON.

    The signalled sample rate is validated but does not affect the result:
    every supported codec has a clock rate fixed by its RTP payload spec.
    """
    if not _is_int(sample_rate_hz) or sample_rate_hz <= 0:
        raise InvalidClockRateError(f"sample_rate_hz must be a positive int, got {sample_rate_hz!r}")
    if not isinstance(codec, str):
        raise UnsupportedCodecError(f"codec must be a str, got {codec!r}")
    try:
        return _FIXED_CLOCK_RATES[codec.strip().lower()]
    except KeyError:
        raise UnsupportedCodecError(f"unknown codec {codec!r}") from None


def _capture_time_us(stream: StreamState, kind: str) -> Fraction:
    """Exact capture wall-clock time (µs) of the stream's current packet."""
    if not isinstance(stream, StreamState):
        raise InvalidTimeValueError(f"{kind} must be a StreamState, got {type(stream).__name__}")
    sr = stream.sr
    if sr is None:
        raise MissingSenderReportError(f"{kind} stream has no sender report yet; cannot sync")
    if not _is_int(sr.ntp_us):
        raise InvalidTimeValueError(f"{kind} sr.ntp_us must be int µs, got {sr.ntp_us!r}")
    _check_rtp_ts(sr.rtp_ts, f"{kind} sr.rtp_ts")
    _check_rtp_ts(stream.rtp_ts, f"{kind} rtp_ts")
    rate = clock_rate_for(stream.codec, stream.sample_rate_hz)
    # ts_delta handles wrap-around; packet may precede the SR (negative delta).
    return sr.ntp_us + Fraction(ts_delta(sr.rtp_ts, stream.rtp_ts) * 1_000_000, rate)


def _round_half_away(x: Fraction) -> int:
    n, d = abs(x.numerator), x.denominator
    q = (2 * n + d) // (2 * d)
    return q if x >= 0 else -q


def av_offset_us(audio: StreamState, video: StreamState) -> int:
    """Capture-time difference audio - video (int µs) of the packets rendered together.

    Positive means audio is ahead. Computed exactly and rounded once
    (half away from zero). Raises MissingSenderReportError if either stream
    has no sender report yet.
    """
    a = _capture_time_us(audio, "audio")
    v = _capture_time_us(video, "video")
    return _round_half_away(a - v)
