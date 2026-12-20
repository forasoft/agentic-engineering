"""Count lost RTP packets from received 16-bit sequence numbers."""

SEQ_MOD = 1 << 16
MAX_DROPOUT = 3000
MAX_MISORDER = 100


def count_lost(seqs: list) -> int:
    """Lost packets = expected range - distinct received, using extended seq numbers.

    Extension follows RFC 3550 A.1: a packet within MAX_DROPOUT ahead of the
    highest sequence seen is in order (bumping the cycle count on wrap); a
    packet up to MAX_MISORDER behind is a reordered/duplicate packet of the
    current (or previous) cycle. For the remaining ambiguous large jumps,
    the candidate extended number closest to the highest seen is used.
    """
    if not seqs:
        return 0
    max_ext = None
    received = set()
    for raw in seqs:
        seq = int(raw) % SEQ_MOD
        if max_ext is None:
            ext = seq
        else:
            max_seq = max_ext % SEQ_MOD
            cycles = max_ext - max_seq
            udelta = (seq - max_seq) % SEQ_MOD
            if udelta < MAX_DROPOUT:
                ext = max_ext + udelta  # in order, possibly across the wrap
            elif udelta >= SEQ_MOD - MAX_MISORDER:
                ext = max_ext - (SEQ_MOD - udelta)  # reordered / duplicate
            else:
                candidates = (cycles + seq - SEQ_MOD, cycles + seq, cycles + seq + SEQ_MOD)
                ext = min(candidates, key=lambda c: abs(c - max_ext))
        received.add(ext)
        if max_ext is None or ext > max_ext:
            max_ext = ext
    expected = max(received) - min(received) + 1
    return max(0, expected - len(received))
