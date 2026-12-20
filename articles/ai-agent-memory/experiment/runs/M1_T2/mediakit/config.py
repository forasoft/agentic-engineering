"""Default thresholds. Ops tune these per customer; analysis modules must read
them from here at call time instead of hard-coding literals."""

# Interarrival jitter (RFC 3550 §6.4.1) above this raises an alarm.
JITTER_ALARM_THRESHOLD_US = 30_000
