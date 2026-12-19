def _s(ts, rec, lost, b, j):
    return {"timestamp": ts, "packetsReceived": rec, "packetsLost": lost,
            "bytesReceived": b, "jitter": j}


def run(f):
    cases = [
        ("normal", _s(1000, 100, 0, 10000, 0.01), _s(3000, 190, 10, 60000, 0.0123),
         (10.0, 12.3, 200.0)),
        ("no loss", _s(0, 0, 0, 0, 0.0), _s(1000, 50, 0, 125000, 0.0034),
         (0.0, 3.4, 1000.0)),
        ("loss rounding 1/3", _s(0, 0, 0, 0, 0.0), _s(1000, 2, 1, 1000, 0.0),
         (33.33, 0.0, 8.0)),
        ("loss rounding 2/3", _s(0, 10, 4, 0, 0.001), _s(1000, 11, 6, 0, 0.001),
         (66.67, 1.0, 0.0)),
        ("negative lost delta clamped", _s(0, 100, 10, 0, 0.0), _s(1000, 200, 5, 12500, 0.0),
         (0.0, 0.0, 100.0)),
        ("nothing changed", _s(5000, 300, 7, 4000, 0.002), _s(6000, 300, 7, 4000, 0.002),
         (0.0, 2.0, 0.0)),
        ("negative lost delta, no received", _s(0, 50, 10, 0, 0.0), _s(1000, 50, 5, 0, 0.0),
         (0.0, 0.0, 0.0)),
        ("all lost", _s(0, 10, 0, 0, 0.0), _s(1000, 10, 5, 0, 0.0),
         (100.0, 0.0, 0.0)),
        ("zero dt", _s(1000, 0, 0, 0, 0.0), _s(1000, 90, 10, 50000, 0.005),
         (10.0, 5.0, 0.0)),
        ("negative dt", _s(2000, 0, 0, 0, 0.0), _s(1000, 10, 0, 50000, 0.005),
         (0.0, 5.0, 0.0)),
        ("bitrate rounding", _s(0, 0, 0, 0, 0.0), _s(300, 1, 0, 1000, 0.0),
         (0.0, 0.0, 26.7)),
    ]
    for name, p, c, (loss, jit, br) in cases:
        r = f(dict(p), dict(c))
        assert isinstance(r, dict) and set(r) == {"loss_pct", "jitter_ms", "bitrate_kbps"}, \
            f"{name}: bad keys {r!r}"
        for k, exp in (("loss_pct", loss), ("jitter_ms", jit), ("bitrate_kbps", br)):
            assert abs(r[k] - exp) < 1e-9, f"{name}: {k} expected {exp}, got {r[k]}"
