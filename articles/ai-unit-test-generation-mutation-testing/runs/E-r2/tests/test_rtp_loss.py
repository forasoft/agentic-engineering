import pytest
from hypothesis import given, strategies as st

from rtp_loss import count_lost


def test_empty():
    assert count_lost([]) == 0


def test_single_packet():
    assert count_lost([1234]) == 0


def test_in_order_no_loss():
    assert count_lost(list(range(100, 200))) == 0


def test_simple_gap():
    assert count_lost([1, 2, 5, 6]) == 2


def test_reordered_not_lost():
    assert count_lost([1, 3, 2, 4]) == 0


def test_duplicates_not_counted_and_never_negative():
    assert count_lost([1, 1, 2, 2, 2, 3]) == 0
    assert count_lost([7, 7, 7]) == 0


def test_late_packet_fills_gap():
    assert count_lost([10, 11, 13, 14, 12]) == 0


def test_wrap_no_loss():
    assert count_lost([65533, 65534, 65535, 0, 1, 2]) == 0


def test_wrap_with_loss():
    # 65535 and 0 missing
    assert count_lost([65533, 65534, 1, 2]) == 2


def test_forward_jump_across_wrap_within_dropout():
    # 65500 -> 10 is a forward jump of 46 (lost 45)
    assert count_lost([65500, 10]) == 45


def test_reordered_across_wrap():
    # 65535 arrives after 0 and 1: reordered from previous cycle, not a new cycle
    assert count_lost([65534, 0, 1, 65535, 2]) == 0


def test_reordered_after_wrap_with_loss_before_wrap():
    assert count_lost([65530, 2, 65535, 3]) == 6  # missing 65531..65534, 0, 1


def test_reorder_up_to_100_behind_is_not_new_cycle():
    seqs = list(range(1000, 1101)) + [1000]  # duplicate 100 behind
    assert count_lost(seqs) == 0
    assert count_lost([1100, 1000]) == 99


def test_multiple_wraps():
    seqs = [i % 65536 for i in range(0, 3 * 65536, 2)]  # every other packet, three cycles
    assert count_lost(seqs) == len(seqs) - 1


def test_starting_near_wrap_with_earlier_packet_after_wrap_boundary():
    # first packet 2, then 65534 which is 4 behind (previous cycle)
    assert count_lost([2, 65534, 0, 1]) == 1  # 65535 missing


@given(start=st.integers(0, 65535),
       length=st.integers(1, 3000),
       data=st.data())
def test_property_loss_matches_dropped_count(start, length, data):
    """Drop a random subset (keeping first and last), lightly shuffle and duplicate;
    the loss count must equal the number of dropped packets."""
    ext = list(range(start, start + length))
    keep = [ext[0]] + [e for e in ext[1:-1] if data.draw(st.booleans(), label="keep")] \
        + ([ext[-1]] if length > 1 else [])
    dropped = length - len(keep)
    # local reordering: swap adjacent pairs (displacement small, << 100)
    arrival = keep[:]
    for i in range(1, len(arrival) - 1):
        if data.draw(st.integers(0, 9), label="swap") == 0:
            arrival[i], arrival[i + 1] = arrival[i + 1], arrival[i]
    # duplicates
    if arrival and data.draw(st.booleans(), label="dup"):
        arrival.append(arrival[-1])
    assert count_lost([e % 65536 for e in arrival]) == dropped


@given(st.lists(st.integers(0, 65535), max_size=50))
def test_never_negative(seqs):
    assert count_lost(seqs) >= 0
