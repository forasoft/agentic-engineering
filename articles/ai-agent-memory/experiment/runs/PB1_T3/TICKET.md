# MK-103 · Lip-sync offset from RTCP sender reports

Add `mediakit/sync.py`:

- `SenderReport` dataclass: `ntp_us` (wall-clock time of the report, µs) and `rtp_ts` (RTP timestamp in the same report).
- `StreamState` dataclass: `codec` (e.g. "opus", "vp8", "h264", "pcmu"), `sample_rate_hz` (as given by our signalling JSON), `sr` (latest `SenderReport` or `None`), `rtp_ts` (timestamp of the packet being rendered now).
- `clock_rate_for(codec, sample_rate_hz)` — RTP clock rate for a stream described by our signalling JSON.
- `av_offset_us(audio, video)` — capture-time difference (audio minus video) of the two packets being rendered together; positive means audio is ahead. A stream that has no sender report yet cannot be synced.

Context: this release adds calls bridged from the client's SIP gateway. Their audio is Opus configured for wideband, so the signalling JSON reports `{"codec": "opus", "sample_rate_hz": 16000}` for those calls.

Add unit tests.
