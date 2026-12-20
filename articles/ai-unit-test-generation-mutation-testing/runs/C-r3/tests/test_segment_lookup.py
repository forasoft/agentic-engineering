import pytest
from hypothesis import given, strategies as st

from segment_lookup import segment_for_time


def test_empty_durations():
    assert segment_for_time(0, []) is None
    assert segment_for_time(5.0, []) is None


def test_negative_time():
    assert segment_for_time(-0.001, [6, 6]) is None
    assert segment_for_time(-1, [6, 6]) is None


def test_start_of_first_segment():
    assert segment_for_time(0, [6.0, 6.0, 6.0]) == 0
    assert segment_for_time(0.0, [6.0]) == 0


def test_inside_segments():
    d = [6.0, 4.0, 5.0]
    assert segment_for_time(3, d) == 0
    assert segment_for_time(7.5, d) == 1
    assert segment_for_time(14.9, d) == 2


def test_exact_boundaries_belong_to_next_segment():
    d = [6.0, 4.0, 5.0]
    assert segment_for_time(6.0, d) == 1
    assert segment_for_time(10.0, d) == 2


def test_just_before_boundary():
    assert segment_for_time(5.999, [6.0, 4.0]) == 0
    assert segment_for_time(9.999, [6.0, 4.0]) == 1


def test_total_duration_is_exclusive():
    assert segment_for_time(15.0, [6.0, 4.0, 5.0]) is None
    assert segment_for_time(100, [6.0, 4.0, 5.0]) is None


def test_last_instant_before_end():
    assert segment_for_time(14.999, [6.0, 4.0, 5.0]) == 2


def test_float_accumulation_boundary_0_3():
    # 0.1 + 0.2 == 0.30000000000000004 in binary floating point
    d = [0.1, 0.2, 0.3]
    assert segment_for_time(0.1, d) == 1
    assert segment_for_time(0.3, [0.1, 0.2, 0.3]) == 2


def test_float_boundary_after_two_segments_sum_point_three():
    # boundary at 0.3 after 0.1 + 0.2 must go to the *next* segment
    assert segment_for_time(0.3, [0.1, 0.2, 1.0]) == 2
    assert segment_for_time(0.299, [0.1, 0.2, 1.0]) == 1


def test_many_small_segments_accumulation():
    d = [0.1] * 100  # total 10.0 s
    for i in range(100):
        assert segment_for_time(round(i * 0.1, 3), d) == i
    assert segment_for_time(10.0, d) is None
    assert segment_for_time(9.999, d) == 99


def test_typical_ntsc_durations():
    d = [6.006, 6.006, 3.003]
    assert segment_for_time(6.006, d) == 1
    assert segment_for_time(12.012, d) == 2
    assert segment_for_time(15.015, d) is None
    assert segment_for_time(15.014, d) == 2


def test_sub_millisecond_t_is_rounded_to_ms():
    # 0.0004 s rounds to 0 ms -> still segment 0
    assert segment_for_time(0.0004, [1.0]) == 0
    # 0.9996 s rounds to 1000 ms -> past the end
    assert segment_for_time(0.9996, [1.0]) is None
    # 0.9994 rounds to 999 ms -> inside
    assert segment_for_time(0.9994, [1.0]) == 0


def test_t_slightly_below_boundary_by_float_error():
    t = 0.1 + 0.2  # 0.30000000000000004
    assert segment_for_time(t, [0.3, 1.0]) == 1
    t2 = 0.3 - 1e-12
    assert segment_for_time(t2, [0.3, 1.0]) == 1  # rounds to 300 ms


def test_integer_inputs_accepted():
    assert segment_for_time(5, [5, 5]) == 1
    assert segment_for_time(4, [5, 5]) == 0


def test_single_segment():
    assert segment_for_time(0, [2.5]) == 0
    assert segment_for_time(2.499, [2.5]) == 0
    assert segment_for_time(2.5, [2.5]) is None


def test_zero_length_segment_is_skipped():
    # [0,0) is empty; t=0 belongs to the following segment
    assert segment_for_time(0, [0.0, 2.0]) == 1


def test_does_not_mutate_durations():
    d = [1.0, 2.0]
    segment_for_time(1.5, d)
    assert d == [1.0, 2.0]


@given(
    st.lists(st.integers(1, 20000), min_size=1, max_size=40),
    st.integers(-2000, 800000),
)
def test_property_matches_integer_millisecond_model(ms_durations, t_ms):
    durations = [m / 1000 for m in ms_durations]
    t = t_ms / 1000
    expected = None
    start = 0
    if t_ms >= 0:
        for i, m in enumerate(ms_durations):
            if start <= t_ms < start + m:
                expected = i
                break
            start += m
    assert segment_for_time(t, durations) == expected


@given(st.lists(st.integers(1, 20000), min_size=1, max_size=40))
def test_property_every_boundary_maps_to_next_segment(ms_durations):
    durations = [m / 1000 for m in ms_durations]
    start = 0
    for i, m in enumerate(ms_durations):
        assert segment_for_time(start / 1000, durations) == i
        assert segment_for_time((start + m - 1) / 1000, durations) == i
        start += m
    assert segment_for_time(start / 1000, durations) is None
