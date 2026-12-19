import unittest
from solution import files_to_delete


def F(path, camera, start, size):
    return {"path": path, "camera": camera, "start": start, "size": size}


class Tests(unittest.TestCase):
    def test_under_quota_deletes_nothing(self):
        files = [F("a", "c1", "2024-01-01T00:00:00", 10)]
        self.assertEqual(files_to_delete(files, 10, 0), [])

    def test_oldest_first_across_cameras(self):
        files = [
            F("c2_new", "c2", "2024-01-03T00:00:00", 10),
            F("c1_old", "c1", "2024-01-01T00:00:00", 10),
            F("c1_mid", "c1", "2024-01-02T00:00:00", 10),
        ]
        self.assertEqual(files_to_delete(files, 20, 0), ["c1_old"])
        self.assertEqual(files_to_delete(files, 10, 0), ["c1_old", "c1_mid"])

    def test_stops_once_within_quota(self):
        files = [F(str(i), "c", f"2024-01-0{i+1}T00:00:00", 5) for i in range(5)]
        self.assertEqual(files_to_delete(files, 15, 0), ["0", "1"])

    def test_keep_per_camera_skips_and_continues(self):
        files = [
            F("a1", "A", "2024-01-01T00:00:00", 10),
            F("b1", "B", "2024-01-02T00:00:00", 10),
            F("b2", "B", "2024-01-03T00:00:00", 10),
            F("b3", "B", "2024-01-04T00:00:00", 10),
        ]
        # A has only one file and keep=1, so a1 is protected; B's files go.
        self.assertEqual(files_to_delete(files, 20, 1), ["b1", "b2"])

    def test_quota_unreachable_deletes_all_allowed(self):
        files = [
            F("a1", "A", "2024-01-01T00:00:00", 100),
            F("a2", "A", "2024-01-02T00:00:00", 100),
            F("b1", "B", "2024-01-03T00:00:00", 100),
        ]
        # keep=1: A can lose a1 only; B can lose nothing.
        self.assertEqual(files_to_delete(files, 0, 1), ["a1"])

    def test_keep_counts_are_decremented_as_we_go(self):
        files = [
            F("a1", "A", "2024-01-01T00:00:00", 10),
            F("a2", "A", "2024-01-02T00:00:00", 10),
            F("a3", "A", "2024-01-03T00:00:00", 10),
        ]
        self.assertEqual(files_to_delete(files, 0, 2), ["a1"])

    def test_keep_zero_allows_everything(self):
        files = [F("a", "A", "2024-01-01T00:00:00", 1), F("b", "B", "2024-01-02T00:00:00", 1)]
        self.assertEqual(files_to_delete(files, 0, 0), ["a", "b"])

    def test_camera_already_below_minimum_is_untouched(self):
        files = [
            F("a1", "A", "2024-01-01T00:00:00", 10),
            F("b1", "B", "2024-01-02T00:00:00", 10),
            F("b2", "B", "2024-01-03T00:00:00", 10),
        ]
        # B has exactly keep=2 files, so deleting b1 would drop it below 2.
        self.assertEqual(files_to_delete(files, 0, 2), [])

    def test_chronological_not_lexical_with_offsets(self):
        files = [
            F("late", "A", "2024-01-01T12:00:00+05:00", 10),  # 07:00Z
            F("early", "A", "2024-01-01T08:00:00Z", 10),      # 08:00Z
        ]
        self.assertEqual(files_to_delete(files, 10, 0), ["late"])

    def test_empty_list(self):
        self.assertEqual(files_to_delete([], 0, 1), [])

    def test_tie_keeps_input_order(self):
        files = [F("x", "A", "2024-01-01T00:00:00", 10), F("y", "B", "2024-01-01T00:00:00", 10)]
        self.assertEqual(files_to_delete(files, 10, 0), ["x"])


if __name__ == "__main__":
    unittest.main()
