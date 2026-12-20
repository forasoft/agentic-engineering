"""Unit tests for segment_lookup.segment_for_time (see spec/segment_lookup.md)."""
import pytest
from hypothesis import given, strategies as st

from segment_lookup import segment_for_time


EVEN = [10.0, 10.0, 10.0]


@pytest.mark.parametrize(
    "t, expected",
    [
        (0, 0),
        (0.0, 0),
        (5.0, 0),
        (9.999, 0),
        (10.0, 1),      # boundary belongs to the next segment
        (10.001, 1),
        (19.999, 1),
        (20, 2),
        (29.999, 2),
    ],
)
def test_even_segments(t, expected):
    assert segment_for_time(t, EVEN) == expected


@pytest.mark.parametrize("t", [30, 30.0, 30.001, 100, 1e9])
def test_at_or_after_total_duration_returns_none(t):
    assert segment_for_time(t, EVEN) is None


@pytest.mark.parametrize("t", [-0.001, -1, -10.0, -1e9])
def test_negative_time_returns_none(t):
    assert segment_for_time(t, EVEN) is None


@pytest.mark.parametrize("t", [0, 0.0, 1.5, -1])
def test_empty_durations_returns_none(t):
    assert segment_for_time(t, []) is None


def test_single_segment():
    assert segment_for_time(0, [6.006]) == 0
    assert segment_for_time(6.005, [6.006]) == 0
    assert segment_for_time(6.006, [6.006]) is None


def test_uneven_segments():
    durations = [9.009, 9.009, 3.003]
    assert segment_for_time(9.008, durations) == 0
    assert segment_for_time(9.009, durations) == 1
    assert segment_for_time(18.017, durations) == 1
    assert segment_for_time(18.018, durations) == 2
    assert segment_for_time(21.020, durations) == 2
    assert segment_for_time(21.021, durations) is None


def test_integer_inputs():
    assert segment_for_time(7, [4, 4]) == 1
    assert segment_for_time(8, [4, 4]) is None


# --- floating-point accumulation ---------------------------------------------

def test_exact_boundary_0_3_is_not_put_in_previous_segment():
    # 0.1 + 0.2 == 0.30000000000000004 in floats; 0.3 must still map to seg 2.
    assert segment_for_time(0.3, [0.1, 0.2, 0.3]) == 2


def test_total_with_float_accumulation_returns_none():
    # sum([0.1, 0.2, 0.3]) == 0.6000000000000001 > 0.6, but 0.6 is the end.
    assert segment_for_time(0.6, [0.1, 0.2, 0.3]) is None


def test_many_tenths_boundaries():
    durations = [0.1] * 10
    for i in range(10):
        t = round(i * 0.1, 1)  # 0.0, 0.1, ..., 0.9 as nearest floats
        assert segment_for_time(t, durations) == i, t
    assert segment_for_time(1.0, durations) is None


def test_typical_29_97_fps_segment_boundaries():
    durations = [2.002] * 1000
    assert segment_for_time(2.002 * 0, durations) == 0
    assert segment_for_time(1001.001, durations) == 500
    assert segment_for_time(1001.0, durations) == 500
    assert segment_for_time(1000.998, durations) == 499
    assert segment_for_time(2002.0, durations) is None
    assert segment_for_time(2001.999, durations) == 999


def test_t_is_rounded_to_milliseconds():
    # 9.9996 rounds to 10.000 s -> segment 1; 9.9994 rounds to 9.999 -> 0.
    assert segment_for_time(9.9996, EVEN) == 1
    assert segment_for_time(9.9994, EVEN) == 0


def test_t_rounded_up_to_total_returns_none():
    assert segment_for_time(29.9997, EVEN) is None


def test_zero_length_segment_is_never_returned():
    # Segment 1 covers [5, 5), which is empty.
    durations = [5.0, 0.0, 5.0]
    assert segment_for_time(4.999, durations) == 0
    assert segment_for_time(5.0, durations) == 2


def test_does_not_mutate_durations():
    durations = [0.1, 0.2, 0.3]
    segment_for_time(0.3, durations)
    assert durations == [0.1, 0.2, 0.3]


def test_accepts_tuple_of_durations():
    assert segment_for_time(0.3, (0.1, 0.2, 0.3)) == 2


# --- property-based ----------------------------------------------------------

durations_ms = st.lists(st.integers(1, 20_000), min_size=1, max_size=200)


def starts(ms_list):
    acc, out = 0, []
    for d in ms_list:
        out.append(acc)
        acc += d
    return out, acc


@given(durations_ms, st.data())
def test_property_point_inside_segment(ms_list, data):
    i = data.draw(st.integers(0, len(ms_list) - 1))
    offset = data.draw(st.integers(0, ms_list[i] - 1))
    start, _ = starts(ms_list)
    t = (start[i] + offset) / 1000
    assert segment_for_time(t, [d / 1000 for d in ms_list]) == i


@given(durations_ms, st.data())
def test_property_every_segment_start_maps_to_that_segment(ms_list, data):
    i = data.draw(st.integers(0, len(ms_list) - 1))
    start, _ = starts(ms_list)
    assert segment_for_time(start[i] / 1000, [d / 1000 for d in ms_list]) == i


@given(durations_ms, st.integers(0, 10_000_000))
def test_property_at_or_past_end_is_none(ms_list, extra_ms):
    _, total = starts(ms_list)
    t = (total + extra_ms) / 1000
    assert segment_for_time(t, [d / 1000 for d in ms_list]) is None


@given(durations_ms, st.integers(1, 10_000_000))
def test_property_negative_is_none(ms_list, neg_ms):
    assert segment_for_time(-neg_ms / 1000, [d / 1000 for d in ms_list]) is None


@given(durations_ms)
def test_property_last_millisecond_is_last_segment(ms_list):
    _, total = starts(ms_list)
    t = (total - 1) / 1000
    assert segment_for_time(t, [d / 1000 for d in ms_list]) == len(ms_list) - 1


@given(durations_ms, st.data())
def test_property_matches_integer_millisecond_reference(ms_list, data):
    _, total = starts(ms_list)
    t_ms = data.draw(st.integers(-1000, total + 1000))
    expected = None
    if 0 <= t_ms < total:
        acc = 0
        for idx, d in enumerate(ms_list):
            if acc <= t_ms < acc + d:
                expected = idx
                break
            acc += d
    assert segment_for_time(t_ms / 1000, [d / 1000 for d in ms_list]) == expected
