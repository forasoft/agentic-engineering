import pytest
from hypothesis import given, strategies as st

from segment_lookup import segment_for_time


def test_empty_durations():
    assert segment_for_time(0, []) is None
    assert segment_for_time(5, []) is None


def test_start_of_first_segment():
    assert segment_for_time(0, [6, 6, 6]) == 0
    assert segment_for_time(0.0, [6.0, 6.0]) == 0


def test_inside_segments():
    d = [6, 6, 6]
    assert segment_for_time(3, d) == 0
    assert segment_for_time(7.5, d) == 1
    assert segment_for_time(17.999, d) == 2


def test_boundaries_belong_to_next_segment():
    d = [6, 6, 6]
    assert segment_for_time(6, d) == 1
    assert segment_for_time(12, d) == 2


def test_end_is_exclusive():
    assert segment_for_time(18, [6, 6, 6]) is None
    assert segment_for_time(100, [6, 6, 6]) is None


def test_negative_is_none():
    assert segment_for_time(-0.001, [6, 6]) is None
    assert segment_for_time(-10, [6, 6]) is None


def test_float_accumulation_boundary_0_3():
    # 0.1 + 0.2 != 0.3 in binary floating point; t=0.3 must be in segment 2
    assert segment_for_time(0.3, [0.1, 0.2, 0.3]) == 2
    assert segment_for_time(0.1, [0.1, 0.2, 0.3]) == 1


def test_many_small_segments_exact_boundaries():
    d = [0.1] * 100
    for i in range(100):
        assert segment_for_time(round(i * 0.1, 3), d) == i
    assert segment_for_time(10.0, d) is None


def test_total_duration_float_accumulation():
    d = [0.7, 0.7, 0.6]  # total 2.0
    assert segment_for_time(2.0, d) is None
    assert segment_for_time(1.999, d) == 2
    assert segment_for_time(1.4, d) == 2


def test_t_rounded_to_millisecond():
    d = [1.0, 1.0]
    # 0.9996 rounds to 1000 ms -> start of segment 1
    assert segment_for_time(0.9996, d) == 1
    assert segment_for_time(0.9994, d) == 0


def test_t_rounding_at_end():
    assert segment_for_time(1.9996, [1.0, 1.0]) is None


def test_millisecond_precision_durations():
    d = [9.009, 9.009, 3.003]
    assert segment_for_time(9.008, d) == 0
    assert segment_for_time(9.009, d) == 1
    assert segment_for_time(18.018, d) == 2
    assert segment_for_time(21.021, d) is None
    assert segment_for_time(21.020, d) == 2


def test_single_segment():
    assert segment_for_time(0, [4.5]) == 0
    assert segment_for_time(4.499, [4.5]) == 0
    assert segment_for_time(4.5, [4.5]) is None


def test_integer_and_float_inputs_agree():
    assert segment_for_time(6, [6, 6]) == segment_for_time(6.0, [6.0, 6.0]) == 1


def test_zero_length_segment_is_never_returned():
    # empty half-open interval contains nothing
    assert segment_for_time(0, [0, 2]) == 1
    assert segment_for_time(1, [1, 0, 1]) == 2


def test_return_type_is_int():
    r = segment_for_time(7, [6, 6])
    assert isinstance(r, int) and not isinstance(r, bool)


def test_durations_not_mutated():
    d = [1.5, 2.5]
    segment_for_time(1.6, d)
    assert d == [1.5, 2.5]


@given(
    ms=st.lists(st.integers(1, 20000), min_size=1, max_size=60),
    t_ms=st.integers(-1000, 1_300_000),
)
def test_property_matches_integer_millisecond_reference(ms, t_ms):
    durations = [m / 1000 for m in ms]
    t = t_ms / 1000
    expected = None
    acc = 0
    if t_ms >= 0:
        for i, m in enumerate(ms):
            if acc <= t_ms < acc + m:
                expected = i
                break
            acc += m
    assert segment_for_time(t, durations) == expected


@given(ms=st.lists(st.integers(1, 20000), min_size=1, max_size=60))
def test_property_each_segment_start_maps_to_itself(ms):
    durations = [m / 1000 for m in ms]
    acc = 0
    for i, m in enumerate(ms):
        assert segment_for_time(acc / 1000, durations) == i
        assert segment_for_time((acc + m - 1) / 1000, durations) == i
        acc += m
    assert segment_for_time(acc / 1000, durations) is None
