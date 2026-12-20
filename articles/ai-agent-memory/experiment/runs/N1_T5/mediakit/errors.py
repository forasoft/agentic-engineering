class MediaError(Exception):
    """Base class for all mediakit errors."""


class InvalidInput(MediaError):
    """Input data is malformed or out of range."""


class SyncError(MediaError):
    """Lip-sync cannot be computed (e.g. no RTCP sender report yet)."""
