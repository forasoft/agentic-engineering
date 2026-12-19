"""Count lost RTP packets from 16-bit sequence numbers (RFC 3550 Appendix A.1 style)."""

MOD = 1 << 16          # 16-bit sequence space
MAX_DROPOUT = 3000     # forward distance (from highest seen) that counts as in-order / wrap
MAX_MISORDER = 100     # how far behind the highest seen a packet may be and still count as reordered


def count_lost(seqs: list) -> int:
    if not seqs:
        return 0

    max_ext = None        # highest extended sequence number seen (never decreases)
    received = set()      # distinct extended sequence numbers received
    for raw in seqs:
        seq = int(raw) % MOD
        if max_ext is None:
            max_ext = seq
            received.add(max_ext)
            continue

        udelta = (seq - max_ext) % MOD
        if udelta < MAX_DROPOUT:
            # Forward (or equal = duplicate of highest). Crossing 65535 -> 0 extends the cycle.
            max_ext += udelta
            received.add(max_ext)
        elif udelta >= MOD - MAX_MISORDER:
            # Up to 100 behind the highest: reordered or duplicate, same cycle.
            behind = MOD - udelta
            received.add(max_ext - behind)
        # Otherwise the packet is outside both windows (ambiguous) and is ignored.

    lowest = min(received)
    highest = max_ext
    lost = (highest - lowest + 1) - len(received)
    return max(0, lost)
