from mediakit.freeze import detect_freezes


def test_no_freeze():
    frames = [(i * 3000, bytes([(i * 10) % 256]) * 64) for i in range(30)]
    assert detect_freezes(frames) == []
