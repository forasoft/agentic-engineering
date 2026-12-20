"""Lip-sync offset between an audio and a video stream from RTCP sender reports."""
from dataclasses import dataclass
from fractions import Fraction
from typing import Optional

from .errors import (
    InvalidClockRateError,
    InvalidInput,
    InvalidRtpValueError,
    InvalidTimeValueError,
    MissingSenderReportError,
    UnsupportedCodecError,
)
from .rtp import OPUS_CLOCK_RATE, PCMU_CLOCK_RATE, VIDEO_CLOCK_RATE, ts_delta

# RTP clock rates by codec name (lower case). Opus is always 48 kHz on the
# wire regardless of the signalled/encoded sample rate (RFC 7587 §4.1).
# G.711 is 8 kHz (RFC 3551); video payload formats use 90 kHz.
_CLOCK_RATES = {
    "opus": OPUS_CLOCK_RATE,
    "pcmu": PCMU_CLOCK_RATE,
    "pcma": PCMU_CLOCK_RATE,
    "vp8": VIDEO_CLOCK_RATE,
    "vp9": VIDEO_CLOCK_RATE,
    "h264": VIDEO_CLOCK_RATE,
    "h265": VIDEO_CLOCK_RATE,
    "av1": VIDEO_CLOCK_RATE,
}


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _check_rtp_ts(v, what: str) -> None:
    if not _is_int(v) or not 0 <= v < 1 << 32:
        raise InvalidRtpValueError(f"{what} must be an int in [0, 2^32), got {v!r}")


@dataclass
class SenderReport:
    ntp_us: int
    rtp_ts: int

    def __post_init__(self):
        if not _is_int(self.ntp_us):
            raise InvalidTimeValueError(f"ntp_us must be int microseconds, got {self.ntp_us!r}")
        _check_rtp_ts(self.rtp_ts, "sender report rtp_ts")


@dataclass
class StreamState:
    codec: str
    sample_rate_hz: int
    sr: Optional[SenderReport]
    rtp_ts: int

    def __post_init__(self):
        clock_rate_for(self.codec, self.sample_rate_hz)
        if self.sr is not None and not isinstance(self.sr, SenderReport):
            raise InvalidInput(f"sr must be a SenderReport or None, got {self.sr!r}")
        _check_rtp_ts(self.rtp_ts, "rtp_ts")


def clock_rate_for(codec: str, sample_rate_hz: int) -> int:
    """RTP clock rate for a stream described by signalling JSON.

    ``sample_rate_hz`` is validated but does not change the result: every
    supported codec has a fixed RTP clock (Opus is 48 kHz even for
    narrowband/wideband configurations, RFC 7587).
    """
    if not isinstance(codec, str):
        raise UnsupportedCodecError(f"codec must be a string, got {codec!r}")
    if not _is_int(sample_rate_hz) or sample_rate_hz <= 0:
        raise InvalidClockRateError(f"sample_rate_hz must be a positive int, got {sample_rate_hz!r}")
    try:
        return _CLOCK_RATES[codec.strip().lower()]
    except KeyError:
        raise UnsupportedCodecError(f"unsupported codec {codec!r}") from None


def _capture_us(stream: StreamState, name: str) -> Fraction:
    if not isinstance(stream, StreamState):
        raise InvalidInput(f"{name} must be a StreamState, got {stream!r}")
    if stream.sr is None:
        raise MissingSenderReportError(f"{name} stream has no sender report yet")
    stream.__post_init__()  # re-validate in case fields were mutated
    stream.sr.__post_init__()
    rate = clock_rate_for(stream.codec, stream.sample_rate_hz)
    ticks = ts_delta(stream.sr.rtp_ts, stream.rtp_ts)
    return stream.sr.ntp_us + Fraction(ticks * 1_000_000, rate)


def _round_half_away(x: Fraction) -> int:
    n, d = abs(x.numerator), x.denominator
    q = (2 * n + d) // (2 * d)
    return q if x >= 0 else -q


def av_offset_us(audio: StreamState, video: StreamState) -> int:
    """Capture-time difference audio minus video, in int µs (positive: audio ahead).

    Each packet's capture time is its stream's sender-report wall clock plus
    the (wrap-aware) RTP distance from the report's RTP timestamp. The
    difference is computed exactly and rounded once, halves away from zero.
    Raises MissingSenderReportError if either stream has no sender report.
    """
    return _round_half_away(_capture_us(audio, "audio") - _capture_us(video, "video"))
