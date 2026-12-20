def count_lost(seqs):
    if not seqs:
        return 0
    s = set(seqs)
    return max(0, max(s) - min(s) + 1 - len(s))
