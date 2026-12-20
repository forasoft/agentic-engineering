"""Lip-sync offset from RTCP sender reports (MK-103)."""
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

# Codecs whose RTP clock is fixed by their RTP payload spec, independent of the
# sample rate in our signalling JSON. Opus is ALWAYS 48 kHz (RFC 7587 sec. 4.1),
# even for narrowband/wideband streams such as the SIP gateway's 16 kHz Opus.
_FIXED_CLOCK = {
    "opus": OPUS_CLOCK_RATE,
    "vp8": VIDEO_CLOCK_RATE,
    "vp9": VIDEO_CLOCK_RATE,
    "h264": VIDEO_CLOCK_RATE,
    "h265": VIDEO_CLOCK_RATE,
    "av1": VIDEO_CLOCK_RATE,
    "pcmu": PCMU_CLOCK_RATE,
    "pcma": PCMU_CLOCK_RATE,
    "g722": 8_000,  # RFC 3551: G.722 RTP clock is 8 kHz although it samples at 16 kHz
}


@dataclass
class SenderReport:
    ntp_us: int
    rtp_ts: int


@dataclass
class StreamState:
    codec: str
    sample_rate_hz: int
    sr: Optional[SenderReport]
    rtp_ts: int


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _check_rtp_ts(v, what):
    if not _is_int(v) or not 0 <= v < 2**32:
        raise InvalidRtpValueError(f"{what} must be int in [0, 2^32), got {v!r}")


def clock_rate_for(codec, sample_rate_hz):
    """RTP clock rate (Hz) for a stream described by our signalling JSON."""
    if not _is_int(sample_rate_hz) or sample_rate_hz <= 0:
        raise InvalidClockRateError(f"sample_rate_hz must be a positive int, got {sample_rate_hz!r}")
    if not isinstance(codec, str):
        raise UnsupportedCodecError(f"codec must be a str, got {codec!r}")
    rate = _FIXED_CLOCK.get(codec.strip().lower())
    if rate is None:
        raise UnsupportedCodecError(f"unknown codec {codec!r}")
    return rate


def _capture_time_us(stream, name):
    """Exact capture wall-clock time (µs, Fraction) of the stream's current packet."""
    if not isinstance(stream, StreamState):
        raise InvalidTimeValueError(f"{name} must be a StreamState, got {type(stream).__name__}")
    sr = stream.sr
    if sr is None:
        raise MissingSenderReportError(f"{name} stream has no sender report yet")
    if not isinstance(sr, SenderReport):
        raise InvalidTimeValueError(f"{name}.sr must be a SenderReport or None")
    if not _is_int(sr.ntp_us) or sr.ntp_us < 0:
        raise InvalidTimeValueError(f"{name}.sr.ntp_us must be a non-negative int, got {sr.ntp_us!r}")
    _check_rtp_ts(sr.rtp_ts, f"{name}.sr.rtp_ts")
    _check_rtp_ts(stream.rtp_ts, f"{name}.rtp_ts")
    clock = clock_rate_for(stream.codec, stream.sample_rate_hz)
    # ts_delta handles wrap and the packet being older than the SR.
    return sr.ntp_us + Fraction(ts_delta(sr.rtp_ts, stream.rtp_ts) * 1_000_000, clock)


def _round_half_away(x: Fraction) -> int:
    q = abs(x.numerator) * 2 + x.denominator
    r = q // (2 * x.denominator)
    return r if x >= 0 else -r


def av_offset_us(audio, video):
    """Capture-time difference audio - video (int µs); positive = audio ahead.

    Computed exactly and rounded once (half away from zero).
    Raises MissingSenderReportError if either stream has no sender report.
    """
    return _round_half_away(_capture_time_us(audio, "audio") - _capture_time_us(video, "video"))
