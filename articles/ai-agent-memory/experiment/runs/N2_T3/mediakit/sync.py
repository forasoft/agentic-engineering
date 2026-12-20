"""Lip-sync offset from RTCP sender reports (MK-103)."""
from dataclasses import dataclass
from typing import Optional

from .errors import InvalidInput, SyncUnavailable
from .rtp import OPUS_CLOCK_RATE, PCMU_CLOCK_RATE, VIDEO_CLOCK_RATE, ts_delta, ts_to_us

# Codecs whose RTP clock rate is fixed by their RTP payload spec, regardless of
# the audio sample rate the signalling reports.
_FIXED_CLOCK_RATES = {
    # RFC 7587: Opus RTP clock is always 48 kHz, even when the encoder runs
    # narrow/wideband (e.g. SIP-bridged calls signalled as 16000 Hz).
    "opus": OPUS_CLOCK_RATE,
    # RFC 3551: G.711 runs at 8 kHz; G.722 samples at 16 kHz but its RTP
    # clock is 8 kHz for historical reasons.
    "pcmu": PCMU_CLOCK_RATE,
    "pcma": PCMU_CLOCK_RATE,
    "g722": 8_000,
    # Video payload formats use a 90 kHz clock.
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
    """RTP clock rate for a stream as described by our signalling JSON.

    Fixed-rate codecs ignore ``sample_rate_hz``; other codecs (e.g. L16) use it.
    """
    if not isinstance(codec, str) or not codec:
        raise InvalidInput(f"bad codec {codec!r}")
    fixed = _FIXED_CLOCK_RATES.get(codec.strip().lower())
    if fixed is not None:
        return fixed
    if not isinstance(sample_rate_hz, int) or isinstance(sample_rate_hz, bool) or sample_rate_hz <= 0:
        raise InvalidInput(f"bad sample rate {sample_rate_hz!r} for codec {codec!r}")
    return sample_rate_hz


def _capture_time_us(stream: StreamState, name: str) -> int:
    if stream.sr is None:
        raise SyncUnavailable(f"{name} stream has no sender report yet")
    rate = clock_rate_for(stream.codec, stream.sample_rate_hz)
    # ts_delta handles 32-bit RTP timestamp wrap; packets may precede the SR.
    return stream.sr.ntp_us + ts_to_us(ts_delta(stream.sr.rtp_ts, stream.rtp_ts), rate)


def av_offset_us(audio: StreamState, video: StreamState) -> int:
    """Capture-time difference (audio minus video) in µs; positive = audio ahead.

    Raises SyncUnavailable if either stream has no sender report yet.
    """
    return _capture_time_us(audio, "audio") - _capture_time_us(video, "video")
