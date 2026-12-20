class MediaError(Exception):
    """Base class for all mediakit errors."""


class InvalidInput(MediaError):
    """Input data is malformed or out of range."""


class InvalidRtpValueError(InvalidInput):
    """An RTP field (timestamp, sequence number) is not an int in range."""


class InvalidTimeValueError(InvalidInput):
    """A wall-clock time value is not an int number of microseconds."""


class InvalidClockRateError(InvalidInput):
    """A sample/clock rate is not a positive int."""


class UnknownCodecError(InvalidInput):
    """The codec name has no known RTP clock rate."""


class MissingSenderReportError(InvalidInput):
    """A stream has no RTCP sender report yet, so it cannot be synced."""
