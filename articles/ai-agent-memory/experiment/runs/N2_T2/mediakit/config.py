"""Default thresholds for mediakit analyses.

All default thresholds live here so ops can tune them per customer without
touching analysis code.
"""

# Interarrival jitter alarm threshold (microseconds): 30 ms.
JITTER_ALARM_THRESHOLD_US = 30_000
