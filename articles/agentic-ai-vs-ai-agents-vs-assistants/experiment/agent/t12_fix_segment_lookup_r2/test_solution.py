import unittest
from solution import segment_for_time as f


class T(unittest.TestCase):
    def test_empty(self):
        self.assertIsNone(f(0, []))
        self.assertIsNone(f(0.0, []))

    def test_negative(self):
        self.assertIsNone(f(-0.001, [1, 1]))

    def test_start_and_inside(self):
        d = [2, 2, 2]
        self.assertEqual(f(0, d), 0)
        self.assertEqual(f(1.999, d), 0)
        self.assertEqual(f(2, d), 1)
        self.assertEqual(f(3.5, d), 1)
        self.assertEqual(f(4, d), 2)
        self.assertEqual(f(5.999, d), 2)

    def test_end_is_none(self):
        self.assertIsNone(f(6, [2, 2, 2]))
        self.assertIsNone(f(6.0, [2, 2, 2]))
        self.assertIsNone(f(100, [2, 2, 2]))

    def test_decimal_boundary_no_float_drift(self):
        d = [0.1, 0.2, 0.3, 0.4]
        # exact boundaries in ms must go to the later segment
        self.assertEqual(f(0.1, d), 1)
        self.assertEqual(f(0.3, d), 2)
        self.assertEqual(f(0.6, d), 3)
        self.assertEqual(f(0.5994, d), 2)  # rounds to 599 ms
        self.assertEqual(f(0.5999, d), 3)  # rounds to 600 ms = boundary
        self.assertIsNone(f(1.0, d))
        self.assertEqual(f(0.9994, d), 3)  # 999 ms
        self.assertIsNone(f(0.9999, d))  # rounds to 1000 ms = total

    def test_many_float_durations(self):
        d = [0.1] * 10
        for k in range(10):
            self.assertEqual(f(round(k * 0.1, 3), d), k)
        self.assertIsNone(f(1.0, d))

    def test_zero_length_segments_skipped(self):
        d = [1, 0, 0, 2]
        self.assertEqual(f(0.5, d), 0)
        self.assertEqual(f(1, d), 3)
        self.assertEqual(f(2.999, d), 3)
        self.assertIsNone(f(3, d))

    def test_sub_millisecond_rounding(self):
        # t rounds to whole ms before comparison
        self.assertEqual(f(0.0004, [1]), 0)
        self.assertIsNone(f(0.9996, [0.999]))  # 0.9996 -> 1000 ms, past end
        self.assertEqual(f(0.9994, [1]), 0)    # 0.9994 -> 999 ms

    def test_ints(self):
        self.assertEqual(f(5, [5, 5]), 1)


if __name__ == "__main__":
    unittest.main()
