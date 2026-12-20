class MediaError(Exception):
    """Base class for all mediakit errors."""


class InvalidInput(MediaError):
    """Input data is malformed or out of range."""


class InvalidRtpValueError(InvalidInput):
    """An RTP sequence number or timestamp is not an int in its valid range."""


class InvalidClockRateError(InvalidInput):
    """An RTP clock rate is not a positive int."""


class InvalidTimeValueError(InvalidInput):
    """A microsecond time value is not a valid int (floats/bools rejected)."""


class InsufficientPacketsError(InvalidInput):
    """Too few packets to compute the requested statistic."""


class PacketOrderError(InvalidInput):
    """Packets are not in non-decreasing arrival order."""
