import pytest

from hls_validate import validate_media_playlist


def pl(*lines, eol="\n"):
    return eol.join(lines) + eol


VALID = pl(
    "#EXTM3U",
    "#EXT-X-VERSION:3",
    "#EXT-X-TARGETDURATION:6",
    "#EXT-X-MEDIA-SEQUENCE:0",
    "#EXTINF:6.000,",
    "seg0.ts",
    "#EXTINF:5.5,",
    "seg1.ts",
    "#EXT-X-ENDLIST",
)


def errs(text):
    r = validate_media_playlist(text)
    assert isinstance(r, list)
    assert len(r) == len(set(r)), "no duplicate codes"
    return set(r)


def test_valid_playlist_returns_empty_list():
    assert validate_media_playlist(VALID) == []


def test_valid_with_crlf():
    assert validate_media_playlist(VALID.replace("\n", "\r\n")) == []


def test_live_playlist_without_endlist_is_valid():
    t = pl("#EXTM3U", "#EXT-X-TARGETDURATION:6", "#EXTINF:6,", "a.ts")
    assert errs(t) == set()


def test_event_playlist_without_endlist_is_valid():
    t = pl("#EXTM3U", "#EXT-X-TARGETDURATION:6", "#EXT-X-PLAYLIST-TYPE:EVENT",
           "#EXTINF:6,", "a.ts")
    assert errs(t) == set()


# MISSING_EXTM3U
def test_missing_extm3u():
    t = pl("#EXT-X-TARGETDURATION:6", "#EXTINF:6,", "a.ts")
    assert errs(t) == {"MISSING_EXTM3U"}


def test_extm3u_not_first_line():
    t = pl("#EXT-X-TARGETDURATION:6", "#EXTM3U", "#EXTINF:6,", "a.ts")
    assert "MISSING_EXTM3U" in errs(t)


def test_leading_blank_lines_before_extm3u_allowed():
    t = "\n\n" + VALID
    assert "MISSING_EXTM3U" not in errs(t)


# MISSING_TARGETDURATION
def test_missing_targetduration():
    t = pl("#EXTM3U", "#EXTINF:6,", "a.ts")
    assert errs(t) == {"MISSING_TARGETDURATION"}


def test_segment_exceeds_not_checked_without_targetduration():
    t = pl("#EXTM3U", "#EXTINF:600,", "a.ts")
    assert errs(t) == {"MISSING_TARGETDURATION"}


# SEGMENT_EXCEEDS_TARGET
@pytest.mark.parametrize("dur,target,bad", [
    ("6.0", 6, False),
    ("6.4", 6, False),
    ("6.49", 6, False),
    ("6.5", 6, True),     # .5 rounds up -> 7 > 6
    ("6.6", 6, True),
    ("7", 6, True),
    ("6.5", 7, False),
    ("0.5", 6, False),
    ("10", 10, False),
    ("10.5", 10, True),
])
def test_segment_exceeds_target_rounding(dur, target, bad):
    t = pl("#EXTM3U", f"#EXT-X-TARGETDURATION:{target}", f"#EXTINF:{dur},", "a.ts")
    assert errs(t) == ({"SEGMENT_EXCEEDS_TARGET"} if bad else set())


def test_extinf_with_title():
    t = pl("#EXTM3U", "#EXT-X-TARGETDURATION:6", "#EXTINF:9.0,some title", "a.ts")
    assert errs(t) == {"SEGMENT_EXCEEDS_TARGET"}


def test_one_bad_segment_among_good_reported_once():
    t = pl("#EXTM3U", "#EXT-X-TARGETDURATION:6",
           "#EXTINF:6,", "a.ts", "#EXTINF:9,", "b.ts", "#EXTINF:10,", "c.ts")
    r = validate_media_playlist(t)
    assert r.count("SEGMENT_EXCEEDS_TARGET") == 1


# MEDIA_SEQUENCE_NOT_INT
@pytest.mark.parametrize("val", ["abc", "-1", "1.5", "", "1e3", " x"])
def test_media_sequence_invalid(val):
    t = pl("#EXTM3U", "#EXT-X-TARGETDURATION:6", f"#EXT-X-MEDIA-SEQUENCE:{val}",
           "#EXTINF:6,", "a.ts")
    assert errs(t) == {"MEDIA_SEQUENCE_NOT_INT"}


@pytest.mark.parametrize("val", ["0", "1", "123456789"])
def test_media_sequence_valid(val):
    t = pl("#EXTM3U", "#EXT-X-TARGETDURATION:6", f"#EXT-X-MEDIA-SEQUENCE:{val}",
           "#EXTINF:6,", "a.ts")
    assert errs(t) == set()


def test_media_sequence_absent_is_fine():
    t = pl("#EXTM3U", "#EXT-X-TARGETDURATION:6", "#EXTINF:6,", "a.ts")
    assert "MEDIA_SEQUENCE_NOT_INT" not in errs(t)


# NO_SEGMENTS
def test_no_segments():
    t = pl("#EXTM3U", "#EXT-X-TARGETDURATION:6")
    assert errs(t) == {"NO_SEGMENTS"}


# MISSING_ENDLIST
def test_vod_without_endlist():
    t = pl("#EXTM3U", "#EXT-X-TARGETDURATION:6", "#EXT-X-PLAYLIST-TYPE:VOD",
           "#EXTINF:6,", "a.ts")
    assert errs(t) == {"MISSING_ENDLIST"}


def test_vod_with_endlist_ok():
    t = pl("#EXTM3U", "#EXT-X-TARGETDURATION:6", "#EXT-X-PLAYLIST-TYPE:VOD",
           "#EXTINF:6,", "a.ts", "#EXT-X-ENDLIST")
    assert errs(t) == set()


def test_endlist_without_vod_is_ok():
    t = pl("#EXTM3U", "#EXT-X-TARGETDURATION:6", "#EXTINF:6,", "a.ts", "#EXT-X-ENDLIST")
    assert errs(t) == set()


# combinations
def test_multiple_errors_together():
    t = pl("#EXT-X-PLAYLIST-TYPE:VOD", "#EXT-X-MEDIA-SEQUENCE:x")
    assert errs(t) == {
        "MISSING_EXTM3U", "MISSING_TARGETDURATION", "MEDIA_SEQUENCE_NOT_INT",
        "NO_SEGMENTS", "MISSING_ENDLIST",
    }


def test_empty_input():
    r = errs("")
    assert {"MISSING_EXTM3U", "MISSING_TARGETDURATION", "NO_SEGMENTS"} <= r
    assert "SEGMENT_EXCEEDS_TARGET" not in r


def test_only_known_codes_returned():
    known = {"MISSING_EXTM3U", "MISSING_TARGETDURATION", "SEGMENT_EXCEEDS_TARGET",
             "MEDIA_SEQUENCE_NOT_INT", "NO_SEGMENTS", "MISSING_ENDLIST"}
    for t in ("", "garbage", VALID, pl("#EXTM3U")):
        assert set(validate_media_playlist(t)) <= known
