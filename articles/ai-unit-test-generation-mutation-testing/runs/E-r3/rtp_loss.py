"""Count lost RTP packets from received 16-bit sequence numbers."""

RTP_SEQ_MOD = 1 << 16
MAX_DROPOUT = 3000
MAX_MISORDER = 100


def count_lost(seqs):
    """Return the number of lost packets (never negative).

    Extended sequence numbers follow RFC 3550 Appendix A.1:
      * delta (mod 2^16) from the highest sequence seen < MAX_DROPOUT:
        forward step, possibly across the wrap (cycle count increases);
      * within MAX_MISORDER behind the highest: reordered/duplicate packet,
        mapped into the previous cycle if it precedes the wrap;
      * anything else is a "very large jump": the packet is discarded, unless
        the next packet immediately follows it, in which case the sender is
        assumed to have restarted (RFC 3550 resync). Losses counted before
        the restart are kept and counting starts afresh from the new pair.
    """
    total_lost = 0
    seen = set()
    max_seq = None
    cycles = 0
    bad_seq = None  # RFC 3550: next expected seq after a large jump

    def lost_in_run():
        if not seen:
            return 0
        return max(0, max(seen) - min(seen) + 1 - len(seen))

    for s in seqs:
        if isinstance(s, bool) or not isinstance(s, int) or not 0 <= s < RTP_SEQ_MOD:
            raise ValueError("RTP sequence number out of range: %r" % (s,))
        if max_seq is None:
            max_seq, cycles = s, 0
            seen.add(s)
            continue
        udelta = (s - max_seq) % RTP_SEQ_MOD
        if udelta < MAX_DROPOUT:
            if s < max_seq:
                cycles += RTP_SEQ_MOD
            max_seq = s
            seen.add(cycles + s)
            bad_seq = None
        elif udelta >= RTP_SEQ_MOD - MAX_MISORDER:
            ext = cycles + s
            if s > max_seq:  # belongs to the cycle before the wrap
                ext -= RTP_SEQ_MOD
            seen.add(ext)
            bad_seq = None
        else:
            if bad_seq is not None and s == bad_seq:
                # Two sequential packets after a jump: resync.
                total_lost += lost_in_run()
                prev = (s - 1) % RTP_SEQ_MOD
                seen = {prev, prev + 1} if s != 0 else {-1, 0}
                max_seq, cycles = s, 0
                bad_seq = None
            else:
                bad_seq = (s + 1) % RTP_SEQ_MOD
    return total_lost + lost_in_run()
