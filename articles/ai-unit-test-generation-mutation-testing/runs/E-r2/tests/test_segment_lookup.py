import pytest
from hypothesis import given, strategies as st

from segment_lookup import segment_for_time


def test_empty_durations():
    assert segment_for_time(0, []) is None
    assert segment_for_time(5, []) is None


@pytest.mark.parametrize("t,expected", [
    (0, 0), (0.0, 0), (5.999, 0), (6.0, 1), (6, 1), (11.999, 1), (12.0, 2), (13.5, 2),
])
def test_basic_lookup(t, expected):
    assert segment_for_time(t, [6.0, 6.0, 4.0]) == expected


@pytest.mark.parametrize("t", [-0.001, -1, -100.0])
def test_negative_time(t):
    assert segment_for_time(t, [6.0, 6.0]) is None


@pytest.mark.parametrize("t", [12.0, 12, 12.001, 1000])
def test_at_or_after_end(t):
    assert segment_for_time(t, [6.0, 6.0]) is None


def test_exact_boundary_not_lost_to_float_accumulation():
    # 0.1 + 0.2 == 0.30000000000000004 in floats
    assert segment_for_time(0.3, [0.1, 0.2, 0.3]) == 2
    durations = [0.1] * 10
    for i in range(10):
        assert segment_for_time(i / 10, durations) == i
    assert segment_for_time(1.0, durations) is None


def test_typical_extinf_durations():
    durations = [10.010, 10.010, 9.977, 4.004]
    assert segment_for_time(20.019, durations) == 1
    assert segment_for_time(20.020, durations) == 2
    assert segment_for_time(29.996, durations) == 2
    assert segment_for_time(29.997, durations) == 3
    assert segment_for_time(34.000, durations) == 3
    assert segment_for_time(34.001, durations) is None


def test_t_rounded_to_milliseconds():
    # 5.9999 rounds to 6.000 ms -> next segment
    assert segment_for_time(5.9999, [6.0, 6.0]) == 1
    assert segment_for_time(5.9994, [6.0, 6.0]) == 0


def test_single_segment():
    assert segment_for_time(0, [2.5]) == 0
    assert segment_for_time(2.499, [2.5]) == 0
    assert segment_for_time(2.5, [2.5]) is None


def test_zero_length_segment_is_skipped():
    assert segment_for_time(2.0, [2.0, 0.0, 3.0]) == 2


def test_integer_inputs():
    assert segment_for_time(3, [2, 2, 2]) == 1


ms_durations = st.lists(st.integers(1, 20000), min_size=1, max_size=30)


@given(ms_durations, st.data())
def test_property_boundaries_and_interiors(ms, data):
    durations = [m / 1000 for m in ms]
    start = 0
    for i, m in enumerate(ms):
        # segment start (computed exactly in ms, then converted to float seconds)
        assert segment_for_time(start / 1000, durations) == i
        assert segment_for_time((start + m - 1) / 1000, durations) == i
        offset = data.draw(st.integers(0, m - 1), label=f"offset{i}")
        assert segment_for_time((start + offset) / 1000, durations) == i
        start += m
    assert segment_for_time(start / 1000, durations) is None


@given(ms_durations, st.integers(-10**7, 10**7))
def test_property_result_contains_t(ms, t_ms):
    durations = [m / 1000 for m in ms]
    idx = segment_for_time(t_ms / 1000, durations)
    total = sum(ms)
    if t_ms < 0 or t_ms >= total:
        assert idx is None
    else:
        assert idx is not None
        assert sum(ms[:idx]) <= t_ms < sum(ms[:idx + 1])
