import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from _common import main, eq, close

def cases(f):
    d = [6.0, 6.0, 4.5]
    eq(f(0, d), 0, "start")
    eq(f(5.999, d), 0, "inside first")
    eq(f(6.0, d), 1, "boundary belongs to next segment")
    eq(f(12.0, d), 2, "second boundary")
    eq(f(16.4, d), 2, "inside last")
    eq(f(16.5, d), None, "end is outside")
    eq(f(-0.1, d), None, "negative")
    eq(f(1.0, []), None, "empty")
    tenths = [0.1] * 10
    eq(f(0.3, tenths), 3, "float boundary 0.3")
    eq(f(0.7, tenths), 7, "float boundary 0.7")


main("segment_for_time", cases)
