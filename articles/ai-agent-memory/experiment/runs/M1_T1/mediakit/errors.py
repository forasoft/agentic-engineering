"""Exceptions raised by mediakit.

Every error mediakit raises for bad input is a ``MediaError`` subclass; the API
layer maps ``MediaError`` to HTTP 422 (anything else becomes a 500).
"""


class MediaError(Exception):
    """Base class for all mediakit errors."""


class InvalidRtpValueError(MediaError):
    """An RTP sequence number or timestamp is not an int in its valid range."""


class InvalidClockRateError(MediaError):
    """A clock rate is not a positive int."""
