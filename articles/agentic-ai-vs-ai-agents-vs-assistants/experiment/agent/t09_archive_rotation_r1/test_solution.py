import unittest
from solution import files_to_delete


def F(path, camera, start, size):
    return {"path": path, "camera": camera, "start": start, "size": size}


class T(unittest.TestCase):
    def test_under_quota_deletes_nothing(self):
        files = [F("a", "c1", "2026-01-01T00:00:00", 10)]
        self.assertEqual(files_to_delete(files, 10, 0), [])

    def test_oldest_first_across_cameras(self):
        files = [
            F("b", "c2", "2026-01-02T00:00:00", 10),
            F("a", "c1", "2026-01-01T00:00:00", 10),
            F("c", "c1", "2026-01-03T00:00:00", 10),
        ]
        self.assertEqual(files_to_delete(files, 20, 0), ["a"])
        self.assertEqual(files_to_delete(files, 10, 0), ["a", "b"])

    def test_stops_once_quota_reached(self):
        files = [F(str(i), "c", f"2026-01-0{i}T00:00:00", 5) for i in range(1, 6)]
        self.assertEqual(files_to_delete(files, 12, 0), ["1", "2", "3"])

    def test_keep_per_camera_skips_and_continues(self):
        files = [
            F("a1", "A", "2026-01-01T00:00:00", 10),
            F("b1", "B", "2026-01-02T00:00:00", 10),
            F("b2", "B", "2026-01-03T00:00:00", 10),
            F("a2", "A", "2026-01-04T00:00:00", 10),
        ]
        # quota 20 -> need to free 20. a1 deletable (A keeps a2). b1 deletable (B keeps b2).
        self.assertEqual(files_to_delete(files, 20, 1), ["a1", "b1"])
        # keep 2 for each camera: nothing can be deleted
        self.assertEqual(files_to_delete(files, 0, 2), [])

    def test_skip_then_later_file_deleted(self):
        files = [
            F("a1", "A", "2026-01-01T00:00:00", 10),  # oldest, but A only has 1 -> skip
            F("b1", "B", "2026-01-02T00:00:00", 10),
            F("b2", "B", "2026-01-03T00:00:00", 10),
        ]
        self.assertEqual(files_to_delete(files, 10, 1), ["b1"])

    def test_unreachable_quota_deletes_all_allowed(self):
        files = [
            F("a1", "A", "2026-01-01T00:00:00", 100),
            F("a2", "A", "2026-01-02T00:00:00", 100),
            F("a3", "A", "2026-01-03T00:00:00", 100),
            F("b1", "B", "2026-01-04T00:00:00", 1),
        ]
        # quota 0 unreachable with keep 1 for A and B: delete a1, a2, and b1 cannot go (B would be empty)
        self.assertEqual(files_to_delete(files, 0, 1), ["a1", "a2"])

    def test_deletion_order_is_chronological_not_input_order(self):
        files = [
            F("late", "c", "2026-03-01T00:00:00", 10),
            F("early", "c", "2026-01-01T00:00:00", 10),
            F("mid", "c", "2026-02-01T00:00:00", 10),
        ]
        self.assertEqual(files_to_delete(files, 10, 0), ["early", "mid"])

    def test_exact_quota_is_enough(self):
        files = [F("a", "c", "2026-01-01T00:00:00", 10), F("b", "c", "2026-01-02T00:00:00", 10)]
        self.assertEqual(files_to_delete(files, 10, 0), ["a"])

    def test_empty_input(self):
        self.assertEqual(files_to_delete([], 0, 0), [])

    def test_keep_zero_allows_emptying_camera(self):
        files = [F("a", "A", "2026-01-01T00:00:00", 10), F("b", "B", "2026-01-02T00:00:00", 10)]
        self.assertEqual(files_to_delete(files, 0, 0), ["a", "b"])

    def test_timezone_aware_iso(self):
        files = [F("x", "c", "2026-01-01T10:00:00+02:00", 10), F("y", "c", "2026-01-01T09:00:00+00:00", 10)]
        # 09:00 UTC is later than 10:00+02:00 (08:00 UTC), so x is older.
        self.assertEqual(files_to_delete(files, 10, 0), ["x"])


if __name__ == "__main__":
    unittest.main()
