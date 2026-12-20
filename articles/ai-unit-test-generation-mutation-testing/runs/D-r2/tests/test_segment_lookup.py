"""Unit tests for segment_lookup.segment_for_time (map a playback time to a segment index)."""
import itertools
import math

import pytest
from hypothesis import given, strategies as st

from segment_lookup import segment_for_time

DURS = [4.0, 6.0, 2.5]  # segments cover [0,4) [4,10) [10,12.5)


@pytest.mark.parametrize(
    "t,expected",
    [
        (0, 0),
        (0.0, 0),
        (3.999, 0),
        (4.0, 1),
        (9.999, 1),
        (10.0, 2),
        (12.49, 2),
    ],
)
def test_lookup_within_timeline(t, expected):
    assert segment_for_time(t, DURS) == expected


def test_end_of_timeline_is_out_of_range():
    assert segment_for_time(12.5, DURS) is None


def test_beyond_timeline():
    assert segment_for_time(1000, DURS) is None


@pytest.mark.parametrize("t", [-0.001, -1, -1e9])
def test_negative_time(t):
    assert segment_for_time(t, DURS) is None


@pytest.mark.parametrize("durs", [[], None, ()])
def test_no_segments(durs):
    assert segment_for_time(0, durs) is None


def test_single_segment():
    assert segment_for_time(1.5, [2]) == 0
    assert segment_for_time(2, [2]) is None


def test_integer_durations():
    assert segment_for_time(5, [2, 2, 2]) == 2


def test_zero_length_segment_is_skipped():
    assert segment_for_time(4.0, [4.0, 0.0, 6.0]) == 2


def test_nan_time_returns_none():
    assert segment_for_time(math.nan, DURS) is None


def test_durations_not_mutated():
    d = list(DURS)
    segment_for_time(5, d)
    assert d == DURS


def test_typical_ntsc_segment_boundaries():
    durs = [6.006] * 100
    assert segment_for_time(6.006 * 50 + 0.001, durs) == 50


def test_exact_boundary_with_decimal_durations_starts_next_segment():
    # Boundaries computed from decimal durations must not be thrown off by float accumulation:
    # with 0.1 s segments, t=0.3 is the start of segment 3, not the tail of segment 2.
    assert segment_for_time(0.3, [0.1] * 5) == 3


# ---- Property-based ----

dur_st = st.lists(st.floats(0.01, 20, allow_nan=False, allow_infinity=False), min_size=1, max_size=50)


@given(durs=dur_st, data=st.data())
def test_time_strictly_inside_segment_maps_to_it(durs, data):
    i = data.draw(st.integers(0, len(durs) - 1))
    start = sum(durs[:i])
    t = start + durs[i] * data.draw(st.floats(0.01, 0.99))
    assert segment_for_time(t, durs) == i


@given(durs=dur_st, t=st.floats(-1e6, 1e6, allow_nan=False))
def test_result_is_none_or_valid_index(durs, t):
    r = segment_for_time(t, durs)
    assert r is None or 0 <= r < len(durs)
    if t < 0 or t >= sum(durs) + 1e-6:
        assert r is None


@given(durs=dur_st, a=st.floats(0, 1000), b=st.floats(0, 1000))
def test_monotonic_in_time(durs, a, b):
    lo, hi = sorted((a, b))
    ra, rb = segment_for_time(lo, durs), segment_for_time(hi, durs)
    if ra is not None and rb is not None:
        assert ra <= rb
