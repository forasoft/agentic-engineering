def run(f):
    cases = [
        (([10, 10, 10], 0), 0, "t=0 -> first segment"),
        (([10, 10, 10], 9.999), 0, "just before boundary stays in segment 0"),
        (([10, 10, 10], 10), 1, "exact boundary belongs to next segment"),
        (([10, 10, 10], 29.999), 2, "just before end -> last segment"),
        (([10, 10, 10], 30), None, "t == total -> None"),
        (([10, 10, 10], -0.001), None, "negative t -> None"),
        (([], 0), None, "empty durations -> None"),
        (([0.1, 0.2, 0.3], 0.3), 2, "0.3 boundary despite float accumulation"),
        (([0.1, 0.2, 0.3], 0.1 + 0.2), 2, "0.30000000000000004 rounds to 300ms"),
        (([0.1, 0.2, 0.3], 0.6), None, "t == total 0.6 -> None"),
        (([5, 0, 5], 5), 2, "zero-length segment is skipped"),
        (([10, 10, 10], 9.9996), 1, "t rounds to 10000ms -> segment 1"),
    ]
    for (args, exp, msg) in cases:
        got = f(args[1], list(args[0]))
        if got != exp:
            raise AssertionError("%s: f(%r, %r) = %r, expected %r" % (msg, args[1], args[0], got, exp))
