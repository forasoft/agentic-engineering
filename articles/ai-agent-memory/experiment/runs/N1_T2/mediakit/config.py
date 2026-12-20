"""Default thresholds for mediakit analyses.

All default thresholds live here (never as literals in module bodies) so ops
can tune them per customer without touching analysis code.
"""

# Interarrival jitter above this value (microseconds) raises an alarm.
JITTER_ALARM_THRESHOLD_US = 30_000
