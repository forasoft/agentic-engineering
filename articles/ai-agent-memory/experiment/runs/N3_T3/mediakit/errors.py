class MediaError(Exception):
    """Base class for all mediakit errors."""


class InvalidInput(MediaError):
    """Input data is malformed or out of range."""


class NotSyncable(MediaError):
    """A stream cannot be synchronised yet (e.g. no RTCP sender report)."""
