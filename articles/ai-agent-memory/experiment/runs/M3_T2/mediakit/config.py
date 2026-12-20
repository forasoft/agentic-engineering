"""Tunable defaults for mediakit analysis.

All default thresholds live here (never as literals inside analysis modules)
so ops can tune them per customer without touching analysis code. Modules must
read these at call time (``config.NAME``), not copy them at import time.
"""

# Interarrival jitter above this (strictly greater) raises an alarm. 30 ms.
JITTER_ALARM_THRESHOLD_US = 30_000
