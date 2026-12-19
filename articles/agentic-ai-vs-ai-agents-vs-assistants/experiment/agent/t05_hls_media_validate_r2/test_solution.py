import unittest

from solution import validate_media_playlist as v

VALID = """#EXTM3U
#EXT-X-VERSION:3
#EXT-X-TARGETDURATION:10
#EXT-X-MEDIA-SEQUENCE:0
#EXT-X-PLAYLIST-TYPE:VOD
#EXTINF:9.009,
seg1.ts
#EXTINF:10.0,
seg2.ts
#EXT-X-ENDLIST
"""


class T(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(v(VALID), [])

    def test_missing_extm3u(self):
        self.assertIn("MISSING_EXTM3U", v(VALID.replace("#EXTM3U\n", "")))

    def test_leading_blank_lines_ok(self):
        self.assertEqual(v("\n\n" + VALID), [])

    def test_empty_input(self):
        r = v("")
        self.assertIn("MISSING_EXTM3U", r)
        self.assertIn("MISSING_TARGETDURATION", r)
        self.assertIn("NO_SEGMENTS", r)

    def test_missing_targetduration(self):
        r = v(VALID.replace("#EXT-X-TARGETDURATION:10\n", ""))
        self.assertEqual(r, ["MISSING_TARGETDURATION"])

    def test_no_exceed_check_without_target(self):
        t = "#EXTM3U\n#EXTINF:99,\na.ts\n#EXT-X-ENDLIST\n"
        self.assertEqual(v(t), ["MISSING_TARGETDURATION"])

    def test_exceeds_round_half_up(self):
        # 10.5 rounds to 11 > 10 -> error
        t = VALID.replace("#EXTINF:10.0,", "#EXTINF:10.5,")
        self.assertEqual(v(t), ["SEGMENT_EXCEEDS_TARGET"])

    def test_round_half_up_boundary_ok(self):
        # 10.4 rounds to 10 -> ok
        t = VALID.replace("#EXTINF:10.0,", "#EXTINF:10.4,")
        self.assertEqual(v(t), [])

    def test_exact_target_ok(self):
        t = VALID.replace("#EXTINF:9.009,", "#EXTINF:10,")
        self.assertEqual(v(t), [])

    def test_media_sequence_bad(self):
        for bad in ["-1", "1.5", "abc", "", "+3"]:
            t = VALID.replace("#EXT-X-MEDIA-SEQUENCE:0", "#EXT-X-MEDIA-SEQUENCE:" + bad)
            self.assertIn("MEDIA_SEQUENCE_NOT_INT", v(t), bad)

    def test_media_sequence_ok(self):
        t = VALID.replace("#EXT-X-MEDIA-SEQUENCE:0", "#EXT-X-MEDIA-SEQUENCE:123")
        self.assertEqual(v(t), [])

    def test_no_segments(self):
        t = "#EXTM3U\n#EXT-X-TARGETDURATION:10\n#EXT-X-ENDLIST\n"
        self.assertEqual(v(t), ["NO_SEGMENTS"])

    def test_vod_missing_endlist(self):
        t = VALID.replace("#EXT-X-ENDLIST\n", "")
        self.assertEqual(v(t), ["MISSING_ENDLIST"])

    def test_event_no_endlist_ok(self):
        t = VALID.replace("#EXT-X-ENDLIST\n", "").replace("VOD", "EVENT")
        self.assertEqual(v(t), [])

    def test_crlf(self):
        self.assertEqual(v(VALID.replace("\n", "\r\n")), [])

    def test_multiple_errors_no_duplicates(self):
        t = "#EXT-X-TARGETDURATION:5\n#EXTINF:9,\na.ts\n#EXTINF:8,\nb.ts\n#EXT-X-PLAYLIST-TYPE:VOD\n"
        r = v(t)
        self.assertEqual(sorted(r), sorted(set(r)))
        self.assertEqual(set(r), {"MISSING_EXTM3U", "SEGMENT_EXCEEDS_TARGET", "MISSING_ENDLIST"})


if __name__ == "__main__":
    unittest.main()
