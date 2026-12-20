class MediaError(Exception):
    """Base class for all mediakit errors."""


class InvalidInput(MediaError):
    """Input data is malformed or out of range."""


class InvalidRtpValueError(InvalidInput):
    """An RTP field (seq/timestamp) is not an int in its valid range."""


class InvalidClockRateError(InvalidInput):
    """A clock/sample rate is not a positive int."""


class InvalidTimeValueError(InvalidInput):
    """A time value is not an int number of microseconds in range."""


class UnsupportedCodecError(InvalidInput):
    """Codec name is unknown, so its RTP clock rate cannot be determined."""


class StreamKindError(InvalidInput):
    """An audio stream was passed where video is expected, or vice versa."""


class NoSenderReportError(InvalidInput):
    """A stream has not received an RTCP sender report yet; it cannot be synced."""
