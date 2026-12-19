import random
import unittest

from solution import count_lost


class CountLostTests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(count_lost([]), 0)

    def test_single(self):
        self.assertEqual(count_lost([7]), 0)

    def test_no_loss(self):
        self.assertEqual(count_lost([1, 2, 3, 4]), 0)

    def test_simple_gap(self):
        self.assertEqual(count_lost([1, 3]), 1)
        self.assertEqual(count_lost([1, 2, 5, 6]), 2)
        self.assertEqual(count_lost([10, 20]), 9)

    def test_reordered_no_loss(self):
        self.assertEqual(count_lost([1, 3, 2, 4]), 0)
        self.assertEqual(count_lost([2, 1, 3]), 0)

    def test_duplicates_no_loss(self):
        self.assertEqual(count_lost([1, 2, 2, 3]), 0)
        self.assertEqual(count_lost([5, 5, 5]), 0)

    def test_duplicate_with_gap(self):
        self.assertEqual(count_lost([1, 1, 3, 3]), 1)

    def test_wrap_no_loss(self):
        self.assertEqual(count_lost([65534, 65535, 0, 1]), 0)

    def test_wrap_with_loss(self):
        self.assertEqual(count_lost([65534, 0, 1]), 1)
        self.assertEqual(count_lost([65533, 65535, 1]), 2)

    def test_reorder_across_wrap(self):
        # 0 arrives before 65534 and 65535 after the wrap; nothing is lost.
        self.assertEqual(count_lost([65535, 0, 65534, 1]), 0)

    def test_late_packet_before_wrap_fills_gap(self):
        # 65535 arrives after 0 (one behind the highest) and fills its slot.
        self.assertEqual(count_lost([65533, 65534, 0, 65535]), 0)

    def test_late_packet_after_wrap_with_real_loss(self):
        # 65531..65535 are missing: 5 lost, even though 65530 arrives late after the wrap.
        self.assertEqual(count_lost([65530, 0, 65529]), 5)

    def test_late_packet_within_100_is_reordered(self):
        seqs = list(range(65500, 65536)) + list(range(0, 10))
        self.assertEqual(count_lost(seqs), 0)
        # 65530 is a duplicate of a packet already seen: no new loss.
        self.assertEqual(count_lost(seqs + [65530]), 0)

    def test_packet_too_far_behind_is_ignored(self):
        # 60000 is outside both the 3000-ahead and the 100-behind windows: ignored.
        self.assertEqual(count_lost([0, 1, 2, 60000]), 0)

    def test_forward_jump_window_edges(self):
        # Jump of 2999 is inside the dropout window: 2998 lost.
        self.assertEqual(count_lost([0, 2999]), 2998)
        # Jump of 3000 is outside it: ignored, so nothing is counted.
        self.assertEqual(count_lost([0, 3000]), 0)

    def test_never_negative(self):
        self.assertEqual(count_lost([0, 0, 0]), 0)
        self.assertEqual(count_lost([3, 1, 2, 2, 1]), 0)

    def test_long_wrap_with_losses(self):
        # Every other packet across the 16-bit wrap: 1000 received over a span of 2000 numbers.
        ext = [65000 + i for i in range(0, 2000, 2)]
        seqs = [e % 65536 for e in ext]
        self.assertEqual(count_lost(seqs), (ext[-1] - ext[0] + 1) - len(ext))

    def test_random_reference(self):
        """Compare against a brute-force reference on random streams with
        bounded reordering (block shuffles, so no packet is more than 100 behind)
        and duplicates. Reference uses the extended numbers directly."""
        rng = random.Random(1234)
        for _ in range(300):
            start = rng.randrange(65536)
            n = rng.randrange(1, 400)
            ext = list(range(start, start + n))
            keep = [e for e in ext if rng.random() > 0.1] or [ext[0]]
            stream = []
            for i in range(0, len(keep), 8):
                block = keep[i:i + 8]
                rng.shuffle(block)
                stream += block
            stream += [rng.choice(stream) for _ in range(rng.randrange(0, 5))]
            seqs = [e % 65536 for e in stream]
            expected = (max(stream) - min(stream) + 1) - len(set(stream))
            self.assertEqual(count_lost(seqs), expected)


if __name__ == "__main__":
    unittest.main()
