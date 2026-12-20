from mediakit.jitter import interarrival_jitter_us


def test_zero_jitter():
    pk = [(i * 20_000, i * 960) for i in range(50)]
    assert interarrival_jitter_us(pk, 48_000) == 0
