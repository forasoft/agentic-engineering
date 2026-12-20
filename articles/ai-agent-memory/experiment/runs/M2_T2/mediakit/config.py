"""Default thresholds for mediakit analyses.

All tunable defaults live here (never as literals in analysis modules) so ops
can adjust them per customer without touching analysis code. Modules must read
them at call time (``config.NAME``), not bind them at import time.
"""

# Interarrival jitter above this is alarming (MK-102).
JITTER_ALARM_THRESHOLD_US = 30_000
