"""Unit tests for segment_lookup.segment_for_time (see spec/segment_lookup.md)."""
import pytest
from hypothesis import given, strategies as st

from segment_lookup import segment_for_time


DUR = [10.0, 10.0, 10.0]


@pytest.mark.parametrize(
    "t, expected",
    [
        (0, 0),
        (0.0, 0),
        (5.0, 0),
        (9.999, 0),
        (10.0, 1),
        (10, 1),
        (19.999, 1),
        (20.0, 2),
        (29.999, 2),
    ],
)
def test_basic_lookup(t, expected):
    assert segment_for_time(t, DUR) == expected


@pytest.mark.parametrize("t", [30.0, 30, 30.001, 1000.0])
def test_at_or_beyond_total_is_none(t):
    assert segment_for_time(t, DUR) is None


@pytest.mark.parametrize("t", [-0.001, -1, -100.0])
def test_negative_is_none(t):
    assert segment_for_time(t, DUR) is None


@pytest.mark.parametrize("t", [0, 0.0, 1.5, -1])
def test_empty_durations_is_none(t):
    assert segment_for_time(t, []) is None


def test_uneven_durations():
    d = [6.006, 5.005, 4.004, 2.002]
    assert segment_for_time(6.005, d) == 0
    assert segment_for_time(6.006, d) == 1
    assert segment_for_time(11.010, d) == 1
    assert segment_for_time(11.011, d) == 2
    assert segment_for_time(15.015, d) == 3
    assert segment_for_time(17.016, d) == 3
    assert segment_for_time(17.017, d) is None


def test_float_accumulation_boundary_point_three():
    # 0.1 + 0.2 == 0.30000000000000004 in floats; 0.3 must be segment 2.
    assert segment_for_time(0.3, [0.1, 0.2, 0.3]) == 2


def test_float_accumulation_total_boundary():
    # 0.1 + 0.2 + 0.3 == 0.6000000000000001; 0.6 is the end -> None.
    assert segment_for_time(0.6, [0.1, 0.2, 0.3]) is None
    assert segment_for_time(0.599, [0.1, 0.2, 0.3]) == 2


def test_many_small_segments_exact_boundaries():
    d = [0.1] * 10
    for i in range(10):
        assert segment_for_time(round(i * 0.1, 3), d) == i, i
    assert segment_for_time(1.0, d) is None


def test_t_is_rounded_to_milliseconds():
    # 9.9996 rounds to 10.000 s, which is the start of segment 1.
    assert segment_for_time(9.9996, DUR) == 1
    # 9.9994 rounds to 9.999 s -> segment 0.
    assert segment_for_time(9.9994, DUR) == 0


def test_durations_are_rounded_to_milliseconds():
    # 0.1 stored as 0.1000000000000000055...; three of them must end at 0.3.
    d = [0.1, 0.1, 0.1, 1.0]
    assert segment_for_time(0.2, d) == 2
    assert segment_for_time(0.3, d) == 3


def test_single_segment():
    assert segment_for_time(0, [4.0]) == 0
    assert segment_for_time(3.999, [4.0]) == 0
    assert segment_for_time(4.0, [4.0]) is None


def test_integer_durations():
    assert segment_for_time(7, [3, 3, 3]) == 2


def test_durations_not_mutated():
    d = [0.1, 0.2, 0.3]
    segment_for_time(0.25, d)
    assert d == [0.1, 0.2, 0.3]


def test_accepts_tuple():
    assert segment_for_time(5, (2.0, 2.0, 2.0)) == 2


# ---------------------------------------------------------------- properties

ms_durations = st.lists(st.integers(min_value=1, max_value=20000), min_size=1, max_size=40)


@given(ms_durations, st.data())
def test_property_boundaries_and_interior(dms, data):
    durations = [m / 1000 for m in dms]
    starts = [0]
    for m in dms:
        starts.append(starts[-1] + m)
    for i, m in enumerate(dms):
        # exact start of segment i (as a 3-decimal float) -> i
        assert segment_for_time(starts[i] / 1000, durations) == i
        # last millisecond of segment i -> i
        assert segment_for_time((starts[i] + m - 1) / 1000, durations) == i
    assert segment_for_time(starts[-1] / 1000, durations) is None
    pos = data.draw(st.integers(min_value=0, max_value=starts[-1] - 1))
    idx = segment_for_time(pos / 1000, durations)
    assert starts[idx] <= pos < starts[idx + 1]


@given(ms_durations, st.integers(min_value=1, max_value=10**7))
def test_property_negative_always_none(dms, neg_ms):
    assert segment_for_time(-neg_ms / 1000, [m / 1000 for m in dms]) is None
