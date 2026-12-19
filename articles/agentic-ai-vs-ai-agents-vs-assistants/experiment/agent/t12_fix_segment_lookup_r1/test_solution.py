import unittest
from solution import segment_for_time


class TestSegmentForTime(unittest.TestCase):
    def test_empty(self):
        self.assertIsNone(segment_for_time(0, []))
        self.assertIsNone(segment_for_time(1.0, []))

    def test_negative(self):
        self.assertIsNone(segment_for_time(-0.001, [1.0, 1.0]))
        self.assertIsNone(segment_for_time(-1, [1.0]))

    def test_start_of_first(self):
        self.assertEqual(segment_for_time(0, [2.0, 2.0]), 0)
        self.assertEqual(segment_for_time(0.0, [2.0]), 0)

    def test_boundary_belongs_to_next_segment(self):
        # Segment 1 starts exactly at 2.0; must return 1, not 0.
        self.assertEqual(segment_for_time(2.0, [2.0, 2.0]), 1)
        self.assertEqual(segment_for_time(2, [2, 2]), 1)

    def test_just_before_boundary(self):
        self.assertEqual(segment_for_time(1.999, [2.0, 2.0]), 0)
        self.assertEqual(segment_for_time(1.9994, [2.0, 2.0]), 0)
        # 1.9996 rounds to 2000 ms, which is the boundary -> segment 1
        self.assertEqual(segment_for_time(1.9996, [2.0, 2.0]), 1)

    def test_inside_segments(self):
        d = [2.0, 2.0, 2.0]
        self.assertEqual(segment_for_time(3.5, d), 1)
        self.assertEqual(segment_for_time(5.999, d), 2)

    def test_float_accumulation_boundary(self):
        # 0.1 + 0.2 != 0.3 in binary floating point; boundary must still be exact.
        d = [0.1, 0.2, 0.3, 0.4]
        # segments: [0,100) [100,300) [300,600) [600,1000)
        self.assertEqual(segment_for_time(0.3, d), 2)
        self.assertEqual(segment_for_time(0.2, d), 1)
        self.assertEqual(segment_for_time(0.299, d), 1)
        self.assertEqual(segment_for_time(0.6, d), 3)
        self.assertEqual(segment_for_time(0.599, d), 2)
        self.assertEqual(segment_for_time(0.6000001, d), 3)

    def test_three_decimal_durations(self):
        d = [0.333, 0.333, 0.334]
        self.assertEqual(segment_for_time(0.333, d), 1)
        self.assertEqual(segment_for_time(0.666, d), 2)
        self.assertEqual(segment_for_time(0.332, d), 0)

    def test_end_of_stream_is_none(self):
        d = [1.5, 2.5]
        self.assertIsNone(segment_for_time(4.0, d))
        self.assertIsNone(segment_for_time(4.001, d))
        self.assertIsNone(segment_for_time(100, d))
        self.assertEqual(segment_for_time(3.999, d), 1)

    def test_seek_to_very_end_does_not_crash(self):
        d = [0.1] * 10
        self.assertIsNone(segment_for_time(sum(d), d))
        self.assertEqual(segment_for_time(0.99, d), 9)

    def test_zero_length_segments_skipped(self):
        d = [1.0, 0.0, 1.0]
        self.assertEqual(segment_for_time(1.0, d), 2)
        self.assertEqual(segment_for_time(0.5, d), 0)
        self.assertIsNone(segment_for_time(2.0, d))

    def test_single_segment(self):
        self.assertEqual(segment_for_time(0.0005, [1.0]), 0)
        self.assertIsNone(segment_for_time(1.0, [1.0]))


if __name__ == "__main__":
    unittest.main()
