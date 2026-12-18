import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from _common import main, eq, close
import random


def expected(attempts, base, cap, jitter, seed):
    rng = random.Random(seed)
    out = []
    for n in range(max(0, attempts)):
        raw = min(cap, base * 2 ** n)
        r = rng.uniform(-1, 1)
        out.append(round(min(cap, max(0.0, raw * (1 + jitter * r))), 3))
    return out


def cases(f):
    for args in ((8, 0.5, 30.0, 0.2, 42), (12, 1.0, 60.0, 0.5, 7), (5, 2.0, 5.0, 1.5, 1), (0, 1.0, 10.0, 0.1, 3)):
        got = f(*args)
        assert isinstance(got, list), "must return a list"
        want = expected(*args)
        eq(len(got), len(want), "length %r" % (args,))
        for i, (g, w) in enumerate(zip(got, want)):
            close(g, w, 0.0015, "delay[%d] for %r" % (i, args))


main("reconnect_delays", cases)
