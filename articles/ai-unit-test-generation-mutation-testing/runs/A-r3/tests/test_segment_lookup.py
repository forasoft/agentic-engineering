"""Tests for segment_lookup.segment_for_time (spec/segment_lookup.md)."""
import pytest
from hypothesis import given, strategies as st

from segment_lookup import segment_for_time


@pytest.mark.parametrize(
    "t, expected",
    [
        (0, 0),
        (0.0, 0),
        (3.999, 0),
        (4, 1),
        (5.5, 1),
        (8, 2),
        (11.999, 2),
    ],
)
def test_basic_lookup(t, expected):
    assert segment_for_time(t, [4, 4, 4]) == expected


def test_end_of_stream_is_none():
    assert segment_for_time(12, [4, 4, 4]) is None
    assert segment_for_time(12.0001, [4, 4, 4]) is None
    assert segment_for_time(1e9, [4, 4, 4]) is None


@pytest.mark.parametrize("t", [-0.001, -1, -1e9])
def test_negative_time_is_none(t):
    assert segment_for_time(t, [4, 4, 4]) is None


def test_empty_durations():
    assert segment_for_time(0, []) is None
    assert segment_for_time(5, []) is None


def test_single_segment():
    assert segment_for_time(0, [6.006]) == 0
    assert segment_for_time(6.005, [6.006]) == 0
    assert segment_for_time(6.006, [6.006]) is None


def test_uneven_durations():
    d = [2.002, 6.006, 1.5]
    assert segment_for_time(2.001, d) == 0
    assert segment_for_time(2.002, d) == 1
    assert segment_for_time(8.007, d) == 1
    assert segment_for_time(8.008, d) == 2
    assert segment_for_time(9.507, d) == 2
    assert segment_for_time(9.508, d) is None


def test_exact_boundary_point_three_belongs_to_next_segment():
    # 0.1 + 0.2 == 0.30000000000000004 in floats
    assert segment_for_time(0.3, [0.1, 0.2, 0.3]) == 2


def test_float_accumulation_over_many_segments():
    durations = [0.1] * 100
    for i in range(100):
        t = round(i * 0.1, 1)
        assert segment_for_time(t, durations) == i, t


def test_end_boundary_with_float_accumulation():
    # sum([0.1]*10) == 0.9999999999999999; 1.0 is the exact end -> None
    assert segment_for_time(1.0, [0.1] * 10) is None


def test_sub_millisecond_time_is_rounded():
    # 3.9996 rounds to 4.000 ms-precision -> segment 1
    assert segment_for_time(3.9996, [4, 4]) == 1
    # 3.9994 rounds to 3.999 -> segment 0
    assert segment_for_time(3.9994, [4, 4]) == 0


def test_zero_length_segment_is_skipped():
    assert segment_for_time(2, [2, 0, 3]) == 2


def test_integer_and_float_inputs_mix():
    assert segment_for_time(5, [2.5, 2.5, 5]) == 2


durations_ms = st.lists(st.integers(min_value=1, max_value=20_000), min_size=1, max_size=50)


@given(durations_ms, st.data())
def test_property_every_segment_start_maps_to_that_segment(ms, data):
    durations = [m / 1000 for m in ms]
    i = data.draw(st.integers(0, len(ms) - 1), label="i")
    start_ms = sum(ms[:i])
    assert segment_for_time(start_ms / 1000, durations) == i


@given(durations_ms, st.data())
def test_property_matches_integer_millisecond_reference(ms, data):
    durations = [m / 1000 for m in ms]
    total = sum(ms)
    t_ms = data.draw(st.integers(-1000, total + 1000), label="t_ms")
    expected = None
    if 0 <= t_ms < total:
        acc = 0
        for i, m in enumerate(ms):
            if t_ms < acc + m:
                expected = i
                break
            acc += m
    assert segment_for_time(t_ms / 1000, durations) == expected


@given(durations_ms)
def test_property_total_duration_is_out_of_range(ms):
    durations = [m / 1000 for m in ms]
    assert segment_for_time(sum(ms) / 1000, durations) is None
    assert segment_for_time((sum(ms) - 1) / 1000, durations) == len(ms) - 1


def test_does_not_mutate_input():
    d = [1.0, 2.0]
    segment_for_time(1.5, d)
    assert d == [1.0, 2.0]
