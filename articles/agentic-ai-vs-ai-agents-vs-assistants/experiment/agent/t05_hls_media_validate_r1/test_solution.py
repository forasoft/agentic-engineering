import unittest
from solution import validate_media_playlist as v

VALID = "#EXTM3U\n#EXT-X-TARGETDURATION:10\n#EXT-X-MEDIA-SEQUENCE:0\n#EXTINF:9.9,\na.ts\n#EXT-X-ENDLIST\n"


class T(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(v(VALID), [])

    def test_missing_extm3u(self):
        self.assertIn("MISSING_EXTM3U", v(VALID.replace("#EXTM3U", "#EXTM3X", 1)))

    def test_extm3u_after_blank_lines_ok(self):
        self.assertEqual(v("\n\n" + VALID), [])

    def test_extm3u_not_first(self):
        t = "#EXT-X-TARGETDURATION:10\n#EXTM3U\n#EXTINF:5,\na.ts\n"
        self.assertIn("MISSING_EXTM3U", v(t))

    def test_empty(self):
        self.assertEqual(set(v("")), {"MISSING_EXTM3U", "MISSING_TARGETDURATION", "NO_SEGMENTS"})

    def test_missing_targetduration(self):
        t = "#EXTM3U\n#EXTINF:5,\na.ts\n"
        self.assertEqual(v(t), ["MISSING_TARGETDURATION"])

    def test_segment_exceeds(self):
        t = "#EXTM3U\n#EXT-X-TARGETDURATION:10\n#EXTINF:10.6,\na.ts\n"
        self.assertEqual(v(t), ["SEGMENT_EXCEEDS_TARGET"])

    def test_round_half_up_exceeds(self):
        t = "#EXTM3U\n#EXT-X-TARGETDURATION:6\n#EXTINF:6.5,\na.ts\n"
        self.assertEqual(v(t), ["SEGMENT_EXCEEDS_TARGET"])

    def test_round_half_up_equal_ok(self):
        t = "#EXTM3U\n#EXT-X-TARGETDURATION:7\n#EXTINF:6.5,\na.ts\n"
        self.assertEqual(v(t), [])

    def test_rounds_down_ok(self):
        t = "#EXTM3U\n#EXT-X-TARGETDURATION:10\n#EXTINF:10.4999,\na.ts\n"
        self.assertEqual(v(t), [])

    def test_no_segment_check_without_target(self):
        t = "#EXTM3U\n#EXTINF:100,\na.ts\n"
        self.assertEqual(v(t), ["MISSING_TARGETDURATION"])

    def test_media_sequence_bad(self):
        for bad in ["-1", "1.5", "abc", "", "+3"]:
            t = f"#EXTM3U\n#EXT-X-TARGETDURATION:10\n#EXT-X-MEDIA-SEQUENCE:{bad}\n#EXTINF:5,\na.ts\n"
            self.assertIn("MEDIA_SEQUENCE_NOT_INT", v(t), bad)

    def test_media_sequence_good(self):
        for good in ["0", "42", "0007"]:
            t = f"#EXTM3U\n#EXT-X-TARGETDURATION:10\n#EXT-X-MEDIA-SEQUENCE:{good}\n#EXTINF:5,\na.ts\n"
            self.assertEqual(v(t), [], good)

    def test_no_segments(self):
        t = "#EXTM3U\n#EXT-X-TARGETDURATION:10\n"
        self.assertEqual(v(t), ["NO_SEGMENTS"])

    def test_vod_without_endlist(self):
        t = "#EXTM3U\n#EXT-X-TARGETDURATION:10\n#EXT-X-PLAYLIST-TYPE:VOD\n#EXTINF:5,\na.ts\n"
        self.assertEqual(v(t), ["MISSING_ENDLIST"])

    def test_event_without_endlist_ok(self):
        t = "#EXTM3U\n#EXT-X-TARGETDURATION:10\n#EXT-X-PLAYLIST-TYPE:EVENT\n#EXTINF:5,\na.ts\n"
        self.assertEqual(v(t), [])

    def test_multiple_errors_no_duplicates(self):
        t = "#EXT-X-PLAYLIST-TYPE:VOD\n#EXTINF:50,\na.ts\n#EXTINF:60,\nb.ts\n#EXT-X-MEDIA-SEQUENCE:x\n"
        r = v(t)
        self.assertEqual(sorted(r), sorted(set(r)))
        self.assertEqual(set(r), {"MISSING_EXTM3U", "MISSING_TARGETDURATION", "MEDIA_SEQUENCE_NOT_INT", "MISSING_ENDLIST"})

    def test_crlf(self):
        self.assertEqual(v(VALID.replace("\n", "\r\n")), [])

    def test_return_type_list(self):
        self.assertIsInstance(v(VALID), list)


if __name__ == "__main__":
    unittest.main()
