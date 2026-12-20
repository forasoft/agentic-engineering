"""Lip-sync (A/V offset) from RTCP sender reports (MK-103)."""
from dataclasses import dataclass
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

# RTP clock rate per codec. The signalled sample rate is deliberately NOT used:
# Opus RTP timestamps always tick at 48 kHz whatever the audio bandwidth
# (RFC 7587 s.4.1), video is 90 kHz, and G.722 uses 8 kHz (RFC 3551 quirk).
_AUDIO_CLOCKS = {
    "opus": OPUS_CLOCK_RATE,
    "pcmu": PCMU_CLOCK_RATE,
    "pcma": PCMU_CLOCK_RATE,
    "g722": 8_000,
}
_VIDEO_CLOCKS = {
    "vp8": VIDEO_CLOCK_RATE,
    "vp9": VIDEO_CLOCK_RATE,
    "h264": VIDEO_CLOCK_RATE,
    "h265": VIDEO_CLOCK_RATE,
    "av1": VIDEO_CLOCK_RATE,
}


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _check_rtp_ts(v, what):
    if not _is_int(v) or not 0 <= v < 1 << 32:
        raise InvalidRtpValueError(f"{what} must be an int in [0, 2^32), got {v!r}")


def _norm_codec(codec):
    if not isinstance(codec, str):
        raise UnsupportedCodecError(f"codec must be a str, got {codec!r}")
    return codec.strip().lower()


@dataclass(frozen=True)
class SenderReport:
    ntp_us: int
    rtp_ts: int

    def __post_init__(self):
        if not _is_int(self.ntp_us) or self.ntp_us < 0:
            raise InvalidTimeValueError(
                f"ntp_us must be a non-negative int, got {self.ntp_us!r}")
        _check_rtp_ts(self.rtp_ts, "sender report rtp_ts")


@dataclass(frozen=True)
class StreamState:
    codec: str
    sample_rate_hz: int
    sr: Optional[SenderReport]
    rtp_ts: int

    def __post_init__(self):
        clock_rate_for(self.codec, self.sample_rate_hz)  # validates both
        if self.sr is not None and not isinstance(self.sr, SenderReport):
            raise InvalidInput(f"sr must be a SenderReport or None, got {self.sr!r}")
        _check_rtp_ts(self.rtp_ts, "rtp_ts")


def clock_rate_for(codec, sample_rate_hz):
    """RTP clock rate (Hz) for a stream described by our signalling JSON."""
    name = _norm_codec(codec)
    if not _is_int(sample_rate_hz) or sample_rate_hz <= 0:
        raise InvalidClockRateError(
            f"sample_rate_hz must be a positive int, got {sample_rate_hz!r}")
    rate = _AUDIO_CLOCKS.get(name) or _VIDEO_CLOCKS.get(name)
    if rate is None:
        raise UnsupportedCodecError(f"unknown codec {codec!r}")
    return rate


def _capture_us_scaled(stream, clock):
    """Capture time of stream.rtp_ts in units of 1/clock µs (exact int)."""
    sr = stream.sr
    ticks = ts_delta(sr.rtp_ts, stream.rtp_ts)
    return sr.ntp_us * clock + ticks * 1_000_000


def av_offset_us(audio, video):
    """Capture-time difference audio - video (int µs); > 0: audio is ahead."""
    for s, kind in ((audio, "audio"), (video, "video")):
        if not isinstance(s, StreamState):
            raise InvalidInput(f"{kind} must be a StreamState, got {s!r}")
        if s.sr is None:
            raise MissingSenderReportError(f"{kind} stream has no sender report yet")
    if _norm_codec(audio.codec) not in _AUDIO_CLOCKS:
        raise InvalidInput(f"audio stream has non-audio codec {audio.codec!r}")
    if _norm_codec(video.codec) not in _VIDEO_CLOCKS:
        raise InvalidInput(f"video stream has non-video codec {video.codec!r}")
    ca = clock_rate_for(audio.codec, audio.sample_rate_hz)
    cv = clock_rate_for(video.codec, video.sample_rate_hz)
    # Exact rational arithmetic, rounded once: half away from zero.
    num = _capture_us_scaled(audio, ca) * cv - _capture_us_scaled(video, cv) * ca
    den = ca * cv
    q, r = divmod(abs(num), den)
    if 2 * r >= den:
        q += 1
    return q if num >= 0 else -q
