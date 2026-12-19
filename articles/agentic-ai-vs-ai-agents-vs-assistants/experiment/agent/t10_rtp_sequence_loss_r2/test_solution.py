import unittest
from solution import count_lost


class CountLostTests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(count_lost([]), 0)

    def test_single(self):
        self.assertEqual(count_lost([42]), 0)

    def test_no_loss(self):
        self.assertEqual(count_lost([1, 2, 3, 4, 5]), 0)

    def test_simple_gap(self):
        self.assertEqual(count_lost([1, 2, 5, 6]), 2)

    def test_wrap_no_loss(self):
        self.assertEqual(count_lost([65533, 65534, 65535, 0, 1, 2]), 0)

    def test_wrap_with_loss(self):
        # 65535 is missing across the wrap
        self.assertEqual(count_lost([65534, 0, 1]), 1)

    def test_wrap_with_loss_after_wrap(self):
        # 65535 and 0 are missing; 1 and 2 arrive
        self.assertEqual(count_lost([65534, 1, 2]), 2)

    def test_reorder_no_loss(self):
        self.assertEqual(count_lost([1, 3, 2, 4]), 0)

    def test_reorder_across_wrap_no_loss(self):
        self.assertEqual(count_lost([65534, 0, 65535, 1]), 0)

    def test_duplicates_ignored(self):
        self.assertEqual(count_lost([1, 1, 2, 2, 3, 3]), 0)

    def test_duplicates_with_gap(self):
        self.assertEqual(count_lost([1, 2, 2, 4, 4]), 1)

    def test_all_reversed_never_negative(self):
        self.assertEqual(count_lost([5, 4, 3]), 0)

    def test_late_packet_before_wrap_at_start(self):
        # 65535 arrives after 0: treated as 1 behind (not a new cycle)
        self.assertEqual(count_lost([0, 65535]), 0)

    def test_behind_exactly_100_accepted(self):
        # 100 is 100 behind 200: extended 100..200 with 2 seen -> 99 lost
        self.assertEqual(count_lost([200, 100]), 99)

    def test_behind_101_discarded(self):
        self.assertEqual(count_lost([200, 99]), 0)

    def test_forward_jump_within_3000_across_wrap(self):
        # 65000 -> 1000 is a forward jump of 1536 across the wrap
        self.assertEqual(count_lost([65000, 1000]), 1535)

    def test_forward_jump_of_3000_or_more_discarded(self):
        # jump of 3000 is outside the window: discarded, so the later 3 fills the gap
        self.assertEqual(count_lost([1, 2, 3002, 3]), 0)

    def test_big_jump_does_not_move_state(self):
        self.assertEqual(count_lost([1, 2, 5000, 3, 4]), 0)

    def test_gap_then_wrap(self):
        # 65536 (=0) is present, 1 and 2 are missing across the wrap-adjacent gap
        self.assertEqual(count_lost([65535, 0, 3, 4]), 2)

    def test_order_independent_distinct_count(self):
        seqs = [10, 20, 30]
        self.assertEqual(count_lost(seqs), 18)


if __name__ == "__main__":
    unittest.main()
