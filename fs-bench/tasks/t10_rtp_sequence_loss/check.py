import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from _common import main, eq, close

def cases(f):
    eq(f([]), 0, "empty")
    eq(f([10, 11, 12, 13]), 0, "no loss")
    eq(f([10, 11, 13, 16]), 3, "simple gaps")
    eq(f([65533, 65534, 65535, 0, 1, 2]), 0, "clean wraparound")
    eq(f([65533, 65535, 1, 2]), 2, "loss across wrap")
    eq(f([65534, 0, 65535, 1, 1, 2]), 0, "reordered and duplicate around wrap")
    eq(f([100, 102, 101, 101, 105]), 2, "reorder + dup + gap")
    seq = [(60000 + i) % 65536 for i in range(12000) if i % 100 != 0 or i == 0]
    eq(f(seq), 119, "long run with periodic loss across wrap")


main("count_lost", cases)
