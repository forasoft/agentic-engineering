"""Unit tests for rtp_loss.count_lost (see spec/rtp_loss.md)."""
import random

import pytest
from hypothesis import given, assume, strategies as st

from rtp_loss import count_lost

MOD = 1 << 16


def wrap(seqs):
    return [s % MOD for s in seqs]


# --- basic -----------------------------------------------------------------

def test_empty_list_returns_zero():
    assert count_lost([]) == 0


@pytest.mark.parametrize("seq", [0, 1, 1000, 65535])
def test_single_packet_no_loss(seq):
    assert count_lost([seq]) == 0


def test_in_order_no_loss():
    assert count_lost([100, 101, 102, 103, 104]) == 0


def test_single_gap():
    assert count_lost([1, 3]) == 1


def test_multiple_gaps():
    assert count_lost([10, 11, 14, 15, 20]) == 2 + 4


def test_returns_int():
    assert isinstance(count_lost([1, 2, 5]), int)


# --- duplicates and reordering ---------------------------------------------

def test_duplicates_do_not_count():
    assert count_lost([1, 1, 2, 2, 2, 3]) == 0


def test_duplicates_do_not_hide_loss():
    assert count_lost([1, 1, 1, 4]) == 2


def test_reordered_packets_no_loss():
    assert count_lost([1, 3, 2, 5, 4]) == 0


def test_late_packet_fills_gap():
    assert count_lost([10, 11, 13, 14, 12]) == 0


def test_late_packet_below_first_extends_range():
    # 5 arrives 6 behind highest: reordered, so range is 5..12, received {5,10,11,12}
    assert count_lost([10, 11, 5, 12]) == 4


def test_packet_100_behind_is_reordered():
    seqs = list(range(1000, 1100)) + [1000 - 1]  # highest 1099; 999 is exactly 100 behind
    assert count_lost(seqs) == 0


# --- wrap-around -----------------------------------------------------------

def test_wrap_in_order_no_loss():
    assert count_lost([65533, 65534, 65535, 0, 1, 2]) == 0


def test_wrap_with_loss_across_boundary():
    # missing 65535 and 0
    assert count_lost([65533, 65534, 1, 2]) == 2


def test_wrap_with_loss_just_after_boundary():
    assert count_lost([65535, 0, 3]) == 2


def test_reordered_across_wrap():
    assert count_lost([65534, 0, 65535, 1]) == 0


def test_duplicate_across_wrap():
    assert count_lost([65535, 0, 65535, 0, 1]) == 0


def test_forward_jump_within_3000_across_wrap():
    # 65000 -> 1000 is a forward jump of 2536 -> 2535 lost
    assert count_lost([65000, 1000]) == 2535


def test_reordered_packet_from_previous_cycle_after_start():
    # First packet 0, then 65535 is 1 behind (previous cycle), not a new cycle.
    assert count_lost([0, 65535]) == 0
    assert count_lost([1, 65534, 0, 65535]) == 0


def test_late_packet_after_wrap_is_not_new_cycle():
    # after wrapping to 5, a late 65530 (11 behind) must not add another cycle
    seqs = [65528, 65529, 65531, 65532, 65533, 65534, 65535, 0, 1, 2, 3, 4, 5, 65530]
    assert count_lost(seqs) == 0


def test_multiple_wraps_no_loss():
    seqs = wrap(range(60000, 60000 + 3 * MOD))
    assert count_lost(seqs) == 0


def test_multiple_wraps_with_known_loss():
    full = list(range(1000, 1000 + 2 * MOD + 500))
    rng = random.Random(1234)
    dropped = set()
    for i in range(1, len(full) - 60, 997):
        dropped.add(full[i + rng.randrange(0, 50)])
    received = [s for s in full if s not in dropped]
    assert count_lost(wrap(received)) == len(dropped)


def test_full_cycle_gap_inside_range_counts_full_cycles():
    # Steps of 2000 (all within 3000 forward) over more than one wrap.
    ext = list(range(0, 3 * MOD, 2000))
    expected = (ext[-1] - ext[0] + 1) - len(ext)
    assert count_lost(wrap(ext)) == expected


# --- properties --------------------------------------------------------------

@given(start=st.integers(0, MOD - 1), length=st.integers(1, 5000))
def test_property_consecutive_never_lost(start, length):
    assert count_lost(wrap(range(start, start + length))) == 0


@given(start=st.integers(0, MOD - 1), length=st.integers(3, 3000), data=st.data())
def test_property_drop_interior_packets(start, length, data):
    ext = list(range(start, start + length))
    interior = ext[1:-1]
    drop = data.draw(st.sets(st.sampled_from(interior), max_size=min(len(interior), 50)))
    # keep gaps small enough to always be within the 3000 forward window
    received = [s for s in ext if s not in drop]
    assert count_lost(wrap(received)) == len(drop)


@given(start=st.integers(0, MOD - 1), length=st.integers(2, 2000), data=st.data())
def test_property_duplicates_do_not_change_result(start, length, data):
    ext = list(range(start, start + length, 2))
    base = count_lost(wrap(ext))
    idx = data.draw(st.lists(st.integers(0, len(ext) - 1), max_size=20))
    with_dups = list(ext)
    for i in sorted(idx, reverse=True):
        with_dups.insert(i + 1, ext[i])
    assert count_lost(wrap(with_dups)) == base


@given(start=st.integers(0, MOD - 1), length=st.integers(2, 2000), seed=st.integers(0, 10**6))
def test_property_adjacent_swaps_do_not_change_result(start, length, seed):
    ext = list(range(start, start + length))
    rng = random.Random(seed)
    shuffled = list(ext)
    i = 1
    while i < len(shuffled) - 1:  # keep the first packet first
        if rng.random() < 0.3:
            shuffled[i], shuffled[i + 1] = shuffled[i + 1], shuffled[i]
            i += 2
        else:
            i += 1
    assert count_lost(wrap(shuffled)) == 0


@given(st.lists(st.integers(0, MOD - 1), max_size=200))
def test_property_never_negative(seqs):
    result = count_lost(seqs)
    assert isinstance(result, int)
    assert result >= 0
