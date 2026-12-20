"""Unit tests for rtp_loss.count_lost (see spec/rtp_loss.md)."""
import random

import pytest
from hypothesis import given, settings, strategies as st

from rtp_loss import count_lost


def test_empty_list():
    assert count_lost([]) == 0


def test_single_packet():
    assert count_lost([1234]) == 0


@pytest.mark.parametrize(
    "seqs, expected",
    [
        ([1, 2, 3, 4, 5], 0),
        ([1, 3], 1),
        ([1, 2, 5, 6], 2),
        ([10, 12, 14, 16], 3),
        ([0, 2999], 2998),
    ],
)
def test_in_order_gaps(seqs, expected):
    assert count_lost(seqs) == expected


def test_reordered_packets_are_not_lost():
    assert count_lost([1, 3, 2, 4]) == 0
    assert count_lost([5, 4, 3, 6]) == 0


def test_duplicates_are_not_counted():
    assert count_lost([1, 1, 2, 2, 3]) == 0
    assert count_lost([7, 7, 7]) == 0


def test_duplicates_do_not_hide_losses():
    # 3 is missing even though other packets were duplicated.
    assert count_lost([1, 2, 2, 4, 4]) == 1


def test_late_packet_fills_gap():
    assert count_lost([1, 2, 4, 5, 3]) == 0


def test_packet_behind_first_packet_extends_range_downward():
    # 95 arrives after 100: reordered within 100 -> lowest is 95.
    # range 95..100 = 6, received 2 -> 4 lost.
    assert count_lost([100, 95]) == 4


def test_wrap_without_loss():
    assert count_lost([65533, 65534, 65535, 0, 1, 2]) == 0


def test_wrap_with_loss_across_boundary():
    # Missing 65535 and 0.
    assert count_lost([65534, 1]) == 2


def test_wrap_with_loss_on_both_sides():
    # Missing 65534 and 1.
    assert count_lost([65533, 65535, 0, 2]) == 2


def test_reordered_across_wrap():
    # 0 arrives after 1 (wrapped); it is 1 behind -> reordered, same cycle.
    assert count_lost([65535, 1, 0, 2]) == 0


def test_old_packet_after_wrap_belongs_to_previous_cycle():
    # After wrapping to 2 (extended 65538), 65531 arrives 7 behind:
    # reordered packet from previous cycle (extended 65531), not a new cycle.
    # range 65530..65538 = 9, distinct received = 3 -> 6 lost.
    assert count_lost([65530, 2, 65531]) == 6


def test_duplicate_across_wrap():
    assert count_lost([65535, 0, 65535, 0, 1]) == 0


def test_multiple_wraps():
    seqs = [(i * 1000) % 65536 for i in range(200)]  # ~3 wraps, step 1000
    expected = (199 * 1000 + 1) - 200
    assert count_lost(seqs) == expected


def test_input_not_mutated():
    seqs = [3, 1, 2, 65535]
    copy = list(seqs)
    count_lost(seqs)
    assert seqs == copy


def test_returns_int():
    assert isinstance(count_lost([1, 5]), int)


# ---------------------------------------------------------------- properties

@st.composite
def stream_with_drops(draw):
    """Contiguous extended range starting anywhere (may wrap), some interior
    packets dropped, gaps kept far below 3000."""
    start = draw(st.integers(min_value=0, max_value=65535))
    n = draw(st.integers(min_value=2, max_value=1500))
    dropped = draw(st.sets(st.integers(min_value=1, max_value=n - 2), max_size=n // 2)) if n > 2 else set()
    ext = [start + i for i in range(n) if i not in dropped]
    return ext, len(dropped)


@given(stream_with_drops())
@settings(max_examples=200)
def test_property_in_order_loss_equals_dropped(data):
    ext, n_dropped = data
    assert count_lost([e % 65536 for e in ext]) == n_dropped


@given(stream_with_drops(), st.randoms(use_true_random=False))
@settings(max_examples=200)
def test_property_duplicates_do_not_change_result(data, rnd):
    ext, n_dropped = data
    seqs = [e % 65536 for e in ext]
    out = []
    for s in seqs:
        out.append(s)
        if rnd.random() < 0.2:
            out.append(s)
    assert count_lost(out) == n_dropped


@given(stream_with_drops(), st.randoms(use_true_random=False))
@settings(max_examples=200)
def test_property_local_reordering_does_not_change_result(data, rnd):
    # Swap disjoint adjacent pairs (never the first packet, so the
    # first-seen packet is still the lowest; displacement stays tiny).
    ext, n_dropped = data
    seqs = [e % 65536 for e in ext]
    i = 1
    while i < len(seqs) - 1:
        # only swap packets that are close together (well within 100)
        if ext[i + 1] - ext[i] <= 50 and rnd.random() < 0.3:
            seqs[i], seqs[i + 1] = seqs[i + 1], seqs[i]
            i += 2
        else:
            i += 1
    assert count_lost(seqs) == n_dropped


@given(st.lists(st.integers(min_value=0, max_value=65535), max_size=50))
def test_property_never_negative(seqs):
    assert count_lost(seqs) >= 0
