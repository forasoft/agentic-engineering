def run(f):
    cases = [
        ([], 0, "empty list"),
        ([5], 0, "single packet"),
        ([1, 2, 3, 4, 5], 0, "in-order no loss"),
        ([1, 2, 4, 5], 1, "one gap"),
        ([65534, 65535, 0, 1], 0, "wrap no loss"),
        ([65534, 1], 2, "wrap with loss of 65535 and 0"),
        ([65530, 65535, 3], 7, "loss spanning wrap"),
        ([10, 10, 10, 12], 1, "duplicates plus one gap"),
        ([7, 7, 7], 0, "all duplicates, never negative"),
        ([10, 13, 11], 1, "reordered with a gap at 12"),
        ([65535, 1, 0, 2], 0, "reordered across wrap"),
        ([65535, 0, 65534], 0, "late packet from before wrap is not a new cycle"),
        ([100, 50, 101], 49, "packet behind first extends the low end"),
    ]
    for seqs, want, name in cases:
        got = f(list(seqs))
        if got != want:
            raise AssertionError("%s: %r expected %r got %r" % (name, seqs, want, got))
