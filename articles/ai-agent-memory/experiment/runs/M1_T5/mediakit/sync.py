from dataclasses import dataclass
from typing import Optional

from .errors import SyncError, UnsupportedCodecError
from .rtp import OPUS_CLOCK_RATE, PCMU_CLOCK_RATE, VIDEO_CLOCK_RATE, ts_delta, ts_to_us

_CLOCKS = {"opus": OPUS_CLOCK_RATE, "pcmu": PCMU_CLOCK_RATE, "pcma": PCMU_CLOCK_RATE,
           "vp8": VIDEO_CLOCK_RATE, "vp9": VIDEO_CLOCK_RATE, "h264": VIDEO_CLOCK_RATE,
           "av1": VIDEO_CLOCK_RATE}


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


def clock_rate_for(codec, sample_rate_hz):
    if not isinstance(codec, str) or codec.lower() not in _CLOCKS:
        raise UnsupportedCodecError(f"unknown codec {codec!r}")
    return _CLOCKS[codec.lower()]


def capture_time_us(s: StreamState) -> int:
    if s.sr is None:
        raise SyncError(f"no sender report for {s.codec}")
    rate = clock_rate_for(s.codec, s.sample_rate_hz)
    return s.sr.ntp_us + ts_to_us(ts_delta(s.sr.rtp_ts, s.rtp_ts), rate)


def av_offset_us(audio: StreamState, video: StreamState) -> int:
    return capture_time_us(audio) - capture_time_us(video)
