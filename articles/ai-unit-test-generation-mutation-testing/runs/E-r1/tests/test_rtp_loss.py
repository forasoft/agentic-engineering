import pytest
from hypothesis import given, strategies as st

from rtp_loss import count_lost


def test_empty_and_single():
    assert count_lost([]) == 0
    assert count_lost([42]) == 0


def test_in_order_no_loss():
    assert count_lost(list(range(100, 200))) == 0


def test_simple_gap():
    assert count_lost([1, 2, 5, 6]) == 2


def test_reordering_is_not_loss():
    assert count_lost([1, 3, 2, 4]) == 0


def test_duplicates_are_not_counted_twice():
    assert count_lost([1, 2, 2, 3, 3, 3]) == 0
    assert count_lost([1, 1, 4]) == 2  # never negative from duplicates


def test_wraparound_no_loss():
    assert count_lost([65533, 65534, 65535, 0, 1, 2]) == 0


def test_wraparound_with_loss():
    assert count_lost([65534, 65535, 1, 2]) == 1  # 0 missing
    assert count_lost([65530, 5]) == 10            # 65531..65535, 0..4


def test_reordered_across_wrap():
    # 65535 arrives after the wrap: belongs to the previous cycle.
    assert count_lost([65534, 0, 65535, 1]) == 0
    assert count_lost([0, 65535, 1]) == 0  # first packet already past the wrap


def test_late_duplicate_across_wrap():
    assert count_lost([65535, 0, 1, 65535, 2]) == 0


def test_multiple_wraps():
    seqs = [(i * 1000) % 65536 for i in range(200)]  # 199 forward jumps of 1000
    assert count_lost(seqs) == 199 * 999


def test_packet_within_misorder_window_is_reorder_not_new_cycle():
    # 50 behind the highest: a late packet, not a forward jump of ~65k.
    assert count_lost([1000, 1001, 951]) == 1001 - 951 + 1 - 3


@pytest.mark.parametrize("bad", [-1, 65536, 1.5, "3", None, True])
def test_invalid_input_raises(bad):
    with pytest.raises(ValueError):
        count_lost([1, bad])


@given(start=st.integers(0, 65535), length=st.integers(1, 3000), data=st.data())
def test_property_loss_matches_dropped_count(start, length, data):
    """Drop some packets from a contiguous (possibly wrapping) run; keep first and last."""
    run = [(start + i) % 65536 for i in range(length)]
    if length > 2:
        drop = data.draw(st.sets(st.integers(1, length - 2), max_size=length - 2))
    else:
        drop = set()
    received = [s for i, s in enumerate(run) if i not in drop]
    assert count_lost(received) == len(drop)


@given(start=st.integers(0, 65535), length=st.integers(2, 500), data=st.data())
def test_property_local_shuffle_and_duplicates_do_not_change_result(start, length, data):
    run = [(start + i) % 65536 for i in range(length)]
    # Swap adjacent pairs (small reordering, well within 100) and add duplicates.
    shuffled = list(run)
    for i in data.draw(st.lists(st.integers(0, length - 2), max_size=20)):
        shuffled[i], shuffled[i + 1] = shuffled[i + 1], shuffled[i]
    dups = data.draw(st.lists(st.sampled_from(run), max_size=10))
    # Insert duplicates right after their original to stay within the window.
    out = []
    for s in shuffled:
        out.append(s)
        out.extend(d for d in dups if d == s)
    assert count_lost(out) == 0


@given(st.lists(st.integers(0, 65535), max_size=200))
def test_property_never_negative(seqs):
    assert count_lost(seqs) >= 0
