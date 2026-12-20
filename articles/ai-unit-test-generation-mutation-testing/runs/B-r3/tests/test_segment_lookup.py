"""Unit tests for segment_lookup.segment_for_time (see spec/segment_lookup.md)."""
import pytest
from hypothesis import given, strategies as st

from segment_lookup import segment_for_time


@pytest.mark.parametrize("t,expected", [
    (0, 0), (0.0, 0), (5, 0), (9.999, 0),
    (10, 1), (10.0, 1), (15.5, 1), (19.999, 1),
    (20, 2), (29.999, 2),
])
def test_uniform_segments(t, expected):
    assert segment_for_time(t, [10, 10, 10]) == expected


@pytest.mark.parametrize("t", [30, 30.0, 30.001, 100, 1e9])
def test_at_or_after_end_returns_none(t):
    assert segment_for_time(t, [10, 10, 10]) is None


@pytest.mark.parametrize("t", [-0.001, -1, -100.5])
def test_negative_time_returns_none(t):
    assert segment_for_time(t, [10, 10, 10]) is None


@pytest.mark.parametrize("t", [0, 1, -1])
def test_empty_durations_returns_none(t):
    assert segment_for_time(t, []) is None


def test_returns_int_index():
    result = segment_for_time(12.0, [6.006, 6.006, 6.006])
    assert type(result) is int
    assert result == 1


def test_single_segment():
    assert segment_for_time(0, [4.5]) == 0
    assert segment_for_time(4.499, [4.5]) == 0
    assert segment_for_time(4.5, [4.5]) is None


def test_variable_durations():
    durs = [6.006, 6.006, 3.003, 6.006]
    assert segment_for_time(6.005, durs) == 0
    assert segment_for_time(6.006, durs) == 1
    assert segment_for_time(12.011, durs) == 1
    assert segment_for_time(12.012, durs) == 2
    assert segment_for_time(15.015, durs) == 3
    assert segment_for_time(21.020, durs) == 3
    assert segment_for_time(21.021, durs) is None


def test_exact_boundary_not_lost_to_float_accumulation():
    # 0.1 + 0.1 + 0.1 == 0.30000000000000004 in floating point
    durs = [0.1] * 10
    assert segment_for_time(0.3, durs) == 3
    assert segment_for_time(0.7, durs) == 7
    assert segment_for_time(0.6, durs) == 6


def test_total_duration_boundary_with_float_accumulation():
    # sum is 0.30000000000000004 in float, but total is exactly 300 ms -> None
    assert segment_for_time(0.3, [0.1, 0.1, 0.1]) is None
    assert segment_for_time(0.299, [0.1, 0.1, 0.1]) == 2


def test_typical_ntsc_segment_boundaries():
    durs = [2.002] * 100
    for i in range(100):
        start = round(i * 2.002, 3)
        assert segment_for_time(start, durs) == i
        assert segment_for_time(round(start + 2.001, 3), durs) == i
    assert segment_for_time(200.2, durs) is None


def test_time_is_rounded_to_milliseconds():
    # 9.9996 s rounds to 10.000 s -> segment 1
    assert segment_for_time(9.9996, [10, 10]) == 1
    # 9.9994 s rounds to 9.999 s -> segment 0
    assert segment_for_time(9.9994, [10, 10]) == 0


def test_duration_float_noise_is_rounded_away():
    # A duration like 0.1+0.2 (=0.30000000000000004) is 300 ms
    assert segment_for_time(0.3, [0.1 + 0.2, 1.0]) == 1


def test_does_not_mutate_input():
    durs = [0.1, 0.2, 0.3]
    segment_for_time(0.25, durs)
    assert durs == [0.1, 0.2, 0.3]


@given(
    ms_durs=st.lists(st.integers(min_value=1, max_value=20_000), min_size=1, max_size=60),
    data=st.data(),
)
def test_property_matches_integer_millisecond_reference(ms_durs, data):
    total = sum(ms_durs)
    t_ms = data.draw(st.integers(min_value=-1000, max_value=total + 1000))
    durations = [d / 1000 for d in ms_durs]
    t = t_ms / 1000

    expected = None
    if 0 <= t_ms < total:
        acc = 0
        for i, d in enumerate(ms_durs):
            if acc <= t_ms < acc + d:
                expected = i
                break
            acc += d
    assert segment_for_time(t, durations) == expected


@given(ms_durs=st.lists(st.integers(min_value=1, max_value=20_000), min_size=1, max_size=60))
def test_property_every_segment_start_maps_to_its_index(ms_durs):
    durations = [d / 1000 for d in ms_durs]
    acc = 0
    for i, d in enumerate(ms_durs):
        assert segment_for_time(acc / 1000, durations) == i
        assert segment_for_time((acc + d - 1) / 1000, durations) == i
        acc += d
    assert segment_for_time(acc / 1000, durations) is None
