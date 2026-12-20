class MediaError(Exception):
    """Base class for all mediakit errors."""


class InvalidInput(MediaError):
    """Input data is malformed or out of range."""


class SyncError(MediaError):
    """Lip-sync cannot be computed (e.g. no RTCP sender report yet)."""


class InvalidRtpValueError(InvalidInput):
    """An RTP sequence number or timestamp is not an int in its valid range."""


class InvalidTimeValueError(InvalidInput):
    """A time value (``*_us``) is not a valid int number of microseconds."""


class NoFramesError(InvalidInput):
    """A frame list is empty."""


class InvalidFrameError(InvalidInput):
    """A frame is malformed (not ``(rtp_ts, bytes)``, empty, or a different size)."""


class FrameOrderError(InvalidInput):
    """Frame RTP timestamps go backwards."""
