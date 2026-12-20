"""Tests for rtp_loss.count_lost: number of RTP packets missing from a capture."""
import random

import pytest
from hypothesis import given, strategies as st

from rtp_loss import count_lost


class TestBasics:
    def test_empty_input_has_no_loss(self):
        assert count_lost([]) == 0

    def test_single_packet_has_no_loss(self):
        assert count_lost([1234]) == 0

    def test_contiguous_sequence_has_no_loss(self):
        assert count_lost(list(range(100, 200))) == 0

    def test_single_gap(self):
        assert count_lost([1, 2, 4, 5]) == 1

    def test_multiple_gaps(self):
        assert count_lost([10, 13, 14, 20]) == 2 + 5

    def test_reordered_packets_are_not_loss(self):
        assert count_lost([5, 3, 4, 1, 2]) == 0

    def test_duplicates_are_not_counted_as_received_twice(self):
        assert count_lost([1, 1, 2, 2, 4]) == 1

    def test_accepts_tuple(self):
        assert count_lost((1, 3)) == 1


class TestSequenceWraparound:
    """RTP sequence numbers are 16-bit (RFC 3550) and wrap from 65535 to 0."""

    def test_wrap_without_loss(self):
        assert count_lost([65534, 65535, 0, 1]) == 0

    def test_wrap_with_one_lost_packet(self):
        # 65535 is missing
        assert count_lost([65533, 65534, 0, 1]) == 1

    def test_wrap_with_loss_after_zero(self):
        # 0 is missing
        assert count_lost([65535, 1, 2]) == 1


@given(
    start=st.integers(min_value=0, max_value=60000),
    length=st.integers(min_value=2, max_value=500),
    data=st.data(),
)
def test_loss_equals_number_of_removed_interior_packets(start, length, data):
    seqs = list(range(start, start + length))
    seqs = [s for s in seqs if s <= 65535]
    interior = seqs[1:-1]
    removed = data.draw(st.sets(st.sampled_from(interior)) if interior else st.just(set()))
    kept = [s for s in seqs if s not in removed]
    assert count_lost(kept) == len(removed)


@given(st.lists(st.integers(min_value=0, max_value=30000), min_size=1, max_size=200), st.randoms())
def test_order_and_duplicates_do_not_change_result(seqs, rnd):
    shuffled = list(seqs) + list(seqs[: len(seqs) // 2])
    rnd.shuffle(shuffled)
    assert count_lost(shuffled) == count_lost(seqs)


@given(st.lists(st.integers(min_value=0, max_value=30000), max_size=200))
def test_result_is_never_negative(seqs):
    assert count_lost(seqs) >= 0
