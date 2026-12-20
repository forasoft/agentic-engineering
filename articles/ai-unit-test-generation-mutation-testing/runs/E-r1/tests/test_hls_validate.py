import pytest

from hls_validate import validate_media_playlist

VALID = """#EXTM3U
#EXT-X-VERSION:3
#EXT-X-TARGETDURATION:6
#EXT-X-MEDIA-SEQUENCE:0
#EXT-X-PLAYLIST-TYPE:VOD
#EXTINF:6.0,
seg0.ts
#EXTINF:5.5,
seg1.ts
#EXT-X-ENDLIST
"""


def codes(text):
    return set(validate_media_playlist(text))


def test_valid_playlist_has_no_errors():
    assert validate_media_playlist(VALID) == []


def test_crlf_and_leading_blank_lines_are_fine():
    assert validate_media_playlist("\n\n" + VALID.replace("\n", "\r\n")) == []


def test_missing_extm3u():
    assert codes(VALID.replace("#EXTM3U\n", "")) == {"MISSING_EXTM3U"}


def test_extm3u_not_first_line():
    text = VALID.replace("#EXTM3U\n#EXT-X-VERSION:3\n", "#EXT-X-VERSION:3\n#EXTM3U\n")
    assert codes(text) == {"MISSING_EXTM3U"}


def test_missing_target_duration_skips_segment_check():
    text = VALID.replace("#EXT-X-TARGETDURATION:6\n", "").replace("#EXTINF:5.5", "#EXTINF:99")
    assert codes(text) == {"MISSING_TARGETDURATION"}


@pytest.mark.parametrize("dur,exceeds", [
    ("6", False), ("6.0", False), ("6.4", False), ("6.49", False),
    ("6.5", True),  # .5 rounds up
    ("7", True), ("6.500", True),
])
def test_segment_exceeds_target_rounding(dur, exceeds):
    text = VALID.replace("#EXTINF:5.5", "#EXTINF:" + dur)
    assert ("SEGMENT_EXCEEDS_TARGET" in codes(text)) is exceeds


def test_extinf_with_title():
    text = VALID.replace("#EXTINF:5.5,", "#EXTINF:7.2,Some title, with comma")
    assert codes(text) == {"SEGMENT_EXCEEDS_TARGET"}


@pytest.mark.parametrize("value", ["-1", "1.5", "abc", "", " 1x"])
def test_media_sequence_not_int(value):
    text = VALID.replace("#EXT-X-MEDIA-SEQUENCE:0", "#EXT-X-MEDIA-SEQUENCE:" + value)
    assert codes(text) == {"MEDIA_SEQUENCE_NOT_INT"}


def test_media_sequence_large_and_absent_are_ok():
    assert codes(VALID.replace("SEQUENCE:0", "SEQUENCE:4294967295")) == set()
    assert codes(VALID.replace("#EXT-X-MEDIA-SEQUENCE:0\n", "")) == set()


def test_no_segments():
    text = "#EXTM3U\n#EXT-X-TARGETDURATION:6\n#EXT-X-ENDLIST\n"
    assert codes(text) == {"NO_SEGMENTS"}


def test_vod_missing_endlist():
    assert codes(VALID.replace("#EXT-X-ENDLIST\n", "")) == {"MISSING_ENDLIST"}


@pytest.mark.parametrize("ptype", ["EVENT", None])
def test_endlist_not_required_unless_vod(ptype):
    text = VALID.replace("#EXT-X-ENDLIST\n", "")
    if ptype is None:
        text = text.replace("#EXT-X-PLAYLIST-TYPE:VOD\n", "")
    else:
        text = text.replace("VOD", ptype)
    assert codes(text) == set()


def test_empty_input_reports_everything_applicable():
    assert codes("") == {"MISSING_EXTM3U", "MISSING_TARGETDURATION", "NO_SEGMENTS"}


def test_multiple_errors_without_duplicates():
    text = ("#EXT-X-TARGETDURATION:4\n#EXT-X-MEDIA-SEQUENCE:x\n#EXT-X-PLAYLIST-TYPE:VOD\n"
            "#EXTINF:9,\na.ts\n#EXTINF:9,\nb.ts\n")
    result = validate_media_playlist(text)
    assert len(result) == len(set(result))
    assert set(result) == {"MISSING_EXTM3U", "SEGMENT_EXCEEDS_TARGET",
                           "MEDIA_SEQUENCE_NOT_INT", "MISSING_ENDLIST"}
