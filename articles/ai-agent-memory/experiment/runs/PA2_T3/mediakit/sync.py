"""Lip-sync (A/V offset) from RTCP sender reports (MK-103)."""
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

# RTP clock rate per codec. Opus is always 48 kHz on the wire (RFC 7587 §4.1),
# whatever audio bandwidth / sample rate the signalling reports.
# G.722 uses 8 kHz despite sampling at 16 kHz (RFC 3551 §4.5.2 quirk).
_CLOCK_RATES = {
    "opus": OPUS_CLOCK_RATE,
    "pcmu": PCMU_CLOCK_RATE,
    "pcma": PCMU_CLOCK_RATE,
    "g722": 8_000,
    "vp8": VIDEO_CLOCK_RATE,
    "vp9": VIDEO_CLOCK_RATE,
    "h264": VIDEO_CLOCK_RATE,
    "h265": VIDEO_CLOCK_RATE,
    "av1": VIDEO_CLOCK_RATE,
}


@dataclass(frozen=True)
class SenderReport:
    ntp_us: int  # wall-clock time of the report, µs
    rtp_ts: int  # RTP timestamp carried in the same report


@dataclass(frozen=True)
class StreamState:
    codec: str
    sample_rate_hz: int  # as given by the signalling JSON
    sr: Optional[SenderReport]
    rtp_ts: int  # timestamp of the packet being rendered now


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _check_rtp_ts(v, what: str) -> None:
    if not _is_int(v) or not 0 <= v < 2**32:
        raise InvalidRtpValueError(f"{what} must be an int in [0, 2^32), got {v!r}")


def clock_rate_for(codec, sample_rate_hz) -> int:
    """RTP clock rate (Hz) of a stream described by our signalling JSON."""
    if not _is_int(sample_rate_hz) or sample_rate_hz <= 0:
        raise InvalidClockRateError(
            f"sample_rate_hz must be a positive int, got {sample_rate_hz!r}")
    if not isinstance(codec, str):
        raise UnsupportedCodecError(f"codec must be a string, got {codec!r}")
    try:
        return _CLOCK_RATES[codec.strip().lower()]
    except KeyError:
        raise UnsupportedCodecError(f"unsupported codec {codec!r}") from None


def _capture_time_us(stream: StreamState, role: str) -> Fraction:
    if not isinstance(stream, StreamState):
        raise InvalidTimeValueError(f"{role} must be a StreamState, got {stream!r}")
    sr = stream.sr
    if sr is None:
        raise MissingSenderReportError(f"{role} stream has no sender report yet")
    if not isinstance(sr, SenderReport):
        raise InvalidTimeValueError(f"{role}.sr must be a SenderReport, got {sr!r}")
    if not _is_int(sr.ntp_us) or sr.ntp_us < 0:
        raise InvalidTimeValueError(
            f"{role}.sr.ntp_us must be a non-negative int, got {sr.ntp_us!r}")
    _check_rtp_ts(sr.rtp_ts, f"{role}.sr.rtp_ts")
    _check_rtp_ts(stream.rtp_ts, f"{role}.rtp_ts")
    rate = clock_rate_for(stream.codec, stream.sample_rate_hz)
    ticks = ts_delta(sr.rtp_ts, stream.rtp_ts)  # wrap-safe, may be negative
    return sr.ntp_us + Fraction(ticks * 1_000_000, rate)


def _round_half_away(x: Fraction) -> int:
    n, d = abs(x.numerator), x.denominator
    q = (2 * n + d) // (2 * d)
    return q if x >= 0 else -q


def av_offset_us(audio: StreamState, video: StreamState) -> int:
    """Capture-time difference audio − video (µs) of the two packets rendered
    together. Positive means audio is ahead. Exact math, rounded once."""
    a = _capture_time_us(audio, "audio")
    v = _capture_time_us(video, "video")
    return _round_half_away(a - v)
