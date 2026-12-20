# Agent memory: mediakit

- Bad-input errors use `InvalidInputError(MediaError)` from mediakit/errors.py; MediaError deliberately does NOT inherit ValueError (API maps only MediaError to 422). [MK-101, 2026-12-20]
- Inputs are validated strictly: ints only, `bool` rejected, floats rejected (no silent coercion); seq/ts must be in [0, 2^16) / [0, 2^32). [MK-101, 2026-12-20]
- Half-way wrap convention: seq_delta exactly 32768 apart → -32768; ts_delta exactly 2^31 apart → -2^31 (result range [-M/2, M/2-1]). [MK-101, 2026-12-20]
- Tick→µs conversion uses exact integer math, round to nearest, halves away from zero (symmetric for negative deltas); reuse `ts_to_us` rather than reimplementing. [MK-101, 2026-12-20]
- Only PCMU_CLOCK_RATE exists (ticket named it); PCMA is also 8000 Hz per kickoff — add a constant if needed rather than reusing PCMU's name. [MK-101, 2026-12-20]
- Memory/code mismatch found: error class in code is `InvalidInput` (not `InvalidInputError`); rtp.py does no int/range validation and `ts_to_us` uses float `round()` (banker's), not halves-away. Used code as-is, did not refactor rtp.py. [MK-102, 2026-12-20]
- Tech-lead rule: ALL default thresholds go in mediakit/config.py, never literals in module bodies; read them at call time (`config.X`), not `from config import X`, so runtime tuning/monkeypatch works. [MK-102, 2026-12-20]
- Jitter: returns float µs; D per packet = arrival delta − ts_to_us(ts_delta) (wrap-safe); decreasing arrival_us rejected; alarm is strictly `>` threshold; threshold/jitter must be finite non-negative int/float (bool rejected). [MK-102, 2026-12-20]
