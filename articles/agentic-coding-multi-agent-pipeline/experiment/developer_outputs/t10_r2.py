def count_lost(seqs: list) -> int:
    MOD = 1 << 16
    MAX_DROPOUT = 3000
    MAX_MISORDER = 100
    if not seqs:
        return 0
    received = set()
    max_ext = None
    for s in seqs:
        s &= MOD - 1
        if max_ext is None:
            max_ext = s
            received.add(s)
            continue
        max16 = max_ext % MOD
        delta = (s - max16) % MOD
        if delta < MAX_DROPOUT:
            max_ext += delta
            ext = max_ext
        elif delta >= MOD - MAX_MISORDER:
            ext = max_ext - (MOD - delta)
        else:
            continue
        received.add(ext)
    lowest = min(received)
    highest = max_ext
    expected = highest - lowest + 1
    lost = expected - len(received)
    return max(0, lost)
