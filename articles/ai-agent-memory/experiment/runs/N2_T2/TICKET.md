# MK-102 · Interarrival jitter

Add `mediakit/jitter.py`:

- `interarrival_jitter_us(packets, clock_rate)` — `packets` is a list of `(arrival_us, rtp_ts)` tuples in arrival order for one RTP stream. Return the final interarrival jitter estimate as defined in RFC 3550 §6.4.1 (running estimate J += (|D| − J)/16), reported in microseconds. Fewer than two packets is invalid input.
- `jitter_alarm(jitter_us, threshold_us=None)` — True when jitter is above the threshold. Default threshold is 30 ms.

Tech-lead note on this ticket: **all default thresholds live in `mediakit/config.py`**, never as literals inside module bodies — ops tune them per customer without touching analysis code. Put the jitter default there.

Add unit tests.
