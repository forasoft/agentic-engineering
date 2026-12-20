"""Tests for rtp_loss.count_lost (see spec/rtp_loss.md)."""
import os
import random
import sys

import pytest
from hypothesis import given, strategies as st

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from rtp_loss import count_lost  # noqa: E402


# --- trivial inputs -------------------------------------------------------------

def test_empty_list_is_zero():
    assert count_lost([]) == 0


@pytest.mark.parametrize("seq", [0, 1, 1000, 65535])
def test_single_packet_is_zero(seq):
    assert count_lost([seq]) == 0


# --- no wrap --------------------------------------------------------------------

def test_contiguous_sequence_no_loss():
    assert count_lost(list(range(100, 200))) == 0


def test_single_gap():
    assert count_lost([10, 11, 13, 14]) == 1


def test_multiple_gaps():
    assert count_lost([1, 2, 5, 6, 10]) == 5  # 3,4,7,8,9


def test_reordered_packets_are_not_loss():
    assert count_lost([10, 12, 11, 13]) == 0


def test_first_packet_need_not_be_lowest():
    assert count_lost([5, 3, 4]) == 0
    assert count_lost([5, 3]) == 1


def test_duplicates_are_not_counted_twice():
    assert count_lost([1, 1, 2, 2, 3]) == 0
    assert count_lost([1, 1, 3, 3]) == 1


def test_late_packet_fills_gap():
    assert count_lost([1, 2, 4, 5, 3]) == 0


def test_forward_jump_within_dropout_window():
    assert count_lost([100, 2100]) == 1999


# --- wrap-around ------------------------------------------------------------------

def test_wrap_without_loss():
    assert count_lost([65534, 65535, 0, 1]) == 0


def test_wrap_with_loss_across_boundary():
    assert count_lost([65535, 2]) == 2  # 0 and 1 lost


def test_wrap_with_loss_before_boundary():
    assert count_lost([65532, 65535, 0]) == 2  # 65533, 65534 lost


def test_reordered_packet_after_wrap_is_not_new_cycle():
    # 0 arrives after 1 (already wrapped): it is 1 behind, i.e. reordered
    assert count_lost([65535, 1, 0]) == 0


def test_old_cycle_packet_arriving_after_wrap():
    # 65533 arrives after the stream wrapped to 2; it belongs to the old cycle
    assert count_lost([65530, 2, 65533]) == 6  # range 65530..65538 (9) - 3


def test_duplicate_across_wrap():
    assert count_lost([65535, 0, 65535, 0, 1]) == 0


def test_large_forward_jump_across_wrap():
    # 65000 -> 1000 is a forward jump of 1536 (< 3000) across the wrap
    assert count_lost([65000, 1000]) == 1535


def test_multiple_wraps():
    seqs = [i % 65536 for i in range(0, 3 * 65536, 1000)]
    # extended range 0..196000 in steps of 1000: 197 received
    assert count_lost(seqs) == 196001 - 197


def test_long_stream_through_wrap_no_loss():
    seqs = [(60000 + i) % 65536 for i in range(20000)]
    assert count_lost(seqs) == 0


def test_result_is_never_negative():
    assert count_lost([7, 7, 7, 7]) == 0


# --- properties -------------------------------------------------------------------

@st.composite
def rtp_stream(draw):
    """Packets of a stream with drops, local reordering (< 100) and duplicates.

    The first packet sent is always received first so the lowest extended
    sequence number is unambiguous.  Returns (seqs, expected_lost).
    """
    start = draw(st.integers(min_value=0, max_value=65535))
    n = draw(st.integers(min_value=1, max_value=600))
    received = [0] + [
        i for i in range(1, n) if not draw(st.booleans()) or draw(st.booleans())
    ]  # ~25% loss
    seed = draw(st.integers(min_value=0, max_value=2**32 - 1))
    rnd = random.Random(seed)
    # local reordering: sort by index + jitter (jitter < 50 => displacement < 100)
    tail = sorted(received[1:], key=lambda i: i + rnd.uniform(0, 49))
    order = [0] + tail
    dups = [rnd.choice(order) for _ in range(rnd.randint(0, 10))]
    for d in dups:
        first = order.index(d)
        pos = rnd.randint(first + 1, min(first + 10, len(order)))  # stays < 100 behind
        order.insert(pos, d)
    seqs = [(start + i) % 65536 for i in order]
    highest = max(received)
    expected = (highest + 1) - len(set(received))
    return seqs, expected


@given(rtp_stream())
def test_property_matches_reference(stream):
    seqs, expected = stream
    assert count_lost(seqs) == expected


@given(st.integers(min_value=0, max_value=65535), st.integers(min_value=1, max_value=2000))
def test_property_contiguous_stream_has_no_loss(start, n):
    assert count_lost([(start + i) % 65536 for i in range(n)]) == 0


@given(st.lists(st.integers(min_value=0, max_value=65535), max_size=50))
def test_property_never_negative(seqs):
    assert count_lost(seqs) >= 0
