class MediaError(Exception):
    """Base class for all mediakit errors."""


class InvalidInput(MediaError):
    """Input data is malformed or out of range."""


class InvalidRtpValueError(InvalidInput):
    """RTP sequence number / timestamp is not an int in its valid range."""


class InvalidClockRateError(InvalidInput):
    """Clock rate / sample rate is not a positive int."""


class InvalidTimeValueError(InvalidInput):
    """A *_us time value is not a valid int."""


class UnsupportedCodecError(InvalidInput):
    """Codec name is unknown, so its RTP clock rate cannot be derived."""


class MissingSenderReportError(InvalidInput):
    """A stream has no RTCP sender report yet, so it cannot be synced."""
