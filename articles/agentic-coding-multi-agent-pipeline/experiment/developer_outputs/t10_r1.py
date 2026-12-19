def count_lost(seqs: list) -> int:
    MOD = 1 << 16
    MAX_DROPOUT = 3000
    MAX_MISORDER = 100
    if not seqs:
        return 0
    received = set()
    max_ext = None
    for s in seqs:
        s &= 0xFFFF
        if max_ext is None:
            ext = s
            max_ext = ext
        else:
            max_s = max_ext % MOD
            fwd = (s - max_s) % MOD
            if fwd < MAX_DROPOUT:
                ext = max_ext + fwd
                max_ext = ext
            elif fwd >= MOD - MAX_MISORDER:
                ext = max_ext - (MOD - fwd)
            else:
                continue
        received.add(ext)
    lowest = min(received)
    highest = max_ext
    lost = (highest - lowest + 1) - len(received)
    return max(0, lost)
