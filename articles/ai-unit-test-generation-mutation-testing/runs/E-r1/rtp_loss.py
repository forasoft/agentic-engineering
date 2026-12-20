"""Count lost RTP packets from received 16-bit sequence numbers."""

__all__ = ["count_lost"]

RTP_SEQ_MOD = 1 << 16
MAX_DROPOUT = 3000
MAX_MISORDER = 100


def _extend(seqs):
    """Yield the extended sequence number of each packet (RFC 3550 A.1 style).

    - udelta < MAX_DROPOUT: in-order or forward jump; a wrap adds a cycle.
    - udelta >= 2**16 - MAX_MISORDER: reordered/duplicate packet behind the
      highest one; it may belong to the previous cycle.
    - otherwise (a large jump): taken as-is in the current cycle, without
      changing the cycle count (RFC 3550 would wait for resync instead).
    """
    max_seq = None
    cycles = 0
    for seq in seqs:
        if isinstance(seq, bool) or not isinstance(seq, int) or not 0 <= seq < RTP_SEQ_MOD:
            raise ValueError("invalid RTP sequence number: %r" % (seq,))
        if max_seq is None:
            max_seq = seq
            yield seq
            continue
        udelta = (seq - max_seq) % RTP_SEQ_MOD
        if udelta < MAX_DROPOUT:
            if seq < max_seq:
                cycles += RTP_SEQ_MOD
            max_seq = seq
            yield cycles + seq
        elif udelta >= RTP_SEQ_MOD - MAX_MISORDER:
            yield cycles + seq if seq <= max_seq else cycles - RTP_SEQ_MOD + seq
        else:
            if seq > max_seq:
                max_seq = seq
            yield cycles + seq


def count_lost(seqs: list) -> int:
    """Number of packets missing between the lowest and highest extended seq."""
    received = set(_extend(seqs))
    if not received:
        return 0
    return max(0, max(received) - min(received) + 1 - len(received))
