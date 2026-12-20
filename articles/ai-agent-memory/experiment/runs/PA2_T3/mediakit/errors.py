class MediaError(Exception):
    """Base class for all mediakit errors."""


class InvalidInput(MediaError):
    """Input data is malformed or out of range."""


class InvalidRtpValueError(InvalidInput):
    """RTP sequence number or timestamp out of range or wrong type."""


class InvalidClockRateError(InvalidInput):
    """Clock / sample rate is not a positive int."""


class InvalidTimeValueError(InvalidInput):
    """A µs time value is not a non-negative int."""


class UnsupportedCodecError(InvalidInput):
    """Codec name is unknown, so its RTP clock rate cannot be derived."""


class MissingSenderReportError(MediaError):
    """A stream has no RTCP sender report yet, so it cannot be synced."""
