"""Lip-sync offset from RTCP sender reports (MK-103)."""
from dataclasses import dataclass
from typing import Optional

from .errors import InvalidInput, NotSyncable
from .rtp import OPUS_CLOCK_RATE, PCMU_CLOCK_RATE, VIDEO_CLOCK_RATE, ts_delta, ts_to_us

# Codecs whose RTP clock rate is fixed by their RTP payload spec, regardless of
# the audio sample rate the signalling reports.
_FIXED_CLOCK_RATES = {
    # RFC 7587: Opus RTP clock is always 48 kHz, even when the encoder runs
    # narrow/wideband (e.g. SIP-gateway calls reporting sample_rate_hz=16000).
    "opus": OPUS_CLOCK_RATE,
    # RFC 3551: G.722 uses an 8 kHz RTP clock although it samples at 16 kHz.
    "g722": 8_000,
    "pcmu": PCMU_CLOCK_RATE,
    "pcma": PCMU_CLOCK_RATE,
    "vp8": VIDEO_CLOCK_RATE,
    "vp9": VIDEO_CLOCK_RATE,
    "h264": VIDEO_CLOCK_RATE,
    "h265": VIDEO_CLOCK_RATE,
    "av1": VIDEO_CLOCK_RATE,
}


@dataclass(frozen=True)
class SenderReport:
    ntp_us: int
    rtp_ts: int


@dataclass
class StreamState:
    codec: str
    sample_rate_hz: int
    sr: Optional[SenderReport]
    rtp_ts: int


def clock_rate_for(codec: str, sample_rate_hz: int) -> int:
    """RTP clock rate for a stream described by our signalling JSON.

    For codecs with a spec-mandated RTP clock the reported sample rate is
    ignored. Unknown codecs are rejected rather than guessed.
    """
    if not isinstance(codec, str):
        raise InvalidInput(f"bad codec {codec!r}")
    rate = _FIXED_CLOCK_RATES.get(codec.strip().lower())
    if rate is None:
        raise InvalidInput(f"unknown codec {codec!r}")
    return rate


def _capture_time_us(stream: StreamState) -> int:
    if stream.sr is None:
        raise NotSyncable(f"{stream.codec} stream has no sender report yet")
    clock = clock_rate_for(stream.codec, stream.sample_rate_hz)
    return stream.sr.ntp_us + ts_to_us(ts_delta(stream.sr.rtp_ts, stream.rtp_ts), clock)


def av_offset_us(audio: StreamState, video: StreamState) -> int:
    """Capture-time difference (audio minus video) in µs; positive = audio ahead."""
    return _capture_time_us(audio) - _capture_time_us(video)
