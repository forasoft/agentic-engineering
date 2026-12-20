import random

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


def test_duplicates_do_not_hide_loss_or_create_negative():
    assert count_lost([1, 1, 1, 2, 2]) == 0
    assert count_lost([1, 1, 3, 3]) == 1


def test_reordered_packets_are_not_lost():
    assert count_lost([1, 3, 2, 4]) == 0
    assert count_lost([10, 12, 11, 15, 14, 13]) == 0


def test_late_packet_before_first_extends_range():
    # Packet 9 arrives after 10: range becomes 9..12, 11 missing.
    assert count_lost([10, 12, 9]) == 1


def test_wrap_in_order():
    assert count_lost([65533, 65534, 65535, 0, 1, 2]) == 0


def test_wrap_with_loss_across_boundary():
    assert count_lost([65534, 1]) == 2  # 65535 and 0 lost


def test_reordered_across_wrap():
    assert count_lost([65534, 0, 65535, 1]) == 0
    assert count_lost([65535, 0, 65534]) == 0


def test_duplicate_across_wrap_not_new_cycle():
    assert count_lost([65535, 0, 1, 65535, 0, 2]) == 0


def test_multiple_wraps():
    seqs = [(i * 1000) % 65536 for i in range(300)]  # ~4.5 cycles, 999 lost per step
    assert count_lost(seqs) == 299 * 999


def test_forward_jump_just_below_dropout_counts_as_loss():
    assert count_lost([0, 2999]) == 2998


def test_reorder_window_boundary():
    # 100 behind -> reordered (extends range, no new cycle)
    assert count_lost([200, 100]) == 99
    # 101 behind -> large jump, discarded (not a new cycle, not counted)
    assert count_lost([200, 99]) == 0


def test_very_large_jump_is_not_treated_as_wrap():
    # A stray packet far away must not add ~65k "lost" packets.
    assert count_lost([100, 101, 40000, 102, 103]) == 0


def test_resync_after_two_sequential_packets():
    # Sender restart: losses before restart are kept, new run counted afresh.
    assert count_lost([10, 12, 40000, 40001, 40003]) == 1 + 1


def test_never_negative_on_heavy_duplication():
    assert count_lost([5] * 50) == 0


@pytest.mark.parametrize("bad", [-1, 65536, 1.5, "1", None])
def test_invalid_values_raise(bad):
    with pytest.raises(ValueError):
        count_lost([1, bad])


@given(
    start=st.integers(0, 65535),
    gaps=st.lists(st.integers(1, 50), min_size=0, max_size=300),
)
def test_in_order_stream_with_gaps(start, gaps):
    ext = [start]
    for g in gaps:
        ext.append(ext[-1] + g)
    expected = sum(g - 1 for g in gaps)
    assert count_lost([e % 65536 for e in ext]) == expected


@given(
    start=st.integers(0, 65535),
    n=st.integers(1, 400),
    drop=st.sets(st.integers(1, 398)),
    seed=st.integers(0, 2**32 - 1),
)
def test_reordered_and_duplicated_stream_matches_reference(start, n, drop, seed):
    # Ground truth in extended space; reorder only by small local swaps
    # (well inside the 100-packet window) and add duplicates.
    received = [start + i for i in range(n) if i not in drop or i == n - 1]
    rng = random.Random(seed)
    arrived = list(received)
    for i in range(len(arrived) - 1):
        if rng.random() < 0.2:
            arrived[i], arrived[i + 1] = arrived[i + 1], arrived[i]
    for _ in range(len(arrived) // 10):
        arrived.insert(rng.randrange(1, len(arrived) + 1), arrived[rng.randrange(len(arrived))])
    # Duplicates inserted anywhere could be >100 behind; keep only nearby ones.
    filtered, hi = [], None
    for e in arrived:
        if hi is None or e > hi - 50:
            filtered.append(e)
            hi = e if hi is None else max(hi, e)
    expected = (max(filtered) - min(filtered) + 1) - len(set(filtered))
    assert count_lost([e % 65536 for e in filtered]) == expected


@given(st.lists(st.integers(0, 65535), max_size=200))
def test_arbitrary_input_is_non_negative_int(seqs):
    res = count_lost(seqs)
    assert isinstance(res, int) and res >= 0
