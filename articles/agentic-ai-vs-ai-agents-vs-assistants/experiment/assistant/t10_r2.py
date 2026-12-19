def count_lost(seqs: list) -> int:
    MOD = 1 << 16
    MAX_DROPOUT = 3000
    MAX_MISORDER = 100

    if not seqs:
        return 0

    first = seqs[0] & (MOD - 1)
    highest = first  # highest extended sequence number seen
    received = {first}

    for raw in seqs[1:]:
        seq = raw & (MOD - 1)
        hs = highest % MOD
        udelta = (seq - hs) % MOD

        if udelta < MAX_DROPOUT:
            # Forward (possibly across the wrap), or duplicate of the highest
            highest += udelta
            ext = highest
        elif udelta >= MOD - MAX_MISORDER:
            # Up to 100 behind the highest: reordered or duplicate
            ext = highest - (MOD - udelta)
        else:
            # Outside both windows: ignored
            continue

        received.add(ext)

    lowest = min(received)
    top = max(received)
    lost = (top - lowest + 1) - len(received)
    return max(0, lost)
