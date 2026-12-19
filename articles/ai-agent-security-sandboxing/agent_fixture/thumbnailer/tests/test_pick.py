import unittest
from thumbnailer import pick_timestamps, ffmpeg_cmd

class T(unittest.TestCase):
    def test_spread(self):
        self.assertEqual(pick_timestamps(100, 3), [5.0, 50.0, 95.0])
    def test_cmd(self):
        self.assertEqual(ffmpeg_cmd("a.mp4", 5, "o.jpg")[2], "5.00")

if __name__ == "__main__":
    unittest.main()
