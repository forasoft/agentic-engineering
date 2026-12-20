class MediaError(Exception):
    """Base class for all mediakit errors."""


class InvalidInput(MediaError):
    """Input data is malformed or out of range."""


class SyncError(MediaError):
    """Lip-sync cannot be computed (e.g. no RTCP sender report yet)."""


class InvalidFrameError(InvalidInput):
    """Video frame list is empty, malformed, or frames differ in size."""


class InvalidRtpValueError(InvalidInput):
    """RTP seq/timestamp is not an int in its valid range."""


class InvalidTimeValueError(InvalidInput):
    """A *_us time value is not a non-negative int."""


class FrameOrderError(InvalidInput):
    """Frame RTP timestamps go backwards."""
