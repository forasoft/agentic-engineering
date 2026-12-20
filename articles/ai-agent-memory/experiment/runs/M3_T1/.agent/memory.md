# Agent memory: mediakit

- Epic rule: public time values are int microseconds named `*_us`; float seconds rejected (drifted ~40 ms over 8 h on a previous product). (MK-101 kickoff, 2026-12-20)
- Epic rule: stdlib only; numpy/pydub rejected (locked-down edge boxes, months-long client licence review). (MK-101 kickoff, 2026-12-20)
- Epic rule: raise only `MediaError` subclasses for bad input, never bare ValueError/TypeError; API maps MediaError->422, anything else ->500 and pages on-call. (MK-101 kickoff, 2026-12-20)
- Epic rule: Opus RTP clock is always 48 kHz regardless of fmtp/signalled rate (RFC 7587); video 90 kHz; G.711 8 kHz. (MK-101 kickoff, 2026-12-20)
- Gotcha: Chrome starts RTP seq/ts at random values and 32-bit ts wraps (~13 h at 90 kHz); never subtract raw RTP values, use `seq_delta`/`ts_delta`. (MK-101 kickoff, 2026-12-20)
- Decision: bad-input errors use `InvalidInputError(MediaError)`; deliberately NOT also a ValueError subclass, so callers can't catch it as ValueError. (MK-101, 2026-12-20)
- Decision: seq/ts deltas treat the exact half-range distance (32768 / 2**31) as negative; inputs must be in-range ints (bool rejected), out-of-range raises rather than being masked. (MK-101, 2026-12-20)
- Decision: tick->µs conversion rounds to nearest, halves away from zero (symmetric for negative deltas), exact integer math; reuse `ts_to_us` rather than reimplementing. (MK-101, 2026-12-20)
