from mediakit.rtp import seq_delta, ts_delta, ts_to_us


def test_seq_wrap():
    assert seq_delta(65535, 0) == 1
    assert seq_delta(0, 65535) == -1


def test_ts_wrap():
    assert ts_delta(0xFFFFFF00, 0x100) == 0x200


def test_ts_to_us():
    assert ts_to_us(960, 48_000) == 20_000
    assert ts_to_us(3000, 90_000) == 33_333
