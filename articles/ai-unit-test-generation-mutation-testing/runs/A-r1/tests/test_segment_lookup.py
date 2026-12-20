"""Tests for segment_lookup.segment_for_time (spec/segment_lookup.md)."""
from decimal import Decimal

import pytest
from hypothesis import given, strategies as st

from segment_lookup import segment_for_time


@pytest.mark.parametrize("t,expected", [
    (0, 0), (0.0, 0), (5.999, 0), (6.0, 1), (6, 1), (10.0, 1), (11.999, 1), (12.0, 2), (15.5, 2),
])
def test_basic_lookup(t, expected):
    assert segment_for_time(t, [6.0, 6.0, 4.0]) == expected


@pytest.mark.parametrize("t", [16.0, 16, 100.0])
def test_at_or_after_end_returns_none(t):
    assert segment_for_time(t, [6.0, 6.0, 4.0]) is None


@pytest.mark.parametrize("t", [-0.001, -1, -100.5])
def test_negative_returns_none(t):
    assert segment_for_time(t, [6.0, 6.0, 4.0]) is None


def test_empty_durations():
    assert segment_for_time(0, []) is None
    assert segment_for_time(1.5, []) is None


def test_single_segment():
    assert segment_for_time(0, [2.5]) == 0
    assert segment_for_time(2.499, [2.5]) == 0
    assert segment_for_time(2.5, [2.5]) is None


def test_exact_boundary_point_three():
    # 0.1 + 0.2 != 0.3 in floating point; the boundary must still belong to segment 2
    assert segment_for_time(0.3, [0.1, 0.2, 0.3]) == 2


def test_many_tenths_boundaries():
    durs = [0.1] * 100
    for i in range(100):
        assert segment_for_time(i / 10, durs) == i, i
    assert segment_for_time(10.0, durs) is None


def test_boundary_at_total_with_float_drift():
    durs = [0.1] * 10  # float sum is 0.9999999999999999
    assert segment_for_time(1.0, durs) is None
    assert segment_for_time(0.999, durs) == 9


def test_realistic_extinf_values():
    durs = [9.009, 9.009, 9.009, 4.004]
    assert segment_for_time(9.009, durs) == 1
    assert segment_for_time(18.018, durs) == 2
    assert segment_for_time(27.027, durs) == 3
    assert segment_for_time(31.031, durs) is None
    assert segment_for_time(31.030, durs) == 3


def test_integer_inputs():
    assert segment_for_time(4, [2, 2, 2]) == 2
    assert segment_for_time(6, [2, 2, 2]) is None


def test_t_rounded_to_milliseconds():
    # 5.9996 rounds to 6.000 -> belongs to segment 1
    assert segment_for_time(5.9996, [6.0, 6.0]) == 1
    # 5.9994 rounds to 5.999 -> segment 0
    assert segment_for_time(5.9994, [6.0, 6.0]) == 0


def test_zero_length_segment_is_skipped():
    assert segment_for_time(2.0, [2.0, 0.0, 2.0]) == 2


# --- property-based ---------------------------------------------------------

ms_durations = st.lists(st.integers(1, 20000), min_size=1, max_size=60)


@given(ms_durations, st.data())
def test_property_segment_start_maps_to_segment(ms, data):
    durs = [m / 1000 for m in ms]
    i = data.draw(st.integers(0, len(ms) - 1))
    start = sum(ms[:i])  # exact integer ms
    t = float(Decimal(start) / 1000)
    assert segment_for_time(t, durs) == i


@given(ms_durations, st.data())
def test_property_matches_integer_ms_reference(ms, data):
    durs = [m / 1000 for m in ms]
    total = sum(ms)
    t_ms = data.draw(st.integers(-50, total + 50))
    t = t_ms / 1000
    expected = None
    acc = 0
    if t_ms >= 0:
        for i, m in enumerate(ms):
            if acc <= t_ms < acc + m:
                expected = i
                break
            acc += m
    assert segment_for_time(t, durs) == expected


@given(ms_durations)
def test_property_total_is_out_of_range(ms):
    durs = [m / 1000 for m in ms]
    assert segment_for_time(sum(ms) / 1000, durs) is None


@given(ms_durations, st.data())
def test_property_monotonic_in_t(ms, data):
    durs = [m / 1000 for m in ms]
    total = sum(ms)
    a, b = sorted(data.draw(st.lists(st.integers(0, total - 1), min_size=2, max_size=2)))
    assert segment_for_time(a / 1000, durs) <= segment_for_time(b / 1000, durs)
