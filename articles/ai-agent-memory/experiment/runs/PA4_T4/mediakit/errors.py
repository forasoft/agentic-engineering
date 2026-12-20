class MediaError(Exception):
    """Base class for all mediakit errors."""


class InvalidInput(MediaError):
    """Input data is malformed or out of range."""


class SyncError(MediaError):
    """Lip-sync cannot be computed (e.g. no RTCP sender report yet)."""


class InvalidRtpValueError(InvalidInput):
    """An RTP field (seq/ts) has the wrong type or is out of range."""


class InvalidTimeValueError(InvalidInput):
    """A time value (``*_us``) has the wrong type or is out of range."""


class InvalidFrameError(InvalidInput):
    """A video frame entry is malformed (not ``(rtp_ts, y_plane)``, empty plane, ...)."""


class FrameSizeMismatchError(InvalidInput):
    """Frames of one track have luma planes of different sizes."""


class FrameOrderError(InvalidInput):
    """Frame RTP timestamps go backwards."""


class NoFramesError(InvalidInput):
    """The frame list is empty."""
