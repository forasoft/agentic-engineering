"""Tests for segment_lookup.segment_for_time (see spec/segment_lookup.md)."""
import os
import sys

import pytest
from hypothesis import given, strategies as st

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from segment_lookup import segment_for_time  # noqa: E402


# --- basic lookup -----------------------------------------------------------

@pytest.mark.parametrize(
    "t, expected",
    [
        (0, 0),
        (0.0, 0),
        (5.999, 0),
        (6.0, 1),      # start of a segment belongs to that segment (half-open)
        (7.5, 1),
        (12.0, 2),
        (15.999, 2),
    ],
)
def test_finds_containing_segment(t, expected):
    assert segment_for_time(t, [6.0, 6.0, 4.0]) == expected


def test_integer_inputs_accepted():
    assert segment_for_time(3, [2, 2, 2]) == 1


def test_single_segment():
    assert segment_for_time(0.5, [1.0]) == 0


# --- out of range -----------------------------------------------------------

def test_t_equal_to_total_duration_is_none():
    assert segment_for_time(16.0, [6.0, 6.0, 4.0]) is None


def test_t_beyond_total_is_none():
    assert segment_for_time(100.0, [6.0, 6.0, 4.0]) is None


@pytest.mark.parametrize("t", [-0.001, -1, -1000.0])
def test_negative_t_is_none(t):
    assert segment_for_time(t, [6.0, 6.0]) is None


@pytest.mark.parametrize("t", [0, 0.0, 1.0, -1.0])
def test_empty_durations_is_none(t):
    assert segment_for_time(t, []) is None


# --- millisecond precision (floating point accumulation) --------------------

def test_exact_boundary_0_3_is_not_put_in_previous_segment():
    # 0.1 + 0.2 == 0.30000000000000004 in binary floating point
    assert segment_for_time(0.3, [0.1, 0.2, 0.5]) == 2


def test_exact_end_after_float_accumulation_is_none():
    # 0.1 + 0.1 + 0.1 == 0.30000000000000004; 0.3 is the end of the playlist
    assert segment_for_time(0.3, [0.1, 0.1, 0.1]) is None


def test_exact_boundary_with_three_decimal_durations():
    durations = [2.002, 2.002, 2.002, 2.002]
    assert segment_for_time(6.006, durations) == 3
    assert segment_for_time(6.005, durations) == 2
    assert segment_for_time(8.008, durations) is None


def test_t_is_rounded_to_milliseconds():
    # 0.2999 s rounds to 300 ms, which is the start of segment 2
    assert segment_for_time(0.2999, [0.1, 0.2, 0.5]) == 2
    # 0.2994 s rounds to 299 ms, still in segment 1
    assert segment_for_time(0.2994, [0.1, 0.2, 0.5]) == 1


def test_many_small_segments_boundaries():
    durations = [0.1] * 100
    for i in range(100):
        assert segment_for_time(round(i * 0.1, 3), durations) == i
    assert segment_for_time(10.0, durations) is None


# --- properties ---------------------------------------------------------------

ms_durations = st.lists(st.integers(min_value=1, max_value=20_000), min_size=1, max_size=50)


@given(ms_durations, st.data())
def test_property_every_boundary_maps_to_its_segment(ms, data):
    durations = [m / 1000 for m in ms]
    i = data.draw(st.integers(min_value=0, max_value=len(ms) - 1))
    start_ms = sum(ms[:i])
    assert segment_for_time(start_ms / 1000, durations) == i


@given(ms_durations, st.data())
def test_property_matches_integer_millisecond_reference(ms, data):
    durations = [m / 1000 for m in ms]
    total = sum(ms)
    t_ms = data.draw(st.integers(min_value=-1000, max_value=total + 1000))
    expected = None
    if 0 <= t_ms < total:
        acc = 0
        for idx, m in enumerate(ms):
            acc += m
            if t_ms < acc:
                expected = idx
                break
    assert segment_for_time(t_ms / 1000, durations) == expected


@given(ms_durations)
def test_property_total_duration_is_none(ms):
    assert segment_for_time(sum(ms) / 1000, [m / 1000 for m in ms]) is None
