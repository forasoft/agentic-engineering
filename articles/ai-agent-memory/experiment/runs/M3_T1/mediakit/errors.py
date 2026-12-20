"""Exceptions raised by mediakit.

Every error mediakit raises for bad input is a ``MediaError`` subclass; the API
layer maps ``MediaError`` to HTTP 422 (anything else becomes a 500).
"""


class MediaError(Exception):
    """Base class for all mediakit errors."""


class InvalidInputError(MediaError):
    """An argument has the wrong type or is out of range."""
