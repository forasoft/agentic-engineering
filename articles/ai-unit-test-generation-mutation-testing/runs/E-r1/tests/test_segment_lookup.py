import pytest
from hypothesis import given, strategies as st

from segment_lookup import segment_for_time

DUR = [6.0, 6.0, 4.5]


@pytest.mark.parametrize("t,expected", [
    (0, 0), (0.0, 0), (5.999, 0), (6.0, 1), (11.999, 1), (12, 2), (16.499, 2),
])
def test_basic_lookup(t, expected):
    assert segment_for_time(t, DUR) == expected


@pytest.mark.parametrize("t", [16.5, 17, 1e9, -0.001, -1])
def test_out_of_range(t):
    assert segment_for_time(t, DUR) is None


def test_empty_durations():
    assert segment_for_time(0, []) is None


def test_float_boundary_accumulation():
    # 0.1 + 0.1 + 0.1 != 0.3 in floats; 0.3 must still start segment 3.
    assert segment_for_time(0.3, [0.1] * 5) == 3
    assert segment_for_time(0.2, [0.1] * 5) == 2
    assert segment_for_time(0.7, [0.1] * 10) == 7


def test_millisecond_rounding_of_t():
    assert segment_for_time(5.9996, [6.0, 6.0]) == 1   # rounds to 6.000
    assert segment_for_time(5.9994, [6.0, 6.0]) == 0
    assert segment_for_time(11.9996, [6.0, 6.0]) is None  # rounds to total


def test_three_decimal_durations():
    durs = [2.002, 2.002, 2.002]
    assert segment_for_time(2.002, durs) == 1
    assert segment_for_time(4.003, durs) == 1
    assert segment_for_time(4.004, durs) == 2


def test_zero_length_segment_is_skipped():
    assert segment_for_time(2, [2, 0, 3]) == 2


def test_nan_and_inf():
    assert segment_for_time(float("nan"), DUR) is None
    assert segment_for_time(float("inf"), DUR) is None


durations_ms = st.lists(st.integers(1, 20000), min_size=1, max_size=50)


@given(durations_ms, st.data())
def test_property_every_boundary_maps_to_its_segment(ms, data):
    durs = [m / 1000 for m in ms]
    i = data.draw(st.integers(0, len(ms) - 1))
    start_ms = sum(ms[:i])
    assert segment_for_time(start_ms / 1000, durs) == i
    assert segment_for_time((start_ms + ms[i] - 1) / 1000, durs) == i


@given(durations_ms)
def test_property_total_is_out_of_range(ms):
    durs = [m / 1000 for m in ms]
    assert segment_for_time(sum(ms) / 1000, durs) is None
    assert segment_for_time(sum(durs), durs) is None


@given(durations_ms, st.integers(0, 10**6))
def test_property_matches_integer_reference(ms, t_ms):
    durs = [m / 1000 for m in ms]
    expected, start = None, 0
    for i, m in enumerate(ms):
        if start <= t_ms < start + m:
            expected = i
            break
        start += m
    assert segment_for_time(t_ms / 1000, durs) == expected
