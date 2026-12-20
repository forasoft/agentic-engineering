class MediaError(Exception):
    """Base class for all mediakit errors."""


class InvalidInput(MediaError):
    """Input data is malformed or out of range."""


class SyncError(MediaError):
    """Lip-sync cannot be computed (e.g. no RTCP sender report yet)."""


class InvalidFramesError(InvalidInput):
    """Video frame list is empty or malformed (bad tuple, ts or plane type)."""


class FrameSizeMismatchError(InvalidInput):
    """Video frames in one track have luma planes of different sizes."""


class FrameOrderError(InvalidInput):
    """Video frame RTP timestamps go backwards."""


class InvalidTimeValueError(InvalidInput):
    """A *_us time value is not a valid int (e.g. float, bool or negative)."""
