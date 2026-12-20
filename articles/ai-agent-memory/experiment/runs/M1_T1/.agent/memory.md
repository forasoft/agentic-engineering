# Agent memory: mediakit

- [MK-101, 2026-12-20] Epic-wide rules (kickoff 2026-12-01): public time values are int microseconds named `*_us` (float seconds rejected: ~40 ms drift over 8 h); stdlib only (numpy/pydub rejected: locked-down edge boxes, months-long licence review); bad input raises only `MediaError` subclasses, never bare ValueError/TypeError (MediaError→HTTP 422, anything else→500 + pages on-call).
- [MK-101, 2026-12-20] Opus RTP clock is always 48 000 Hz even if SDP/fmtp says otherwise (RFC 7587); video 90 000; G.711 PCMU/PCMA 8 000. Chrome randomises initial seq/ts and ts wraps (~13 h @90 kHz): never subtract raw RTP values, use `seq_delta`/`ts_delta`.
- [MK-101, 2026-12-20] `MediaError` deliberately does NOT subclass ValueError, so a generic `except ValueError` can't swallow it; add a specific subclass per failure kind in mediakit/errors.py (existing: InvalidRtpValueError, InvalidClockRateError).
- [MK-101, 2026-12-20] Input validation convention: bool is rejected where an int is expected; seq/ts must be in [0, 2^16) / [0, 2^32). Exact half-range gap in seq_delta/ts_delta resolves to the negative value (-32768 / -2^31).
- [MK-101, 2026-12-20] Tick→µs conversions round to nearest, halves away from zero, integer math only (`ts_to_us`); reuse it rather than dividing elsewhere so rounding stays consistent.
