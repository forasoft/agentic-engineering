import pytest
from hypothesis import given, strategies as st

from hls_validate import validate_media_playlist

VALID_VOD = """#EXTM3U
#EXT-X-VERSION:3
#EXT-X-TARGETDURATION:6
#EXT-X-MEDIA-SEQUENCE:0
#EXT-X-PLAYLIST-TYPE:VOD
#EXTINF:6.000,
seg0.ts
#EXTINF:5.96,
seg1.ts
#EXTINF:2.5,
seg2.ts
#EXT-X-ENDLIST
"""


def errs(text):
    result = validate_media_playlist(text)
    assert isinstance(result, list)
    assert len(result) == len(set(result)), "duplicates in %r" % result
    return set(result)


def test_valid_vod_playlist():
    assert validate_media_playlist(VALID_VOD) == []


def test_valid_live_playlist_without_endlist():
    text = "#EXTM3U\n#EXT-X-TARGETDURATION:4\n#EXT-X-MEDIA-SEQUENCE:1234\n#EXTINF:4.0,\na.ts\n"
    assert errs(text) == set()


def test_crlf_line_endings():
    assert errs(VALID_VOD.replace("\n", "\r\n")) == set()


# --- MISSING_EXTM3U -------------------------------------------------------

def test_missing_extm3u():
    assert errs(VALID_VOD.replace("#EXTM3U\n", "")) == {"MISSING_EXTM3U"}


def test_extm3u_not_first_line():
    text = VALID_VOD.replace("#EXTM3U\n", "").replace("#EXT-X-ENDLIST\n", "#EXT-X-ENDLIST\n#EXTM3U\n")
    assert "MISSING_EXTM3U" in errs(text)


def test_leading_blank_lines_are_skipped():
    assert errs("\n\n   \n" + VALID_VOD) == set()


def test_extm3u_with_trailing_garbage_is_not_extm3u():
    assert "MISSING_EXTM3U" in errs(VALID_VOD.replace("#EXTM3U", "#EXTM3U8", 1))


def test_empty_input():
    assert errs("") == {"MISSING_EXTM3U", "MISSING_TARGETDURATION", "NO_SEGMENTS"}


# --- MISSING_TARGETDURATION / SEGMENT_EXCEEDS_TARGET ----------------------

def test_missing_targetduration_skips_exceeds_check():
    text = "#EXTM3U\n#EXTINF:100.0,\na.ts\n"
    assert errs(text) == {"MISSING_TARGETDURATION"}


@pytest.mark.parametrize(
    "duration,expected",
    [
        ("6", False),
        ("6.0", False),
        ("6.4", False),
        ("6.49", False),
        ("6.499", False),
        ("6.5", True),   # .5 rounds up -> 7 > 6
        ("6.501", True),
        ("7", True),
        ("0.1", False),
    ],
)
def test_segment_exceeds_target_rounding(duration, expected):
    text = "#EXTM3U\n#EXT-X-TARGETDURATION:6\n#EXTINF:%s,\na.ts\n" % duration
    assert ("SEGMENT_EXCEEDS_TARGET" in errs(text)) is expected


def test_only_one_bad_segment_is_enough_and_reported_once():
    text = "#EXTM3U\n#EXT-X-TARGETDURATION:2\n" + "#EXTINF:9,\nx.ts\n" * 3 + "#EXTINF:1,\ny.ts\n"
    assert validate_media_playlist(text) == ["SEGMENT_EXCEEDS_TARGET"]


def test_extinf_with_title():
    text = "#EXTM3U\n#EXT-X-TARGETDURATION:10\n#EXTINF:10.0,Some title, with comma\na.ts\n"
    assert errs(text) == set()


def test_extinf_without_comma():
    text = "#EXTM3U\n#EXT-X-TARGETDURATION:10\n#EXTINF:12\na.ts\n"
    assert errs(text) == {"SEGMENT_EXCEEDS_TARGET"}


# --- MEDIA_SEQUENCE_NOT_INT -----------------------------------------------

@pytest.mark.parametrize("value", ["-1", "1.5", "abc", "", " ", "1e3", "0x10", "+3"])
def test_media_sequence_not_int(value):
    text = "#EXTM3U\n#EXT-X-TARGETDURATION:6\n#EXT-X-MEDIA-SEQUENCE:%s\n#EXTINF:6,\na.ts\n" % value
    assert errs(text) == {"MEDIA_SEQUENCE_NOT_INT"}


def test_media_sequence_tag_without_value():
    text = "#EXTM3U\n#EXT-X-TARGETDURATION:6\n#EXT-X-MEDIA-SEQUENCE\n#EXTINF:6,\na.ts\n"
    assert errs(text) == {"MEDIA_SEQUENCE_NOT_INT"}


@pytest.mark.parametrize("value", ["0", "7", "4294967295", "18446744073709551615"])
def test_media_sequence_valid(value):
    text = "#EXTM3U\n#EXT-X-TARGETDURATION:6\n#EXT-X-MEDIA-SEQUENCE:%s\n#EXTINF:6,\na.ts\n" % value
    assert errs(text) == set()


def test_media_sequence_absent_is_fine():
    text = "#EXTM3U\n#EXT-X-TARGETDURATION:6\n#EXTINF:6,\na.ts\n"
    assert errs(text) == set()


# --- NO_SEGMENTS ----------------------------------------------------------

def test_no_segments():
    text = "#EXTM3U\n#EXT-X-TARGETDURATION:6\n#EXT-X-ENDLIST\n"
    assert errs(text) == {"NO_SEGMENTS"}


# --- MISSING_ENDLIST ------------------------------------------------------

def test_vod_without_endlist():
    assert errs(VALID_VOD.replace("#EXT-X-ENDLIST\n", "")) == {"MISSING_ENDLIST"}


def test_event_playlist_without_endlist_is_fine():
    text = VALID_VOD.replace("VOD", "EVENT").replace("#EXT-X-ENDLIST\n", "")
    assert errs(text) == set()


def test_no_playlist_type_without_endlist_is_fine():
    text = VALID_VOD.replace("#EXT-X-PLAYLIST-TYPE:VOD\n", "").replace("#EXT-X-ENDLIST\n", "")
    assert errs(text) == set()


# --- combinations ---------------------------------------------------------

def test_all_errors_at_once():
    text = "#EXT-X-MEDIA-SEQUENCE:x\n#EXT-X-PLAYLIST-TYPE:VOD\n"
    assert errs(text) == {
        "MISSING_EXTM3U",
        "MISSING_TARGETDURATION",
        "MEDIA_SEQUENCE_NOT_INT",
        "NO_SEGMENTS",
        "MISSING_ENDLIST",
    }


@given(
    target=st.integers(1, 20),
    durations=st.lists(st.integers(0, 30000), min_size=1, max_size=20),  # milliseconds
)
def test_exceeds_matches_round_half_up_reference(target, durations):
    body = "".join("#EXTINF:%d.%03d,\ns%d.ts\n" % (d // 1000, d % 1000, i) for i, d in enumerate(durations))
    text = "#EXTM3U\n#EXT-X-TARGETDURATION:%d\n%s#EXT-X-ENDLIST\n" % (target, body)
    # integer reference: round-half-up of d/1000 is (d + 500) // 1000
    expect = any((d + 500) // 1000 > target for d in durations)
    assert errs(text) == ({"SEGMENT_EXCEEDS_TARGET"} if expect else set())
