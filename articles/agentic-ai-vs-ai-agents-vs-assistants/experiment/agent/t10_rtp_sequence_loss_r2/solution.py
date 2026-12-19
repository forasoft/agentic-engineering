"""Count lost RTP packets from 16-bit sequence numbers (RFC 3550 A.1 style).

Model
-----
* ``M`` is the extended sequence number of the highest packet accepted so far
  (``cycles + max_seq`` in RFC 3550 terms). It starts at the first packet's
  16-bit sequence number.
* For each arriving 16-bit sequence number ``s``, let ``fwd = (s - max_seq) mod 65536``:
    - ``0 <= fwd < MAX_DROPOUT (3000)``: a new highest (or a duplicate of the
      highest). The extended number is ``M + fwd``; this is how a forward jump
      across the 65535 -> 0 wrap is recognised.
    - ``1 <= behind <= MAX_MISORDER (100)`` where ``behind = (max_seq - s) mod 65536``:
      a reordered or duplicate packet. Its extended number is ``M - behind``,
      i.e. it stays in the current cycle (no new cycle is started).
    - anything else is outside both windows and is discarded (not counted and
      not allowed to move the state).
* ``lost = (highest_ext - lowest_ext + 1) - number of distinct extended numbers``,
  clamped at 0. Empty input (or nothing accepted) gives 0.
"""

MOD = 65536
MAX_DROPOUT = 3000
MAX_MISORDER = 100


def count_lost(seqs: list) -> int:
    if not seqs:
        return 0

    max_seq = None        # 16-bit sequence number of the highest packet
    ext_max = None        # extended (wrap-corrected) number of the highest packet
    distinct = set()
    lowest = None
    highest = None

    for raw in seqs:
        s = raw % MOD
        if max_seq is None:
            max_seq = s
            ext_max = s
            ext = s
        else:
            fwd = (s - max_seq) % MOD
            if fwd < MAX_DROPOUT:
                ext = ext_max + fwd
                ext_max = ext
                max_seq = s
            else:
                behind = (max_seq - s) % MOD
                if 1 <= behind <= MAX_MISORDER:
                    ext = ext_max - behind
                else:
                    continue  # outside both windows: discard

        distinct.add(ext)
        if lowest is None or ext < lowest:
            lowest = ext
        if highest is None or ext > highest:
            highest = ext

    if not distinct:
        return 0
    expected = highest - lowest + 1
    return max(0, expected - len(distinct))
