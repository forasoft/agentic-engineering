class MediaError(Exception):
    """Base class for all mediakit errors."""


class InvalidInput(MediaError):
    """Input data is malformed or out of range."""


class InvalidRtpValueError(InvalidInput):
    """An RTP sequence number or timestamp is out of range or of the wrong type."""


class InvalidClockRateError(InvalidInput):
    """A clock / sample rate is not a positive int."""


class InvalidTimeValueError(InvalidInput):
    """A time value (int microseconds) is of the wrong type."""


class UnsupportedCodecError(InvalidInput):
    """The codec is unknown, so its RTP clock rate cannot be determined."""


class MissingSenderReportError(InvalidInput):
    """A stream has no RTCP sender report yet, so it cannot be synced."""
