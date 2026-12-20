"""Tests for rtp_loss.count_lost (spec/rtp_loss.md)."""
import pytest
from hypothesis import given, assume, strategies as st

from rtp_loss import count_lost


def test_empty_list():
    assert count_lost([]) == 0


def test_single_packet():
    assert count_lost([1234]) == 0


def test_contiguous_no_loss():
    assert count_lost(list(range(100, 200))) == 0


def test_simple_gap():
    assert count_lost([1, 2, 5, 6]) == 2


def test_duplicates_do_not_reduce_loss():
    assert count_lost([1, 1, 2, 2, 4, 4]) == 1


def test_duplicates_only():
    assert count_lost([7, 7, 7]) == 0


def test_reordered_no_loss():
    assert count_lost([1, 3, 2, 5, 4]) == 0


def test_reordered_with_loss():
    assert count_lost([10, 12, 11, 15]) == 2


def test_first_packet_is_not_the_lowest():
    # Late packet below the first one extends the range downward.
    assert count_lost([10, 11, 8]) == 1


# --- wraparound ------------------------------------------------------------------

def test_wrap_no_loss():
    assert count_lost([65533, 65534, 65535, 0, 1, 2]) == 0


def test_wrap_with_loss_across_boundary():
    # 65535 and 0 are missing.
    assert count_lost([65533, 65534, 1, 2]) == 2


def test_wrap_with_reordering_across_boundary():
    assert count_lost([65534, 0, 65535, 1]) == 0


def test_late_packet_from_previous_cycle_after_wrap():
    # 65535 arrives after 0 and 1: reordered, not a new cycle.
    assert count_lost([65534, 0, 1, 65535, 2]) == 0


def test_duplicate_across_wrap():
    assert count_lost([65535, 0, 65535, 0, 1]) == 0


def test_multiple_wraps():
    seqs = [(40000 + i * 1000) % 65536 for i in range(200)]  # ~3 full cycles, step 1000
    # each step of 1000 loses 999 packets
    assert count_lost(seqs) == 199 * 999


def test_long_contiguous_stream_spanning_several_cycles():
    seqs = [i % 65536 for i in range(65000, 65000 + 3 * 65536)]
    assert count_lost(seqs) == 0


def test_forward_jump_within_3000_counts_as_loss():
    assert count_lost([100, 2100]) == 1999


def test_jump_just_below_wrap_counts_as_forward():
    # 65000 -> 500 is a forward jump of 1036 across the wrap
    assert count_lost([65000, 500]) == 1035


@given(
    start=st.integers(0, 65535),
    length=st.integers(1, 400),
    data=st.data(),
)
def test_property_dropped_interior_packets_are_counted(start, length, data):
    ext = list(range(start, start + length))
    interior = ext[1:-1]
    dropped = set(data.draw(st.lists(st.sampled_from(interior), unique=True), label="dropped")) if interior else set()
    received = [e for e in ext if e not in dropped]
    assert count_lost([e % 65536 for e in received]) == len(dropped)


@given(
    start=st.integers(0, 65535),
    length=st.integers(1, 300),
    data=st.data(),
)
def test_property_small_reorder_and_duplication_do_not_create_loss(start, length, data):
    ext = list(range(start, start + length))
    # swap neighbours within a small window (well under 100 packets of reorder)
    arrival = ext[:]
    swaps = data.draw(st.lists(st.integers(0, max(0, length - 2)), max_size=50), label="swaps")
    for i in swaps:
        if i + 1 < length:
            arrival[i], arrival[i + 1] = arrival[i + 1], arrival[i]
    dups = data.draw(st.lists(st.integers(0, length - 1), max_size=20), label="dups")
    for i in dups:
        arrival.insert(i + 1, arrival[i])
    assert count_lost([e % 65536 for e in arrival]) == 0


@given(st.lists(st.integers(0, 65535), max_size=200))
def test_property_never_negative(seqs):
    assert count_lost(seqs) >= 0


@given(st.integers(0, 65535), st.lists(st.integers(0, 99), min_size=1, max_size=200))
def test_property_matches_set_formula_within_reorder_window(base, offsets):
    # All packets lie within 100 of each other, so every late packet is a
    # reorder/duplicate and loss is simply range size minus distinct count.
    seqs = [(base + o) % 65536 for o in offsets]
    expected = max(offsets) - min(offsets) + 1 - len(set(offsets))
    assert count_lost(seqs) == expected


def test_does_not_mutate_input():
    seqs = [3, 1, 2]
    count_lost(seqs)
    assert seqs == [3, 1, 2]
