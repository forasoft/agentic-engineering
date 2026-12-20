"""Tests for segment_lookup.segment_for_time: map a playback time to a segment index."""
import pytest
from hypothesis import given, strategies as st

from segment_lookup import segment_for_time


class TestBasics:
    @pytest.mark.parametrize(
        "t, expected",
        [(0, 0), (5.9, 0), (6, 1), (11.999, 1), (12, 2), (17.5, 2)],
    )
    def test_uniform_segments(self, t, expected):
        assert segment_for_time(t, [6, 6, 6]) == expected

    def test_variable_durations(self):
        durs = [2.0, 4.0, 1.5]
        assert segment_for_time(1.99, durs) == 0
        assert segment_for_time(2.0, durs) == 1
        assert segment_for_time(5.99, durs) == 1
        assert segment_for_time(6.0, durs) == 2

    def test_boundary_belongs_to_next_segment(self):
        assert segment_for_time(10, [10, 10]) == 1

    def test_end_of_stream_returns_none(self):
        assert segment_for_time(18, [6, 6, 6]) is None

    def test_beyond_end_returns_none(self):
        assert segment_for_time(1000, [6, 6, 6]) is None

    def test_negative_time_returns_none(self):
        assert segment_for_time(-0.001, [6, 6, 6]) is None

    @pytest.mark.parametrize("durs", [[], None])
    def test_no_segments_returns_none(self, durs):
        assert segment_for_time(0, durs) is None

    def test_zero_length_segment_is_skipped(self):
        assert segment_for_time(2, [2, 0, 3]) == 2


class TestFloatingPointBoundaries:
    """Typical HLS EXTINF values are decimals that are not exact in binary."""

    def test_boundary_after_decimal_durations(self):
        # 0.1 + 0.2 == 0.30000000000000004 in binary floating point;
        # t=0.3 is the start of segment 2, not the tail of segment 1.
        assert segment_for_time(0.3, [0.1, 0.2, 0.3]) == 2

    def test_boundary_after_many_ntsc_segments(self):
        durs = [2.002] * 10
        # Start of segment 5 is 5 * 2.002 = 10.01
        assert segment_for_time(10.01, durs) == 5


@given(
    durs=st.lists(st.integers(min_value=1, max_value=20), min_size=1, max_size=50),
    data=st.data(),
)
def test_index_satisfies_cumulative_bounds(durs, data):
    total = sum(durs)
    t = data.draw(st.integers(min_value=0, max_value=total - 1))
    i = segment_for_time(t, durs)
    assert i is not None
    assert sum(durs[:i]) <= t < sum(durs[: i + 1])


@given(durs=st.lists(st.integers(min_value=1, max_value=20), min_size=1, max_size=50))
def test_every_segment_start_maps_to_that_segment(durs):
    start = 0
    for i, d in enumerate(durs):
        assert segment_for_time(start, durs) == i
        start += d
    assert segment_for_time(start, durs) is None


@given(
    durs=st.lists(st.floats(min_value=0.5, max_value=12, allow_nan=False), min_size=1, max_size=30),
    t1=st.floats(min_value=0, max_value=400, allow_nan=False),
    t2=st.floats(min_value=0, max_value=400, allow_nan=False),
)
def test_monotonic_in_time(durs, t1, t2):
    lo, hi = sorted((t1, t2))
    a, b = segment_for_time(lo, durs), segment_for_time(hi, durs)
    if b is not None:
        assert a is not None and a <= b
