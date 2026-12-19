def count_lost(seqs: list) -> int:
    MOD = 1 << 16
    MAX_DROPOUT = 3000
    MAX_MISORDER = 100
    received = set()
    max_seq = None
    max_ext = 0
    for raw in seqs:
        seq = raw & 0xFFFF
        if max_seq is None:
            max_seq = seq
            max_ext = seq
            received.add(max_ext)
            continue
        udelta = (seq - max_seq) % MOD
        if udelta < MAX_DROPOUT:
            max_ext += udelta
            max_seq = seq
            received.add(max_ext)
        elif udelta >= MOD - MAX_MISORDER:
            back = MOD - udelta
            received.add(max_ext - back)
    if not received:
        return 0
    expected = max_ext - min(received) + 1
    return max(0, expected - len(received))
