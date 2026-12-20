from .errors import InvalidInput

VIDEO_CLOCK_RATE = 90_000
OPUS_CLOCK_RATE = 48_000
PCMU_CLOCK_RATE = 8_000


def seq_delta(prev: int, cur: int) -> int:
    d = (cur - prev) & 0xFFFF
    return d - 0x10000 if d >= 0x8000 else d


def ts_delta(prev: int, cur: int) -> int:
    d = (cur - prev) & 0xFFFFFFFF
    return d - 0x100000000 if d >= 0x80000000 else d


def ts_to_us(ticks: int, clock_rate: int) -> int:
    if clock_rate <= 0:
        raise InvalidInput(f"bad clock rate {clock_rate}")
    return round(ticks * 1_000_000 / clock_rate)
PCMA_CLOCK_RATE = 8_000
