"""Lip-sync (A/V offset) from RTCP sender reports (MK-103)."""
from dataclasses import dataclass
from fractions import Fraction
from typing import Optional

from .errors import (
    InvalidClockRateError,
    InvalidRtpValueError,
    InvalidTimeValueError,
    NoSenderReportError,
    StreamKindError,
    UnsupportedCodecError,
)
from .rtp import OPUS_CLOCK_RATE, PCMU_CLOCK_RATE, VIDEO_CLOCK_RATE, ts_delta

# RTP clock rates that are fixed by the payload format, whatever the
# signalling JSON says in sample_rate_hz.
_AUDIO_CLOCK = {
    "opus": OPUS_CLOCK_RATE,  # RFC 7587: always 48 kHz, even for wideband (16 kHz) Opus
    "pcmu": PCMU_CLOCK_RATE,
    "pcma": PCMU_CLOCK_RATE,
    "g722": 8_000,  # RFC 3551 historical quirk: 16 kHz audio, 8 kHz RTP clock
}
_VIDEO_CODECS = frozenset({"vp8", "vp9", "h264", "h265", "av1"})


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _check_rtp_ts(v, what):
    if not _is_int(v) or not 0 <= v < 2**32:
        raise InvalidRtpValueError(f"{what} must be an int in [0, 2^32), got {v!r}")


def _norm_codec(codec) -> str:
    if not isinstance(codec, str):
        raise UnsupportedCodecError(f"codec must be a str, got {codec!r}")
    c = codec.strip().lower()
    if c not in _AUDIO_CLOCK and c not in _VIDEO_CODECS:
        raise UnsupportedCodecError(f"unknown codec {codec!r}")
    return c


@dataclass(frozen=True)
class SenderReport:
    ntp_us: int  # wall-clock time of the report, µs
    rtp_ts: int  # RTP timestamp carried in the same report

    def __post_init__(self):
        if not _is_int(self.ntp_us) or self.ntp_us < 0:
            raise InvalidTimeValueError(f"ntp_us must be a non-negative int, got {self.ntp_us!r}")
        _check_rtp_ts(self.rtp_ts, "SenderReport.rtp_ts")


@dataclass(frozen=True)
class StreamState:
    codec: str
    sample_rate_hz: int  # as given by signalling JSON; NOT necessarily the RTP clock
    sr: Optional[SenderReport]
    rtp_ts: int  # timestamp of the packet being rendered now


def clock_rate_for(codec, sample_rate_hz) -> int:
    """RTP clock rate for a stream described by our signalling JSON.

    sample_rate_hz is validated but never used: every supported codec has a
    clock rate fixed by its RTP payload format (Opus is 48 kHz even when the
    gateway reports 16 kHz wideband).
    """
    c = _norm_codec(codec)
    if not _is_int(sample_rate_hz) or sample_rate_hz <= 0:
        raise InvalidClockRateError(f"sample_rate_hz must be a positive int, got {sample_rate_hz!r}")
    if c in _VIDEO_CODECS:
        return VIDEO_CLOCK_RATE
    return _AUDIO_CLOCK[c]


def _capture_us(s: StreamState, what: str) -> Fraction:
    if not isinstance(s, StreamState):
        raise StreamKindError(f"{what} must be a StreamState, got {type(s).__name__}")
    rate = clock_rate_for(s.codec, s.sample_rate_hz)
    _check_rtp_ts(s.rtp_ts, f"{what}.rtp_ts")
    if s.sr is None:
        raise NoSenderReportError(f"{what} stream has no RTCP sender report yet; cannot sync")
    if not isinstance(s.sr, SenderReport):
        raise InvalidTimeValueError(f"{what}.sr must be a SenderReport or None")
    # ts_delta handles RTP wrap and packets rendered before the SR timestamp.
    return s.sr.ntp_us + Fraction(ts_delta(s.sr.rtp_ts, s.rtp_ts) * 1_000_000, rate)


def _round_half_away(x: Fraction) -> int:
    n, d = abs(x.numerator), x.denominator
    q = (2 * n + d) // (2 * d)
    return q if x >= 0 else -q


def av_offset_us(audio: StreamState, video: StreamState) -> int:
    """Capture-time difference audio - video (int µs) of the two packets being
    rendered together. Positive means audio is ahead of video.

    Raises NoSenderReportError if either stream has no sender report yet.
    """
    a_kind = _norm_codec(getattr(audio, "codec", None)) if isinstance(audio, StreamState) else None
    v_kind = _norm_codec(getattr(video, "codec", None)) if isinstance(video, StreamState) else None
    if a_kind is not None and a_kind not in _AUDIO_CLOCK:
        raise StreamKindError(f"audio stream has video codec {audio.codec!r}")
    if v_kind is not None and v_kind not in _VIDEO_CODECS:
        raise StreamKindError(f"video stream has audio codec {video.codec!r}")
    diff = _capture_us(audio, "audio") - _capture_us(video, "video")
    return _round_half_away(diff)
