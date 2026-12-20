"""Tests for segment_lookup.segment_for_time: index of the segment containing time t.

Segment i covers the half-open interval [start_i, start_i + d_i).
"""
import pytest
from hypothesis import assume, given, strategies as st

from segment_lookup import segment_for_time


@pytest.mark.parametrize("t,expected", [
    (0.0, 0),
    (5.9, 0),
    (6.0, 1),
    (11.99, 1),
    (12.0, 2),
    (15.0, 2),
])
def test_basic_lookup(t, expected):
    assert segment_for_time(t, [6.0, 6.0, 4.0]) == expected


def test_end_of_last_segment_is_out_of_range():
    assert segment_for_time(16.0, [6.0, 6.0, 4.0]) is None


def test_beyond_end_is_none():
    assert segment_for_time(1000, [6.0, 6.0]) is None


def test_negative_time_is_none():
    assert segment_for_time(-0.001, [6.0]) is None


@pytest.mark.parametrize("durations", [[], None])
def test_no_segments_is_none(durations):
    assert segment_for_time(0, durations) is None


def test_integer_inputs():
    assert segment_for_time(3, [2, 2, 2]) == 1


def test_zero_duration_segment_is_skipped():
    assert segment_for_time(2.0, [2.0, 0.0, 2.0]) == 2


def test_variable_durations():
    assert segment_for_time(10.0, [9.009, 9.009, 3.003]) == 1


# Boundaries must not drift because of floating-point accumulation:
# with ten 0.1 s segments, t = 0.3 is the start of segment 3.
@pytest.mark.parametrize("t,expected", [(0.3, 3), (0.6, 6), (0.7, 7)])
def test_boundaries_with_non_representable_durations(t, expected):
    assert segment_for_time(t, [0.1] * 10) == expected


@given(st.lists(st.integers(min_value=1, max_value=20), min_size=1, max_size=50), st.data())
def test_matches_reference_on_integer_durations(durations, data):
    total = sum(durations)
    t = data.draw(st.integers(min_value=0, max_value=total - 1))
    start = 0
    for i, d in enumerate(durations):
        if start <= t < start + d:
            expected = i
            break
        start += d
    assert segment_for_time(t, durations) == expected


@given(st.lists(st.floats(min_value=0.5, max_value=12.0), min_size=1, max_size=50),
       st.floats(min_value=0, max_value=1000))
def test_result_is_valid_index_or_none(durations, t):
    idx = segment_for_time(t, durations)
    if t >= sum(durations) + 1e-6:
        assert idx is None
    if idx is not None:
        assert 0 <= idx < len(durations)
        assert sum(durations[:idx]) - 1e-6 <= t < sum(durations[:idx + 1]) + 1e-6


@given(st.lists(st.floats(min_value=0.5, max_value=12.0), min_size=1, max_size=30),
       st.floats(min_value=0, max_value=300), st.floats(min_value=0, max_value=300))
def test_monotonic_in_time(durations, t1, t2):
    assume(t1 <= t2 < sum(durations) - 1e-6)
    a, b = segment_for_time(t1, durations), segment_for_time(t2, durations)
    assert a is not None and b is not None and a <= b
