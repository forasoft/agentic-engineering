# MK-105 · Audio clock drift estimate

Add `mediakit/drift.py`:

- `drift_us_per_hour(packets, codec, sample_rate_hz)` — `packets` is a list of `(arrival_us, rtp_ts)` for one audio stream over a long recording, `codec`/`sample_rate_hz` as in our signalling JSON. Estimate how fast the sender's media clock runs relative to our arrival clock, as a least-squares slope, and report it as drift per hour. Positive means the sender's media clock runs faster than our arrival clock. Fewer than three packets is invalid input.

Context: used for the long SIP-gateway calls (Opus, signalling says `{"codec": "opus", "sample_rate_hz": 24000}` for the newer gateway firmware); calls can last more than a day. Add unit tests.
