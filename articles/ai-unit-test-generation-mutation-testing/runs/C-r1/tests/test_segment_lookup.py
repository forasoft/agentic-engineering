"""Unit + property tests for segment_lookup.segment_for_time (from spec/segment_lookup.md)."""
import pytest
from hypothesis import given, strategies as st

from segment_lookup import segment_for_time


def test_empty_durations():
    assert segment_for_time(0, []) is None
    assert segment_for_time(5.0, []) is None


def test_single_segment():
    assert segment_for_time(0, [6.0]) == 0
    assert segment_for_time(5.999, [6.0]) == 0


@pytest.mark.parametrize(
    "t,expected",
    [(0, 0), (3.0, 0), (5.999, 0), (6.0, 1), (9.5, 1), (12.0, 2), (17.999, 2)],
)
def test_basic_lookup(t, expected):
    assert segment_for_time(t, [6.0, 6.0, 6.0]) == expected


def test_start_is_inclusive_end_exclusive():
    d = [2.0, 3.0]
    assert segment_for_time(2.0, d) == 1
    assert segment_for_time(1.999, d) == 0


def test_t_at_total_duration_is_none():
    assert segment_for_time(18.0, [6.0, 6.0, 6.0]) is None


def test_t_past_end_is_none():
    assert segment_for_time(100, [6.0, 6.0]) is None


def test_negative_t_is_none():
    assert segment_for_time(-1, [6.0]) is None
    assert segment_for_time(-0.5, [6.0]) is None


def test_t_zero_with_segments():
    assert segment_for_time(0.0, [0.5, 1.0]) == 0


def test_last_valid_instant():
    assert segment_for_time(2.999, [1.0, 2.0]) == 1


def test_variable_durations():
    d = [4.004, 6.006, 2.5]
    assert segment_for_time(4.003, d) == 0
    assert segment_for_time(4.004, d) == 1
    assert segment_for_time(10.009, d) == 1
    assert segment_for_time(10.010, d) == 2
    assert segment_for_time(12.509, d) == 2
    assert segment_for_time(12.510, d) is None


# --- floating point boundaries ---------------------------------------------

def test_float_accumulation_boundary_0_3():
    # 0.1 + 0.2 == 0.30000000000000004 in floats; 0.3 must land in segment 2
    assert segment_for_time(0.3, [0.1, 0.2, 1.0]) == 2


def test_float_boundary_0_3_two_segments():
    assert segment_for_time(0.3, [0.1, 0.1, 0.1, 1.0]) == 3


def test_float_boundary_many_small_segments():
    d = [0.1] * 10
    for i in range(10):
        assert segment_for_time(i * 0.1, d) == i
    assert segment_for_time(1.0, d) is None


def test_float_total_duration_boundary():
    d = [0.1, 0.2]
    assert segment_for_time(0.3, d) is None
    assert segment_for_time(0.299, d) == 1


def test_t_rounded_to_millisecond():
    # 0.2996 rounds to 0.300 s -> boundary of next segment
    assert segment_for_time(0.2996, [0.3, 1.0]) == 1
    assert segment_for_time(0.2994, [0.3, 1.0]) == 0


def test_integer_inputs_accepted():
    assert segment_for_time(6, [6, 6]) == 1
    assert segment_for_time(0, [6]) == 0


def test_does_not_mutate_durations():
    d = [1.0, 2.0]
    segment_for_time(1.5, d)
    assert d == [1.0, 2.0]


def test_accepts_tuple_durations():
    assert segment_for_time(1.5, (1.0, 2.0)) == 1


# --- properties --------------------------------------------------------------

def _ref(t_ms, dur_ms):
    if t_ms < 0:
        return None
    acc = 0
    for i, d in enumerate(dur_ms):
        if t_ms < acc + d:
            return i
        acc += d
    return None


@given(
    st.lists(st.integers(1, 12000), min_size=1, max_size=40),
    st.integers(0, 600000),
)
def test_prop_matches_integer_ms_reference(dur_ms, t_ms):
    durations = [d / 1000 for d in dur_ms]
    assert segment_for_time(t_ms / 1000, durations) == _ref(t_ms, dur_ms)


@given(st.lists(st.integers(1, 12000), min_size=1, max_size=40))
def test_prop_every_boundary_is_start_of_its_segment(dur_ms):
    durations = [d / 1000 for d in dur_ms]
    acc = 0
    for i, d in enumerate(dur_ms):
        assert segment_for_time(acc / 1000, durations) == i
        assert segment_for_time((acc + d - 1) / 1000, durations) == i
        acc += d
    assert segment_for_time(acc / 1000, durations) is None


@given(st.lists(st.integers(1, 12000), min_size=1, max_size=40), st.integers(1, 10**6))
def test_prop_negative_always_none(dur_ms, neg_ms):
    assert segment_for_time(-neg_ms / 1000, [d / 1000 for d in dur_ms]) is None
