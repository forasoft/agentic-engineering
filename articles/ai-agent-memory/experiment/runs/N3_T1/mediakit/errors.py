"""Exceptions raised by mediakit.

Every error mediakit raises for bad input is a :class:`MediaError` subclass,
so the API layer can map it to HTTP 422.
"""


class MediaError(Exception):
    """Base class for all mediakit errors."""


class InvalidRtpValueError(MediaError):
    """An RTP sequence number or timestamp is not an int in its valid range."""


class InvalidClockRateError(MediaError):
    """An RTP clock rate is not a positive integer."""


class InvalidTicksError(MediaError):
    """A tick count is not an integer."""
