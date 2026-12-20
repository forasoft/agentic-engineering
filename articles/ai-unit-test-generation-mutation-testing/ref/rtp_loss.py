def count_lost(seqs):
    if not seqs:
        return 0
    cycles = 0
    max_seq = seqs[0]
    got = {seqs[0]}
    lo = hi = seqs[0]
    for s in seqs[1:]:
        delta = (s - max_seq) % 65536
        if delta < 3000:
            if s < max_seq:
                cycles += 65536
            max_seq = s
            ext = cycles + s
        elif delta > 65536 - 100:
            ext = (cycles - 65536 if s > max_seq else cycles) + s
        else:
            ext = cycles + s
        got.add(ext)
        lo, hi = min(lo, ext), max(hi, ext)
    return max(0, (hi - lo + 1) - len(got))
