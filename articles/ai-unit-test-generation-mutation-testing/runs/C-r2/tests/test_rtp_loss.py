import random

import pytest
from hypothesis import given, strategies as st

from rtp_loss import count_lost


def test_empty():
    assert count_lost([]) == 0


def test_single_packet():
    assert count_lost([1234]) == 0


def test_contiguous_no_loss():
    assert count_lost([10, 11, 12, 13]) == 0


def test_simple_gap():
    assert count_lost([1, 2, 5]) == 2


def test_multiple_gaps():
    assert count_lost([1, 3, 6, 10]) == 6


def test_wrap_no_loss():
    assert count_lost([65534, 65535, 0, 1]) == 0


def test_wrap_with_loss_across_boundary():
    # 65535 and 0 are missing
    assert count_lost([65534, 1]) == 2


def test_wrap_loss_only_after_wrap():
    assert count_lost([65535, 0, 2]) == 1


def test_wrap_loss_only_before_wrap():
    assert count_lost([65533, 65535, 0]) == 1


def test_duplicates_not_counted_as_received_twice():
    assert count_lost([1, 1, 2, 2, 3]) == 0
    assert count_lost([1, 1, 1, 4]) == 2


def test_reordered_no_loss():
    assert count_lost([1, 3, 2, 4]) == 0


def test_reordered_with_loss():
    assert count_lost([1, 4, 3, 6]) == 2


def test_reorder_across_wrap():
    assert count_lost([65534, 0, 65535, 1]) == 0


def test_duplicate_across_wrap():
    assert count_lost([65535, 0, 65535, 1]) == 0


def test_late_packet_slightly_behind_start_counts_as_reordered():
    # 65535 is 1 behind the first packet: reordered, not a new cycle
    assert count_lost([0, 1, 65535]) == 0


def test_forward_jump_within_3000_is_loss_not_reset():
    assert count_lost([100, 2000]) == 1899


def test_multiple_wraps():
    seqs = list(range(65000, 65536)) + list(range(0, 65536)) + list(range(0, 100))
    assert count_lost(seqs) == 0
    # drop one packet in the second cycle
    seqs.remove(30000)
    assert count_lost(seqs) == 1


def test_start_at_nonzero_with_wrap_loss_everything_between():
    assert count_lost([65500, 65535, 0, 30]) == (65535 - 65500 - 1) + 29


def test_result_is_int_and_nonnegative():
    r = count_lost([5, 5, 5])
    assert isinstance(r, int) and r == 0


@given(start=st.integers(0, 65535), n=st.integers(1, 300))
def test_property_contiguous_run_has_no_loss(start, n):
    seqs = [(start + i) % 65536 for i in range(n)]
    assert count_lost(seqs) == 0


@given(
    start=st.integers(0, 65535),
    n=st.integers(2, 300),
    data=st.data(),
)
def test_property_removed_interior_packets_are_lost(start, n, data):
    full = [(start + i) % 65536 for i in range(n)]
    interior = list(range(1, n - 1))
    removed = set(data.draw(st.sets(st.sampled_from(interior), max_size=len(interior)))) if interior else set()
    # keep gaps well under 3000 (n <= 300 guarantees it)
    seqs = [s for i, s in enumerate(full) if i not in removed]
    assert count_lost(seqs) == len(removed)


@given(
    start=st.integers(0, 65535),
    n=st.integers(2, 200),
    dups=st.lists(st.integers(0, 199), max_size=50),
)
def test_property_duplicates_do_not_change_result(start, n, dups):
    base = [(start + i) % 65536 for i in range(n)]
    with_dups = list(base)
    # re-deliver earlier packets immediately after the original (always in order)
    for d in sorted(set(d % n for d in dups), reverse=True):
        with_dups.insert(d + 1, base[d])
    assert count_lost(with_dups) == count_lost(base) == 0


@given(st.lists(st.integers(0, 65535), max_size=200))
def test_property_never_negative(seqs):
    assert count_lost(seqs) >= 0


@given(st.integers(0, 65535), st.integers(5, 60), st.integers(0, 10**6))
def test_property_small_local_shuffle_no_loss(start, n, seed):
    base = [(start + i) % 65536 for i in range(n)]
    rnd = random.Random(seed)
    # swap neighbours only: displacement of at most 1, well under 100
    seqs = list(base)
    for i in range(1, n - 1, 2):
        if rnd.random() < 0.5:
            seqs[i], seqs[i + 1] = seqs[i + 1], seqs[i]
    assert count_lost(seqs) == 0
