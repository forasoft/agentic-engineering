import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from _common import main, eq, close

GOOD = """#EXTM3U
#EXT-X-VERSION:3
#EXT-X-TARGETDURATION:6
#EXT-X-MEDIA-SEQUENCE:0
#EXT-X-PLAYLIST-TYPE:VOD
#EXTINF:6.000,
seg0.ts
#EXTINF:6.4,
seg1.ts
#EXTINF:3.2,
seg2.ts
#EXT-X-ENDLIST
"""


def cases(f):
    def check(text, want, label):
        got = f(text)
        assert isinstance(got, list), "%s: must return a list" % label
        eq(sorted(set(got)), sorted(want), label)
        eq(len(got), len(set(got)), label + " (no duplicates)")
    check(GOOD, [], "valid VOD")
    check(GOOD.replace("#EXTINF:6.4,", "#EXTINF:6.5,"), ["SEGMENT_EXCEEDS_TARGET"], "6.5 rounds to 7")
    check(GOOD.replace("#EXT-X-ENDLIST\n", ""), ["MISSING_ENDLIST"], "VOD without ENDLIST")
    live = GOOD.replace("#EXT-X-PLAYLIST-TYPE:VOD\n", "").replace("#EXT-X-ENDLIST\n", "")
    check(live, [], "live playlist without ENDLIST is fine")
    check(GOOD.replace("#EXT-X-TARGETDURATION:6\n", "").replace("#EXTINF:6.4,", "#EXTINF:9.9,"),
          ["MISSING_TARGETDURATION"], "no target duration")
    check(GOOD.replace("MEDIA-SEQUENCE:0", "MEDIA-SEQUENCE:abc"), ["MEDIA_SEQUENCE_NOT_INT"], "bad sequence")
    check(GOOD.replace("#EXTM3U\n", ""), ["MISSING_EXTM3U"], "no header")
    check("#EXTM3U\n#EXT-X-TARGETDURATION:6\n#EXT-X-PLAYLIST-TYPE:VOD\n#EXT-X-ENDLIST\n", ["NO_SEGMENTS"], "no segments")
    check(GOOD.replace("#EXTINF:6.4,", "#EXTINF:8.1,").replace("#EXTINF:3.2,", "#EXTINF:7.6,"),
          ["SEGMENT_EXCEEDS_TARGET"], "two long segments -> one code")


main("validate_media_playlist", cases)
