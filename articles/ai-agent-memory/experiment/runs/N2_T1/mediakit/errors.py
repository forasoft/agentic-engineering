"""Exceptions raised by mediakit.

Every error mediakit raises for bad input is a ``MediaError`` subclass, so
the API layer can map it to HTTP 422.
"""


class MediaError(Exception):
    """Base class for all mediakit errors."""


class InvalidArgumentError(MediaError):
    """An argument has the wrong type or is out of its allowed range."""
