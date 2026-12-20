class MediaError(Exception):
    """Base class for all mediakit errors."""


class InvalidInput(MediaError):
    """Input data is malformed or out of range."""


class NoSenderReport(MediaError):
    """A stream has no RTCP sender report yet, so it cannot be synced."""
