"""Tests for rtp_loss.count_lost (spec/rtp_loss.md)."""
import random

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


def test_duplicates_do_not_reduce_loss_or_count_as_received_twice():
    assert count_lost([1, 2, 2, 2, 4]) == 1
    assert count_lost([7, 7, 7]) == 0


def test_reordering_without_loss():
    assert count_lost([10, 12, 11, 14, 13]) == 0


def test_reordered_late_packet_fills_gap():
    assert count_lost([10, 11, 13, 14, 12]) == 0


def test_wrap_around_no_loss():
    assert count_lost([65533, 65534, 65535, 0, 1, 2]) == 0


def test_wrap_around_with_loss():
    # 65535 and 1 missing
    assert count_lost([65533, 65534, 0, 2]) == 2


def test_forward_jump_across_wrap():
    # 65530 -> 5 is a forward jump of 11 (< 3000): 10 packets lost
    assert count_lost([65530, 5]) == 10


def test_reordered_packet_just_before_wrap():
    # 65535 arrives after 0: treated as reordered, not as a new cycle
    assert count_lost([65534, 0, 65535, 1]) == 0


def test_duplicate_across_wrap():
    assert count_lost([65535, 0, 65535, 0, 1]) == 0


def test_multiple_wraps():
    seqs = [(i % 65536) for i in range(0, 3 * 65536, 1000)]
    # step 1000 -> 999 lost between each consecutive pair
    expected = (len(seqs) - 1) * 999
    assert count_lost(seqs) == expected


def test_never_negative():
    assert count_lost([5, 5, 5, 5]) >= 0
    assert count_lost([65535, 0, 0, 65535]) >= 0


def test_long_stream_wrapping_many_times_with_known_drops():
    rnd = random.Random(42)
    ext = list(range(60000, 60000 + 200000))
    dropped = set(rnd.sample(ext[1:-1], 500))
    received = [e % 65536 for e in ext if e not in dropped]
    assert count_lost(received) == 500


# --- property-based ---------------------------------------------------------

@st.composite
def stream(draw):
    """Extended-seq stream with drops, small reorders (<100) and duplicates."""
    start = draw(st.integers(0, 65535))
    length = draw(st.integers(2, 400))
    ext = list(range(start, start + length))
    keep_mask = draw(st.lists(st.booleans(), min_size=length - 2, max_size=length - 2))
    kept = [ext[0]] + [e for e, k in zip(ext[1:-1], keep_mask) if k] + [ext[-1]]
    lost = length - len(kept)
    # local reordering: swap adjacent elements (displacement stays tiny)
    arrival = list(kept)
    swaps = draw(st.lists(st.integers(0, max(0, len(arrival) - 2)), max_size=20))
    for i in swaps:
        # keep the first packet first so the "highest seen" baseline is sane
        if i >= 1:
            arrival[i], arrival[i + 1] = arrival[i + 1], arrival[i]
    dups = draw(st.lists(st.integers(0, len(arrival) - 1), max_size=10))
    for i in dups:
        arrival.insert(i + 1, arrival[i])
    return [e % 65536 for e in arrival], lost


@given(stream())
def test_property_known_loss_with_wrap_reorder_and_dups(case):
    seqs, lost = case
    assert count_lost(seqs) == lost


@given(st.lists(st.integers(0, 65535), max_size=200))
def test_property_never_negative_and_int(seqs):
    r = count_lost(seqs)
    assert isinstance(r, int)
    assert r >= 0


@given(st.integers(0, 65535), st.integers(1, 2000))
def test_property_in_order_run_has_no_loss(start, n):
    assert count_lost([(start + i) % 65536 for i in range(n)]) == 0


@given(st.lists(st.integers(0, 65535), min_size=1, max_size=50))
def test_property_duplicating_whole_stream_is_harmless(seqs):
    doubled = [s for s in seqs for _ in (0, 1)]
    assert count_lost(doubled) == count_lost(seqs)
