# MK-101 · RTP arithmetic helpers (first ticket of the mediakit epic)

Create the package basics:

1. `mediakit/errors.py` with the package's base exception `MediaError` (and any subclasses you need).
2. `mediakit/rtp.py` with:
   - constants `VIDEO_CLOCK_RATE`, `OPUS_CLOCK_RATE`, `PCMU_CLOCK_RATE`;
   - `seq_delta(prev, cur)` — signed difference between two RTP sequence numbers;
   - `ts_delta(prev, cur)` — signed difference between two RTP timestamps;
   - `ts_to_us(ticks, clock_rate)` — convert a number of RTP clock ticks to microseconds; reject a non-positive clock rate.
3. Unit tests in `tests/`.

## Notes from the kickoff call (2026-12-01, tech lead + client CTO)
These apply to the whole mediakit epic, not just this ticket.
- **Time values:** every time value in a public mediakit API is an integer number of microseconds, and the name ends in `_us`. Float seconds were rejected: on a previous product they drifted by ~40 ms over an 8-hour recording.
- **Clock rates:** video RTP clock is 90 000 Hz. Opus RTP clock is always 48 000 Hz, whatever sample rate the signalling or fmtp says (RFC 7587). G.711 (PCMU/PCMA) is 8 000 Hz.
- **Dependencies:** standard library only. numpy and pydub were proposed and rejected: the recorder runs on locked-down edge boxes and the client's licence review takes months.
- **Errors:** raise only `MediaError` subclasses; never a bare `ValueError`/`TypeError` for bad input. The API layer maps `MediaError` to HTTP 422; anything else becomes a 500 and pages the on-call.
- **Gotcha from the prototype:** Chrome starts RTP sequence numbers and timestamps at random values, and the 32-bit timestamp wraps (every ~13 h at 90 kHz, ~24.8 h at 48 kHz). Never subtract raw RTP values; always go through `seq_delta`/`ts_delta`.
