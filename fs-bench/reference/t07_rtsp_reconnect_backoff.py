import random


def reconnect_delays(attempts, base, cap, jitter, seed):
    rng = random.Random(seed)
    out = []
    for n in range(max(0, attempts)):
        raw = min(cap, base * 2 ** n)
        r = rng.uniform(-1, 1)
        out.append(round(min(cap, max(0.0, raw * (1 + jitter * r))), 3))
    return out
