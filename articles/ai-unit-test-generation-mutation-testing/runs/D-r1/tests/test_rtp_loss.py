"""Tests for rtp_loss.count_lost: number of RTP packets missing from a received sequence."""
import random

import pytest
from hypothesis import given, strategies as st

from rtp_loss import count_lost


def test_empty_input_has_no_loss():
    assert count_lost([]) == 0


def test_single_packet_has_no_loss():
    assert count_lost([1234]) == 0


def test_contiguous_sequence_has_no_loss():
    assert count_lost(list(range(100, 200))) == 0


def test_single_gap():
    assert count_lost([1, 2, 4, 5]) == 1


def test_multiple_gaps():
    assert count_lost([10, 13, 14, 20]) == 2 + 5


def test_reordering_does_not_count_as_loss():
    assert count_lost([5, 3, 4, 7, 6]) == 0


def test_duplicates_do_not_hide_loss():
    # 1,1,3: packet 2 is missing; the duplicate must not be counted as "received 2".
    assert count_lost([1, 1, 3]) == 1


def test_duplicates_alone_are_not_loss():
    assert count_lost([7, 7, 7, 8]) == 0


def test_accepts_any_iterable_order_of_tuple():
    assert count_lost((3, 1)) == 1


# RTP sequence numbers are 16-bit and wrap from 65535 to 0 (RFC 3550 §5.1).
def test_wraparound_without_loss():
    assert count_lost([65534, 65535, 0, 1]) == 0


def test_wraparound_with_loss():
    assert count_lost([65534, 65535, 1, 2]) == 1


@given(st.lists(st.integers(min_value=0, max_value=60000), min_size=1, max_size=200))
def test_loss_is_never_negative_and_bounded_by_span(seqs):
    lost = count_lost(seqs)
    assert 0 <= lost <= max(seqs) - min(seqs)


@given(st.integers(min_value=0, max_value=60000), st.integers(min_value=1, max_value=500), st.data())
def test_removing_k_inner_packets_reports_k(start, length, data):
    full = list(range(start, start + length + 2))
    inner = full[1:-1]
    removed = data.draw(st.lists(st.sampled_from(inner), unique=True, max_size=len(inner))) if inner else []
    received = [s for s in full if s not in set(removed)]
    random.Random(0).shuffle(received)
    assert count_lost(received) == len(removed)


@given(st.lists(st.integers(min_value=0, max_value=60000), min_size=1, max_size=100))
def test_order_and_duplication_invariant(seqs):
    assert count_lost(seqs) == count_lost(sorted(seqs) + seqs[:3])
