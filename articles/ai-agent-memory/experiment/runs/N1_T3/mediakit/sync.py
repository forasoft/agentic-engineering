"""Lip-sync offset between an audio and a video stream from RTCP sender reports."""
from dataclasses import dataclass
from typing import Optional

from .errors import InvalidInput
from .rtp import OPUS_CLOCK_RATE, PCMU_CLOCK_RATE, VIDEO_CLOCK_RATE, ts_delta


@dataclass(frozen=True)
class SenderReport:
    ntp_us: int  # wall-clock time of the report, microseconds
    rtp_ts: int  # RTP timestamp carried in the same report


@dataclass
class StreamState:
    codec: str
    sample_rate_hz: int
    sr: Optional[SenderReport]
    rtp_ts: int


_VIDEO_CODECS = {"vp8", "vp9", "h264", "h265", "av1"}
# RFC 3551 static rates (G.722 keeps 8000 for historical reasons).
_FIXED_AUDIO = {"pcmu": PCMU_CLOCK_RATE, "pcma": PCMU_CLOCK_RATE,
                "g722": 8_000, "g729": 8_000}


def clock_rate_for(codec: str, sample_rate_hz: int) -> int:
    """RTP clock rate for a stream described by the signalling JSON.

    The signalled ``sample_rate_hz`` is NOT the RTP clock for Opus: RFC 7587
    fixes Opus' RTP clock at 48 kHz whatever the encoder bandwidth (e.g. the
    SIP gateway's 16 kHz wideband Opus still uses 48000).
    """
    if not isinstance(codec, str) or not codec:
        raise InvalidInput(f"bad codec {codec!r}")
    c = codec.strip().lower()
    if c == "opus":
        return OPUS_CLOCK_RATE
    if c in _VIDEO_CODECS:
        return VIDEO_CLOCK_RATE
    if c in _FIXED_AUDIO:
        return _FIXED_AUDIO[c]
    raise InvalidInput(f"unknown codec {codec!r}")


def _capture_time_us(s: StreamState) -> float:
    if s.sr is None:
        raise InvalidInput(f"{s.codec} stream has no sender report yet")
    rate = clock_rate_for(s.codec, s.sample_rate_hz)
    return s.sr.ntp_us + ts_delta(s.sr.rtp_ts, s.rtp_ts) * 1_000_000 / rate


def av_offset_us(audio: StreamState, video: StreamState) -> int:
    """Capture time of audio minus video, µs; positive means audio is ahead.

    Raises InvalidInput if either stream has no sender report yet.
    """
    return round(_capture_time_us(audio) - _capture_time_us(video))
