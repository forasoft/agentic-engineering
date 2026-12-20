"""Unit tests for rtp_loss.count_lost (RTP 16-bit sequence numbers, RFC 3550)."""
import pytest
from hypothesis import given, strategies as st

from rtp_loss import count_lost


@pytest.mark.parametrize("seqs", [[], (), [5], [0], [65535]])
def test_empty_or_single_packet_has_no_loss(seqs):
    assert count_lost(seqs) == 0


def test_contiguous_sequence():
    assert count_lost([10, 11, 12, 13]) == 0


def test_single_gap():
    assert count_lost([1, 2, 4, 5]) == 1


def test_multiple_gaps():
    assert count_lost([100, 103, 104, 110]) == 7


def test_reordered_packets_are_not_loss():
    assert count_lost([3, 1, 2, 5, 4]) == 0


def test_duplicates_are_not_counted_as_received_twice():
    assert count_lost([1, 1, 2, 2, 4]) == 1


def test_accepts_any_iterable_of_ints():
    assert count_lost(range(1000, 1010)) == 0
    assert count_lost((1, 3)) == 1


def test_input_list_is_not_mutated():
    seqs = [5, 3, 9]
    count_lost(seqs)
    assert seqs == [5, 3, 9]


# ---- 16-bit wraparound (RFC 3550 sequence numbers wrap 65535 -> 0) ----

def test_wraparound_without_loss():
    assert count_lost([65533, 65534, 65535, 0, 1, 2]) == 0


def test_wraparound_with_loss():
    # 65535 and 1 are missing.
    assert count_lost([65533, 65534, 0, 2]) == 2


# ---- Property-based ----

@given(
    start=st.integers(0, 60000),
    length=st.integers(1, 500),
    data=st.data(),
)
def test_removing_k_inner_packets_loses_k(start, length, data):
    full = list(range(start, start + length))
    inner = full[1:-1]
    dropped = data.draw(st.sets(st.sampled_from(inner), max_size=len(inner)) if inner else st.just(set()))
    received = [s for s in full if s not in dropped]
    received = data.draw(st.permutations(received))
    assert count_lost(received) == len(dropped)


@given(st.lists(st.integers(0, 65535), max_size=200))
def test_loss_is_non_negative(seqs):
    assert count_lost(seqs) >= 0


@given(start=st.integers(0, 65535), length=st.integers(1, 2000))
def test_contiguous_stream_across_wrap_has_no_loss(start, length):
    seqs = [(start + i) % 65536 for i in range(length)]
    assert count_lost(seqs) == 0
