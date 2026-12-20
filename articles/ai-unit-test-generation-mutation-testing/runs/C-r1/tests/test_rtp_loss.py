"""Unit + property tests for rtp_loss.count_lost (from spec/rtp_loss.md)."""
import random

import pytest
from hypothesis import given, strategies as st

from rtp_loss import count_lost


def test_empty():
    assert count_lost([]) == 0


def test_single_packet():
    assert count_lost([1234]) == 0


@pytest.mark.parametrize("seqs", [[0], [65535], [10, 11, 12, 13], [0, 1, 2]])
def test_contiguous_no_loss(seqs):
    assert count_lost(seqs) == 0


def test_single_gap():
    assert count_lost([1, 3]) == 1


def test_multiple_gaps():
    assert count_lost([10, 12, 15]) == 1 + 2


def test_large_gap_within_3000():
    assert count_lost([0, 2999]) == 2998


def test_returns_int():
    assert isinstance(count_lost([1, 3]), int)


# --- wrap-around -----------------------------------------------------------

def test_wrap_contiguous():
    assert count_lost([65534, 65535, 0, 1]) == 0


def test_wrap_with_loss_on_both_sides():
    # missing 65535 and 0
    assert count_lost([65534, 1]) == 2


def test_wrap_loss_before_wrap():
    assert count_lost([65533, 65535, 0]) == 1


def test_wrap_loss_after_wrap():
    assert count_lost([65535, 0, 2]) == 1


def test_wrap_big_forward_jump():
    # 65000 -> 100 is a forward jump of 636; ext 65000..65636
    assert count_lost([65000, 100]) == 636 - 1


def test_two_full_cycles_stepping_1000():
    seqs = [(i * 1000) % 65536 for i in range(140)]
    span = 139 * 1000 + 1
    assert count_lost(seqs) == span - 140


# --- reordering and duplicates --------------------------------------------

def test_reordered_no_loss():
    assert count_lost([1, 3, 2, 4]) == 0


def test_reordered_gap_filled_late():
    assert count_lost([1, 2, 5, 3, 4]) == 0


def test_reordered_gap_not_filled():
    assert count_lost([1, 2, 5, 3]) == 1


def test_duplicates_not_counted_as_extra():
    assert count_lost([5, 5, 5]) == 0
    assert count_lost([1, 2, 2, 3, 3, 3]) == 0


def test_duplicates_do_not_hide_loss():
    assert count_lost([1, 1, 1, 4, 4]) == 2


def test_never_negative_with_many_duplicates():
    assert count_lost([7] * 50) == 0


def test_reordered_across_wrap():
    # 65534 arrives after 0 (2 behind highest ext) -> reorder, not new cycle
    assert count_lost([65535, 0, 65534]) == 0


def test_reordered_across_wrap_with_loss():
    assert count_lost([65533, 0, 65534]) == 1  # 65535 missing


def test_duplicate_across_wrap():
    assert count_lost([65535, 0, 65535, 0, 1]) == 0


def test_late_packet_at_start_extends_lowest():
    # first seen 100, then 50 (50 behind, treated as reorder): range 50..100
    assert count_lost([100, 50]) == 51 - 2


def test_behind_by_exactly_100_is_reorder():
    assert count_lost([1000, 900]) == 101 - 2


# --- properties -------------------------------------------------------------

@st.composite
def ordered_with_losses(draw):
    start = draw(st.integers(0, 65535))
    n = draw(st.integers(2, 400))
    keep = draw(st.lists(st.booleans(), min_size=n, max_size=n))
    keep[0] = keep[-1] = True
    ext = [start + i for i, k in enumerate(keep) if k]
    dup = draw(st.lists(st.integers(0, 2), min_size=len(ext), max_size=len(ext)))
    arrivals = [e % 65536 for e, d in zip(ext, dup) for _ in range(1 + d)]
    return arrivals, n - len(ext)


@given(ordered_with_losses())
def test_prop_in_order_with_gaps_and_duplicates(case):
    arrivals, expected = case
    assert count_lost(arrivals) == expected


@given(st.integers(0, 65535), st.integers(1, 300))
def test_prop_contiguous_any_start_no_loss(start, n):
    assert count_lost([(start + i) % 65536 for i in range(n)]) == 0


@given(st.lists(st.integers(0, 65535), max_size=60))
def test_prop_never_negative(seqs):
    assert count_lost(seqs) >= 0


@given(st.integers(0, 65535), st.integers(5, 200), st.randoms(use_true_random=False))
def test_prop_local_shuffle_keeps_count(start, n, rnd):
    # Contiguous run, reordered only within small windows (<=10 << 100): no loss.
    seqs = [(start + i) % 65536 for i in range(n)]
    for i in range(0, n, 10):
        w = seqs[i:i + 10]
        rnd.shuffle(w)
        seqs[i:i + 10] = w
    assert count_lost(seqs) == 0
