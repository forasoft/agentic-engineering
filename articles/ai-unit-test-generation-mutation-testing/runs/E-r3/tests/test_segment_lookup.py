import math

import pytest
from hypothesis import given, strategies as st

from segment_lookup import segment_for_time


DUR = [4.0, 4.0, 2.5]


@pytest.mark.parametrize(
    "t,expected",
    [
        (0, 0),
        (0.0, 0),
        (3.999, 0),
        (4.0, 1),
        (7.999, 1),
        (8.0, 2),
        (10.499, 2),
        (10.5, None),
        (11, None),
        (1e9, None),
        (-0.001, None),
        (-5, None),
    ],
)
def test_basic_lookup(t, expected):
    assert segment_for_time(t, DUR) == expected


def test_empty_durations():
    assert segment_for_time(0, []) is None
    assert segment_for_time(1.0, []) is None


def test_single_segment():
    assert segment_for_time(0, [6.006]) == 0
    assert segment_for_time(6.005, [6.006]) == 0
    assert segment_for_time(6.006, [6.006]) is None


def test_float_accumulation_boundary_point_three():
    # 0.1 + 0.1 + 0.1 == 0.30000000000000004 in float; 0.3 must be in segment 3.
    durs = [0.1] * 10
    assert segment_for_time(0.3, durs) == 3
    assert segment_for_time(0.7, durs) == 7
    assert segment_for_time(0.9, durs) == 9
    assert segment_for_time(1.0, durs) is None


def test_ntsc_durations_boundaries():
    durs = [6.006] * 1000
    for k in (1, 3, 10, 333, 999):
        boundary = round(6.006 * k, 3)
        assert segment_for_time(boundary, durs) == k
        assert segment_for_time(round(boundary - 0.001, 3), durs) == k - 1


def test_t_is_rounded_to_milliseconds():
    # 3.9996 rounds to 4.000 s -> segment 1 (spec: round t first).
    assert segment_for_time(3.9996, DUR) == 1
    assert segment_for_time(3.9994, DUR) == 0


def test_integer_inputs():
    assert segment_for_time(5, [2, 2, 2]) == 2


def test_zero_length_segment_is_skipped():
    assert segment_for_time(2.0, [2.0, 0.0, 2.0]) == 2


def test_nan_and_inf():
    assert segment_for_time(math.nan, DUR) is None
    assert segment_for_time(math.inf, DUR) is None
    assert segment_for_time(-math.inf, DUR) is None


def test_negative_duration_rejected():
    with pytest.raises(ValueError):
        segment_for_time(0, [1.0, -1.0])


def test_does_not_mutate_input():
    durs = [1.0, 2.0]
    segment_for_time(1.5, durs)
    assert durs == [1.0, 2.0]


durations_ms = st.lists(st.integers(1, 20000), min_size=1, max_size=200)


@given(durations_ms, st.data())
def test_matches_integer_reference(ms, data):
    durs = [m / 1000 for m in ms]
    total = sum(ms)
    t_ms = data.draw(st.integers(-10, total + 10))
    # integer reference implementation
    expected, start = None, 0
    if 0 <= t_ms < total:
        for i, m in enumerate(ms):
            if start <= t_ms < start + m:
                expected = i
                break
            start += m
    assert segment_for_time(t_ms / 1000, durs) == expected


@given(durations_ms, st.data())
def test_every_segment_start_maps_to_that_segment(ms, data):
    durs = [m / 1000 for m in ms]
    i = data.draw(st.integers(0, len(ms) - 1))
    # Start computed the naive float way, which is what callers often do.
    start = sum(durs[:i])
    assert segment_for_time(start, durs) == i
