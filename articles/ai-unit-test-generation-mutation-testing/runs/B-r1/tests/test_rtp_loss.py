"""Unit tests for rtp_loss.count_lost (see spec/rtp_loss.md)."""
import pytest
from hypothesis import given, assume, strategies as st

from rtp_loss import count_lost

MOD = 1 << 16


def test_empty_list_returns_zero():
    assert count_lost([]) == 0


def test_single_packet():
    assert count_lost([1234]) == 0


def test_contiguous_no_loss():
    assert count_lost(list(range(100, 200))) == 0


def test_returns_int():
    assert type(count_lost([1, 3])) is int


@pytest.mark.parametrize(
    "seqs, lost",
    [
        ([1, 3], 1),
        ([1, 2, 5], 2),
        ([10, 12, 14, 16], 3),
        ([0, 1000], 999),
        ([100, 101, 103, 104, 110], 6),
    ],
)
def test_simple_gaps(seqs, lost):
    assert count_lost(seqs) == lost


def test_reordered_no_loss():
    assert count_lost([1, 3, 2, 4]) == 0


def test_reordered_with_loss():
    assert count_lost([1, 4, 2, 6]) == 2  # 3 and 5 missing


def test_duplicates_are_counted_once():
    assert count_lost([1, 1, 2, 2, 3, 3]) == 0


def test_duplicates_never_make_result_negative():
    assert count_lost([7, 7, 7, 7]) == 0


def test_duplicates_with_gap():
    assert count_lost([1, 2, 2, 5, 5]) == 2


def test_wrap_around_contiguous():
    assert count_lost([65533, 65534, 65535, 0, 1, 2]) == 0


def test_wrap_around_with_loss_across_boundary():
    assert count_lost([65534, 1]) == 2  # 65535 and 0 lost


def test_wrap_around_with_loss_on_both_sides():
    # missing: 65531, 65533, 65534, 0, 1
    assert count_lost([65530, 65532, 65535, 2, 3]) == 5


def test_forward_jump_across_wrap_within_3000():
    # 65000 -> 500 is a forward jump of 1036 across the wrap.
    assert count_lost([65000, 500]) == 1035


def test_reordered_across_wrap():
    assert count_lost([65534, 0, 65535, 1]) == 0


def test_late_packet_from_previous_cycle_is_not_new_cycle():
    # 65535 arrives after 0 and 1: it is 2 behind, i.e. reordered, not a
    # jump forward by ~65534.
    assert count_lost([65534, 0, 1, 65535, 2]) == 0


def test_duplicate_after_wrap_is_not_new_cycle():
    assert count_lost([65535, 0, 1, 65535, 2]) == 0


def test_first_packet_followed_by_late_packet_from_before_wrap():
    # Highest seen is 0; 65535 is 1 behind it (previous cycle).
    assert count_lost([0, 65535, 1]) == 0


def test_reordered_up_to_100_behind():
    seqs = list(range(1000, 1101))
    late = seqs.pop(0)  # 1000 arrives last, 100 behind highest (1100)
    assert count_lost(seqs + [late]) == 0


def test_reordered_100_behind_across_wrap():
    seqs = [(65500 + i) % MOD for i in range(101)]  # 65500..64 (wrapped)
    late = seqs.pop(0)
    assert count_lost(seqs + [late]) == 0


def test_multiple_wraps_contiguous():
    seqs = [i % MOD for i in range(60000, 60000 + 3 * MOD, 7)]
    # Every 7th packet received: between consecutive received ones 6 lost.
    expected = (len(seqs) - 1) * 6
    assert count_lost(seqs) == expected


def test_multiple_full_cycles_no_loss():
    seqs = [i % MOD for i in range(10, 10 + 2 * MOD + 5)]
    assert count_lost(seqs) == 0


def test_input_list_not_mutated():
    seqs = [5, 3, 4, 9, 9]
    copy = list(seqs)
    count_lost(seqs)
    assert seqs == copy


# --- property-based ----------------------------------------------------------

@st.composite
def received_stream(draw):
    """Build an arrival-order stream from a known extended range.

    Returns (seqs, expected_lost). Endpoints of the range are always received,
    forward gaps stay < 3000, reorders are adjacent swaps of packets < 50
    apart, duplicates repeat a recent packet (< 50 behind the highest).
    """
    start = draw(st.one_of(
        st.integers(0, MOD - 1),
        st.integers(MOD - 600, MOD - 1),  # bias toward the wrap
    ))
    n = draw(st.integers(1, 2500))
    dropped = set()
    if n > 2:
        dropped |= draw(st.sets(st.integers(1, n - 2), max_size=60))
        if draw(st.booleans()):  # one burst loss
            a = draw(st.integers(1, n - 2))
            b = draw(st.integers(a, n - 2))
            dropped |= set(range(a, b + 1))
    ext = [start + i for i in range(n) if i not in dropped]
    expected = n - len(ext)

    order = list(ext)
    swaps = draw(st.lists(st.integers(0, max(0, len(order) - 2)), max_size=20))
    for i in swaps:
        if i + 1 < len(order) and 0 < order[i + 1] - order[i] < 50:
            order[i], order[i + 1] = order[i + 1], order[i]

    dups = draw(st.lists(st.integers(0, len(order) - 1), max_size=10))
    for i in sorted(set(dups), reverse=True):
        # duplicate of order[i] inserted right after it
        order.insert(i + 1, order[i])

    return [e % MOD for e in order], expected


@given(received_stream())
def test_property_lost_matches_construction(stream):
    seqs, expected = stream
    assert count_lost(seqs) == expected


@given(st.lists(st.integers(0, MOD - 1), max_size=200))
def test_property_never_negative(seqs):
    assert count_lost(seqs) >= 0


@given(st.integers(0, MOD - 1), st.integers(1, 2999))
def test_property_two_packets_forward_jump(first, delta):
    assert count_lost([first, (first + delta) % MOD]) == delta - 1


@given(received_stream())
def test_property_duplicating_whole_stream_tail_changes_nothing(stream):
    seqs, expected = stream
    assume(len(seqs) >= 1)
    assert count_lost(seqs + [seqs[-1]]) == expected
