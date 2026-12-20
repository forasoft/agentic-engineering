"""Lip-sync (audio/video offset) from RTCP sender reports (MK-103).

A sender report maps an RTP timestamp to the sender's wall clock (NTP).
The capture time of any packet of the same stream is
``sr.ntp_us + (rtp_ts - sr.rtp_ts) / clock_rate``.
"""
from dataclasses import dataclass
from fractions import Fraction
from typing import Optional

from .errors import (
    InvalidClockRateError,
    InvalidRtpValueError,
    InvalidTimeValueError,
    MissingSenderReportError,
    UnknownCodecError,
)
from .rtp import OPUS_CLOCK_RATE, PCMU_CLOCK_RATE, VIDEO_CLOCK_RATE, ts_delta

# RTP clock rates fixed by the payload-format RFCs, independent of the
# signalled sample rate.
#  - Opus: always 48 kHz, whatever the actual/encoded bandwidth (RFC 7587 §4.1).
#  - Video: 90 kHz (RFC 7741 VP8, RFC 6184 H.264, VP9/AV1 drafts/specs).
#  - G.711: 8 kHz (RFC 3551 §4.5.14).
_FIXED_CLOCK_RATES = {
    "opus": OPUS_CLOCK_RATE,
    "vp8": VIDEO_CLOCK_RATE,
    "vp9": VIDEO_CLOCK_RATE,
    "h264": VIDEO_CLOCK_RATE,
    "av1": VIDEO_CLOCK_RATE,
    "pcmu": PCMU_CLOCK_RATE,
    "pcma": PCMU_CLOCK_RATE,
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


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _check_rtp_ts(v, what: str) -> None:
    if not _is_int(v) or not 0 <= v < 1 << 32:
        raise InvalidRtpValueError(f"{what} must be an int in [0, 2^32), got {v!r}")


def clock_rate_for(codec: str, sample_rate_hz: int) -> int:
    """RTP clock rate for a stream described by our signalling JSON.

    ``sample_rate_hz`` is validated but does not change the result: every
    supported codec has an RTP clock fixed by its payload-format RFC.
    """
    if not isinstance(codec, str):
        raise UnknownCodecError(f"codec must be a str, got {codec!r}")
    if not _is_int(sample_rate_hz) or sample_rate_hz <= 0:
        raise InvalidClockRateError(
            f"sample_rate_hz must be a positive int, got {sample_rate_hz!r}")
    try:
        return _FIXED_CLOCK_RATES[codec.strip().lower()]
    except KeyError:
        raise UnknownCodecError(f"unknown codec {codec!r}") from None


def _capture_time_us(stream: StreamState, name: str) -> Fraction:
    sr = stream.sr
    if sr is None:
        raise MissingSenderReportError(f"{name} stream has no sender report yet")
    if not _is_int(sr.ntp_us):
        raise InvalidTimeValueError(
            f"{name} sr.ntp_us must be int µs, got {sr.ntp_us!r}")
    _check_rtp_ts(sr.rtp_ts, f"{name} sr.rtp_ts")
    _check_rtp_ts(stream.rtp_ts, f"{name} rtp_ts")
    rate = clock_rate_for(stream.codec, stream.sample_rate_hz)
    # ts_delta handles wrap-around; exact maths, rounded once by the caller.
    return sr.ntp_us + Fraction(ts_delta(sr.rtp_ts, stream.rtp_ts) * 1_000_000, rate)


def _round_half_away(x: Fraction) -> int:
    n = (abs(x.numerator) * 2 + x.denominator) // (2 * x.denominator)
    return n if x >= 0 else -n


def av_offset_us(audio: StreamState, video: StreamState) -> int:
    """Capture-time difference (audio minus video), int µs, of the two packets
    rendered together. Positive means audio is ahead of video.

    Raises MissingSenderReportError if either stream has no sender report.
    """
    return _round_half_away(
        _capture_time_us(audio, "audio") - _capture_time_us(video, "video"))
