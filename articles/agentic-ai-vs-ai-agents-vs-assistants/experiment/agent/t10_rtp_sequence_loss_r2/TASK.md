Write a Python function `count_lost(seqs: list) -> int` that counts lost RTP packets from the 16-bit sequence numbers of received packets, in arrival order.

- Sequence numbers wrap from 65535 to 0. Track the extended (wrap-corrected) sequence number as in RFC 3550 Appendix A.1: a packet counts as a forward jump across the wrap if it is within 3000 of the highest sequence seen; packets up to 100 behind are treated as reordered or duplicate, not as a new cycle.
- Packets can arrive reordered and duplicated.
- lost = (highest extended sequence - lowest extended sequence + 1) - number of distinct extended sequence numbers received. Never negative.
- Return 0 for an empty list.

Standard library only.

Put your final function in solution.py in this directory (entrypoint: count_lost).
