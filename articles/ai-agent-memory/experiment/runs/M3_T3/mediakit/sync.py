"""Lip-sync (A/V offset) from RTCP sender reports (MK-103)."""
from dataclasses import dataclass
from typing import Optional

from .errors import InvalidInput, NoSenderReport
from .rtp import OPUS_CLOCK_RATE, PCMU_CLOCK_RATE, VIDEO_CLOCK_RATE, ts_delta, ts_to_us

# RTP clock rate per codec. The signalled sample_rate_hz is NOT used: Opus is
# always 48 kHz on the wire (RFC 7587) even when signalling says 16000
# (SIP-gateway wideband calls), video is 90 kHz, G.711 is 8 kHz (RFC 3551).
_AUDIO_CLOCKS = {"opus": OPUS_CLOCK_RATE, "pcmu": PCMU_CLOCK_RATE, "pcma": PCMU_CLOCK_RATE}
_VIDEO_CLOCKS = {c: VIDEO_CLOCK_RATE for c in ("vp8", "vp9", "h264", "h265", "av1")}

_U32_MAX = 0xFFFFFFFF


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


@dataclass(frozen=True)
class SenderReport:
    ntp_us: int  # wall-clock time of the report, µs
    rtp_ts: int  # RTP timestamp carried in the same report


@dataclass
class StreamState:
    codec: str
    sample_rate_hz: int  # as given by signalling JSON; informational only
    sr: Optional[SenderReport]
    rtp_ts: int  # timestamp of the packet being rendered now


def _normalize_codec(codec) -> str:
    if not isinstance(codec, str) or not codec.strip():
        raise InvalidInput(f"bad codec {codec!r}")
    return codec.strip().lower()


def clock_rate_for(codec, sample_rate_hz) -> int:
    """RTP clock rate (Hz) for a stream described by our signalling JSON."""
    name = _normalize_codec(codec)
    if not _is_int(sample_rate_hz) or sample_rate_hz <= 0:
        raise InvalidInput(f"bad sample_rate_hz {sample_rate_hz!r}")
    if name in _AUDIO_CLOCKS:
        return _AUDIO_CLOCKS[name]
    if name in _VIDEO_CLOCKS:
        return _VIDEO_CLOCKS[name]
    raise InvalidInput(f"unknown codec {codec!r}")


def _check_rtp_ts(v, what):
    if not _is_int(v) or not 0 <= v <= _U32_MAX:
        raise InvalidInput(f"bad {what} {v!r}")


def _capture_us(stream, kind, table) -> int:
    if not isinstance(stream, StreamState):
        raise InvalidInput(f"{kind} must be a StreamState")
    name = _normalize_codec(stream.codec)
    if name not in table:
        raise InvalidInput(f"{kind} stream has non-{kind} codec {stream.codec!r}")
    clock = clock_rate_for(name, stream.sample_rate_hz)
    _check_rtp_ts(stream.rtp_ts, f"{kind} rtp_ts")
    sr = stream.sr
    if sr is None:
        raise NoSenderReport(f"{kind} stream has no sender report yet")
    if not isinstance(sr, SenderReport):
        raise InvalidInput(f"{kind} sr must be a SenderReport or None")
    if not _is_int(sr.ntp_us) or sr.ntp_us < 0:
        raise InvalidInput(f"bad {kind} sr.ntp_us {sr.ntp_us!r}")
    _check_rtp_ts(sr.rtp_ts, f"{kind} sr.rtp_ts")
    return sr.ntp_us + ts_to_us(ts_delta(sr.rtp_ts, stream.rtp_ts), clock)


def av_offset_us(audio: StreamState, video: StreamState) -> int:
    """Capture-time difference audio minus video (µs) of the packets rendered
    together; positive means audio is ahead. Raises NoSenderReport if either
    stream has no sender report yet."""
    return _capture_us(audio, "audio", _AUDIO_CLOCKS) - _capture_us(video, "video", _VIDEO_CLOCKS)
