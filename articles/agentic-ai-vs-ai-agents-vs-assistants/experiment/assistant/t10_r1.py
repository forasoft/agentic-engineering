MAX_DROPOUT = 3000
MAX_MISORDER = 100
SEQ_MOD = 1 << 16


def count_lost(seqs: list) -> int:
    if not seqs:
        return 0

    first = seqs[0] & 0xFFFF
    max_seq = first
    cycles = 0
    received = {first}
    bad_seq = None

    for raw in seqs[1:]:
        seq = raw & 0xFFFF
        udelta = (seq - max_seq) & 0xFFFF

        if udelta < MAX_DROPOUT:
            # Forward (possibly across the 65535 -> 0 wrap).
            if seq < max_seq:
                cycles += SEQ_MOD
            max_seq = seq
            ext = cycles + seq
        elif udelta >= SEQ_MOD - MAX_MISORDER:
            # Up to 100 behind: reordered or duplicate, no cycle change.
            base = cycles - SEQ_MOD if seq > max_seq else cycles
            ext = base + seq
        else:
            # Large jump: accept only if two consecutive packets agree
            # (RFC 3550 A.1 resync), otherwise drop and remember.
            if bad_seq is not None and seq == bad_seq:
                max_seq = seq
                ext = cycles + seq
                received = {ext}
                bad_seq = None
                continue
            bad_seq = (seq + 1) & 0xFFFF
            continue

        bad_seq = None
        received.add(ext)

    lowest = min(received)
    highest = max(received)
    lost = (highest - lowest + 1) - len(received)
    return max(0, lost)
