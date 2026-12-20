class MediaError(Exception):
    """Base class for all mediakit errors."""


class InvalidInput(MediaError):
    """Input data is malformed or out of range."""


class SyncError(MediaError):
    """Lip-sync cannot be computed (e.g. no RTCP sender report yet)."""


class InvalidTimeValueError(InvalidInput):
    """A time value (arrival_us etc.) is not a valid int."""


class InvalidRtpValueError(InvalidInput):
    """An RTP field is not an int in its valid range."""


class InvalidClockRateError(InvalidInput):
    """A clock / sample rate is not a positive int."""


class UnsupportedCodecError(InvalidInput):
    """Codec name is not one we know the RTP clock rate for."""


class StreamKindError(InvalidInput):
    """Stream is of the wrong kind (e.g. video where audio is required)."""


class InsufficientPacketsError(InvalidInput):
    """Too few packets (or too short a time span) to compute a result."""


class PacketOrderError(InvalidInput):
    """Packets are not in non-decreasing arrival order."""
