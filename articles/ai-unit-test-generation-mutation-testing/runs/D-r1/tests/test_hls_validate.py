"""Tests for hls_validate.validate_media_playlist (RFC 8216 media playlist checks)."""
import pytest
from hypothesis import given, strategies as st

from hls_validate import validate_media_playlist


def playlist(*body, header="#EXTM3U"):
    return "\n".join(([header] if header is not None else []) + list(body)) + "\n"


VALID_VOD = playlist(
    "#EXT-X-VERSION:3",
    "#EXT-X-TARGETDURATION:10",
    "#EXT-X-PLAYLIST-TYPE:VOD",
    "#EXT-X-MEDIA-SEQUENCE:0",
    "#EXTINF:9.009,",
    "seg0.ts",
    "#EXTINF:10.0,",
    "seg1.ts",
    "#EXTINF:3.003,title",
    "seg2.ts",
    "#EXT-X-ENDLIST",
)


def test_valid_vod_playlist_has_no_errors():
    assert validate_media_playlist(VALID_VOD) == []


def test_valid_live_playlist_without_endlist():
    text = playlist("#EXT-X-TARGETDURATION:6", "#EXTINF:6.0,", "a.ts", "#EXTINF:5.5,", "b.ts")
    assert validate_media_playlist(text) == []


def test_event_playlist_does_not_require_endlist():
    text = playlist("#EXT-X-TARGETDURATION:6", "#EXT-X-PLAYLIST-TYPE:EVENT", "#EXTINF:6,", "a.ts")
    assert validate_media_playlist(text) == []


def test_crlf_and_blank_lines_and_indentation_tolerated():
    text = "#EXTM3U\r\n\r\n  #EXT-X-TARGETDURATION:4\r\n#EXTINF:4.0,\r\na.ts\r\n"
    assert validate_media_playlist(text) == []


def test_missing_extm3u():
    errs = validate_media_playlist(playlist("#EXT-X-TARGETDURATION:10", "#EXTINF:5,", "a.ts", header=None))
    assert errs == ["MISSING_EXTM3U"]


def test_extm3u_must_be_first_line():
    text = "#EXT-X-TARGETDURATION:10\n#EXTM3U\n#EXTINF:5,\na.ts\n"
    assert "MISSING_EXTM3U" in validate_media_playlist(text)


def test_empty_input_reports_all_structural_errors():
    errs = validate_media_playlist("")
    assert set(errs) == {"MISSING_EXTM3U", "MISSING_TARGETDURATION", "NO_SEGMENTS"}


def test_missing_target_duration():
    assert validate_media_playlist(playlist("#EXTINF:5,", "a.ts")) == ["MISSING_TARGETDURATION"]


def test_no_segments():
    assert validate_media_playlist(playlist("#EXT-X-TARGETDURATION:10")) == ["NO_SEGMENTS"]


def test_vod_without_endlist():
    text = playlist("#EXT-X-TARGETDURATION:10", "#EXT-X-PLAYLIST-TYPE:VOD", "#EXTINF:5,", "a.ts")
    assert validate_media_playlist(text) == ["MISSING_ENDLIST"]


def test_segment_clearly_exceeding_target():
    text = playlist("#EXT-X-TARGETDURATION:6", "#EXTINF:6.0,", "a.ts", "#EXTINF:8.0,", "b.ts")
    assert validate_media_playlist(text) == ["SEGMENT_EXCEEDS_TARGET"]


def test_segment_equal_to_target_is_ok():
    text = playlist("#EXT-X-TARGETDURATION:6", "#EXTINF:6.000,", "a.ts")
    assert validate_media_playlist(text) == []


# RFC 8216 §4.3.3.1: "The EXTINF duration of each Media Segment in the Playlist file,
# when rounded to the nearest integer, MUST be less than or equal to the target duration."
def test_duration_rounding_down_is_ok():
    text = playlist("#EXT-X-TARGETDURATION:10", "#EXTINF:10.4,", "a.ts")
    assert validate_media_playlist(text) == []


def test_duration_rounding_up_over_target_is_error():
    text = playlist("#EXT-X-TARGETDURATION:10", "#EXTINF:10.6,", "a.ts")
    assert validate_media_playlist(text) == ["SEGMENT_EXCEEDS_TARGET"]


def test_exceeds_target_reported_once_for_many_segments():
    body = []
    for _ in range(5):
        body += ["#EXTINF:12,", "x.ts"]
    errs = validate_media_playlist(playlist("#EXT-X-TARGETDURATION:6", *body))
    assert errs.count("SEGMENT_EXCEEDS_TARGET") == 1


def test_multiple_errors_reported_together():
    text = playlist("#EXT-X-PLAYLIST-TYPE:VOD", header=None)
    assert set(validate_media_playlist(text)) == {
        "MISSING_EXTM3U", "MISSING_TARGETDURATION", "NO_SEGMENTS", "MISSING_ENDLIST"}


@given(st.integers(min_value=1, max_value=30),
       st.lists(st.floats(min_value=0.1, max_value=60, allow_nan=False), min_size=1, max_size=20))
def test_exceeds_target_matches_rounding_rule(target, durs):
    body = []
    for d in durs:
        body += [f"#EXTINF:{d:.3f},", "s.ts"]
    errs = validate_media_playlist(playlist(f"#EXT-X-TARGETDURATION:{target}", *body))
    # Round half up, avoiding banker's rounding ambiguity of round().
    expected = any(int(float(f"{d:.3f}") + 0.5) > target for d in durs)
    assert ("SEGMENT_EXCEEDS_TARGET" in errs) == expected
    assert set(errs) <= {"SEGMENT_EXCEEDS_TARGET"}
