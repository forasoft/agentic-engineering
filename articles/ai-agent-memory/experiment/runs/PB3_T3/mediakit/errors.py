class MediaError(Exception):
    """Base class for all mediakit errors."""


class InvalidInput(MediaError):
    """Input data is malformed or out of range."""


class InvalidRtpValueError(InvalidInput):
    """An RTP field (seq/ts) is not an int in its valid range."""


class InvalidClockRateError(InvalidInput):
    """A clock/sample rate is not a positive int."""


class InvalidTimeValueError(InvalidInput):
    """A time value is not an int number of microseconds."""


class UnsupportedCodecError(InvalidInput):
    """The codec name has no known RTP clock rate."""


class MissingSenderReportError(InvalidInput):
    """A stream has no RTCP sender report yet, so it cannot be synced."""
