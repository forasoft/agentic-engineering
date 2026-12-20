class MediaError(Exception):
    """Base class for all mediakit errors."""


class InvalidInput(MediaError):
    """Input data is malformed or out of range."""


class SyncUnavailable(InvalidInput):
    """A stream cannot be synced yet (e.g. no RTCP sender report received)."""
