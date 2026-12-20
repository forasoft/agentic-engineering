import pytest
from hypothesis import given, strategies as st

from rtp_loss import count_lost


def test_empty():
    assert count_lost([]) == 0


def test_single_packet():
    assert count_lost([1234]) == 0


def test_contiguous_no_loss():
    assert count_lost(list(range(100, 200))) == 0


def test_simple_gap():
    assert count_lost([1, 2, 4]) == 1


def test_multiple_gaps():
    assert count_lost([10, 12, 15, 16, 20]) == 1 + 2 + 3


def test_large_single_gap_within_threshold():
    assert count_lost([0, 2000]) == 1999


def test_duplicates_not_counted_as_received_twice():
    assert count_lost([1, 1, 2, 2, 2, 3]) == 0
    assert count_lost([1, 1, 3]) == 1


def test_reordered_no_loss():
    assert count_lost([1, 3, 2, 4]) == 0


def test_reordered_with_real_loss():
    assert count_lost([1, 3, 2, 5, 4, 8]) == 2  # 6 and 7 missing


def test_late_packet_fills_gap():
    assert count_lost([1, 2, 4, 3]) == 0


def test_reordered_up_to_100_behind():
    seqs = list(range(1000, 1200)) + [1100]
    assert count_lost(seqs) == 0
    assert count_lost([1000, 1001, 1002, 1100, 1099]) == 1100 - 1000 + 1 - 5


def test_wrap_no_loss():
    assert count_lost([65533, 65534, 65535, 0, 1, 2]) == 0


def test_wrap_with_loss_before_wrap():
    assert count_lost([65533, 65535, 0, 1]) == 1


def test_wrap_with_loss_after_wrap():
    assert count_lost([65534, 65535, 0, 2]) == 1


def test_wrap_gap_spans_boundary():
    assert count_lost([65534, 1]) == 2  # 65535 and 0 missing


def test_wrap_reordered_old_packet_after_wrap():
    # 65534 arrives after 0 and 1: reordered, not a new cycle.
    assert count_lost([65532, 65533, 65535, 0, 1, 65534]) == 0


def test_wrap_reordered_new_packet_before_wrap_marker():
    assert count_lost([65535, 1, 0]) == 0


def test_wrap_duplicates():
    assert count_lost([65535, 65535, 0, 0, 1]) == 0


def test_two_wraps():
    seqs = []
    ext = 65000
    while ext < 65000 + 2 * 65536 + 10:
        seqs.append(ext % 65536)
        ext += 1000 if ext % 7 else 1
        if len(seqs) > 5000:
            break
    # steps never exceed 1000 (< 3000) so every wrap must be detected
    expected_ext = []
    e = 65000
    for _ in seqs:
        expected_ext.append(e)
        e += 1000 if e % 7 else 1
    expected = (expected_ext[-1] - expected_ext[0] + 1) - len(set(expected_ext))
    assert count_lost(seqs) == expected


def test_starting_near_zero_reordered_behind_start():
    # first packet 2, then 0 arrives (behind): range 0..2 => 3 total, 2 distinct
    assert count_lost([2, 0]) == 1


def test_never_negative():
    assert count_lost([5, 5, 5, 5]) == 0
    assert count_lost([7, 6, 7, 6, 5, 5]) >= 0


def test_returns_int():
    assert isinstance(count_lost([1, 3]), int)


def test_does_not_mutate_input():
    seqs = [3, 1, 2, 5]
    copy = list(seqs)
    count_lost(seqs)
    assert seqs == copy


@st.composite
def received_stream(draw):
    start = draw(st.integers(0, 65535))
    gaps = draw(st.lists(st.integers(1, 20), min_size=1, max_size=300))
    ext = [start]
    for g in gaps:
        ext.append(ext[-1] + g)
    # duplicate some packets right after their first arrival
    dup_flags = draw(st.lists(st.booleans(), min_size=len(ext), max_size=len(ext)))
    arrival = []
    for e, d in zip(ext, dup_flags):
        arrival.append(e)
        if d:
            arrival.append(e)
    return ext, arrival


@given(received_stream())
def test_property_in_order_with_duplicates_matches_extended_model(data):
    ext, arrival = data
    expected = (ext[-1] - ext[0] + 1) - len(ext)
    assert count_lost([e % 65536 for e in arrival]) == expected


@given(received_stream(), st.randoms(use_true_random=False))
def test_property_small_local_reorder(data, rnd):
    ext, _ = data
    # swap adjacent pairs occasionally, but never the first packet, so the
    # first arrival is the lowest and reordering stays far below 100 behind
    # (gaps <= 20, swaps only between neighbours => at most 20 behind).
    arr = list(ext)
    i = 1
    while i < len(arr) - 1:
        if rnd.random() < 0.3:
            arr[i], arr[i + 1] = arr[i + 1], arr[i]
            i += 2  # disjoint swaps only: nothing is delayed by more than one slot
        else:
            i += 1
    expected = (max(ext) - min(ext) + 1) - len(ext)
    assert count_lost([e % 65536 for e in arr]) == expected


@given(st.lists(st.integers(0, 65535), max_size=50))
def test_property_never_negative_for_any_input(seqs):
    assert count_lost(seqs) >= 0
