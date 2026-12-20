"""Tests for hls_validate.validate_media_playlist (spec/hls_validate.md)."""
import pytest
from hypothesis import given, strategies as st

from hls_validate import validate_media_playlist

ALL_CODES = {
    "MISSING_EXTM3U",
    "MISSING_TARGETDURATION",
    "SEGMENT_EXCEEDS_TARGET",
    "MEDIA_SEQUENCE_NOT_INT",
    "NO_SEGMENTS",
    "MISSING_ENDLIST",
}


def playlist(*lines, header=True, nl="\n"):
    body = (["#EXTM3U"] if header else []) + list(lines)
    return nl.join(body) + nl


VALID = playlist(
    "#EXT-X-VERSION:3",
    "#EXT-X-TARGETDURATION:6",
    "#EXT-X-MEDIA-SEQUENCE:0",
    "#EXTINF:6.000,",
    "seg0.ts",
    "#EXTINF:5.5,",
    "seg1.ts",
    "#EXT-X-ENDLIST",
)


def errors(text):
    result = validate_media_playlist(text)
    assert isinstance(result, list)
    assert len(result) == len(set(result)), "error codes must not repeat"
    assert set(result) <= ALL_CODES
    return set(result)


# --- valid playlists ---------------------------------------------------------

def test_valid_vod_playlist_has_no_errors():
    assert validate_media_playlist(VALID) == []


def test_valid_live_playlist_without_endlist():
    text = playlist("#EXT-X-TARGETDURATION:4", "#EXTINF:4,", "a.ts")
    assert errors(text) == set()


def test_event_playlist_does_not_need_endlist():
    text = playlist("#EXT-X-PLAYLIST-TYPE:EVENT", "#EXT-X-TARGETDURATION:4", "#EXTINF:4,", "a.ts")
    assert errors(text) == set()


def test_crlf_line_endings_and_blank_lines():
    text = "\r\n\r\n" + VALID.replace("\n", "\r\n\r\n")
    assert errors(text) == set()


def test_extinf_with_title():
    text = playlist("#EXT-X-TARGETDURATION:10", "#EXTINF:9.97,Some title", "a.ts")
    assert errors(text) == set()


# --- MISSING_EXTM3U ----------------------------------------------------------

def test_missing_extm3u():
    text = playlist("#EXT-X-TARGETDURATION:6", "#EXTINF:6,", "a.ts", header=False)
    assert errors(text) == {"MISSING_EXTM3U"}


def test_extm3u_not_first_line():
    text = "#EXT-X-TARGETDURATION:6\n#EXTM3U\n#EXTINF:6,\na.ts\n"
    assert "MISSING_EXTM3U" in errors(text)


def test_leading_blank_lines_before_extm3u_are_ok():
    assert "MISSING_EXTM3U" not in errors("\n\n   \n" + VALID)


def test_empty_input_reports_structural_errors():
    assert errors("") == {"MISSING_EXTM3U", "MISSING_TARGETDURATION", "NO_SEGMENTS"}


# --- MISSING_TARGETDURATION / SEGMENT_EXCEEDS_TARGET -------------------------

def test_missing_targetduration():
    text = playlist("#EXTINF:6,", "a.ts")
    assert errors(text) == {"MISSING_TARGETDURATION"}


def test_exceeds_target_not_checked_without_targetduration():
    text = playlist("#EXTINF:100,", "a.ts")
    assert "SEGMENT_EXCEEDS_TARGET" not in errors(text)


@pytest.mark.parametrize(
    "duration, target, exceeds",
    [
        ("6", 6, False),
        ("6.000", 6, False),
        ("6.4", 6, False),      # rounds to 6
        ("6.49", 6, False),
        ("6.5", 6, True),       # .5 rounds up -> 7
        ("6.51", 6, True),
        ("7", 6, True),
        ("5.5", 5, True),       # rounds to 6
        ("4.5", 5, False),      # rounds up to 5, not over
        ("0.4", 0, False),
        ("10.5", 10, True),     # banker's rounding would give 10
        ("2.5", 2, True),       # banker's rounding would give 2
    ],
)
def test_segment_exceeds_target_rounding(duration, target, exceeds):
    text = playlist(f"#EXT-X-TARGETDURATION:{target}", f"#EXTINF:{duration},", "a.ts")
    assert ("SEGMENT_EXCEEDS_TARGET" in errors(text)) is exceeds


def test_one_offending_segment_among_many():
    text = playlist(
        "#EXT-X-TARGETDURATION:6",
        "#EXTINF:6,", "a.ts",
        "#EXTINF:8,", "b.ts",
        "#EXTINF:5,", "c.ts",
    )
    assert errors(text) == {"SEGMENT_EXCEEDS_TARGET"}


def test_several_offending_segments_reported_once():
    text = playlist(
        "#EXT-X-TARGETDURATION:2",
        "#EXTINF:8,", "a.ts",
        "#EXTINF:9,", "b.ts",
    )
    assert validate_media_playlist(text) == ["SEGMENT_EXCEEDS_TARGET"]


@given(
    target=st.integers(min_value=1, max_value=30),
    millis=st.integers(min_value=0, max_value=40_000),
)
def test_exceeds_target_property(target, millis):
    duration = f"{millis // 1000}.{millis % 1000:03d}"
    rounded = (millis + 500) // 1000  # round half up
    text = playlist(f"#EXT-X-TARGETDURATION:{target}", f"#EXTINF:{duration},", "a.ts")
    assert ("SEGMENT_EXCEEDS_TARGET" in errors(text)) is (rounded > target)


# --- MEDIA_SEQUENCE_NOT_INT --------------------------------------------------

@pytest.mark.parametrize("value", ["0", "1", "42", "4294967295"])
def test_media_sequence_valid(value):
    text = playlist("#EXT-X-TARGETDURATION:6", f"#EXT-X-MEDIA-SEQUENCE:{value}", "#EXTINF:6,", "a.ts")
    assert errors(text) == set()


@pytest.mark.parametrize("value", ["-1", "1.5", "abc", "", "0x10", "1e3"])
def test_media_sequence_not_int(value):
    text = playlist("#EXT-X-TARGETDURATION:6", f"#EXT-X-MEDIA-SEQUENCE:{value}", "#EXTINF:6,", "a.ts")
    assert errors(text) == {"MEDIA_SEQUENCE_NOT_INT"}


def test_media_sequence_absent_is_fine():
    text = playlist("#EXT-X-TARGETDURATION:6", "#EXTINF:6,", "a.ts")
    assert "MEDIA_SEQUENCE_NOT_INT" not in errors(text)


# --- NO_SEGMENTS ---------------------------------------------------------------

def test_no_segments():
    text = playlist("#EXT-X-TARGETDURATION:6", "#EXT-X-ENDLIST")
    assert errors(text) == {"NO_SEGMENTS"}


def test_uri_without_extinf_is_still_no_segments():
    text = playlist("#EXT-X-TARGETDURATION:6", "a.ts")
    assert "NO_SEGMENTS" in errors(text)


# --- MISSING_ENDLIST -----------------------------------------------------------

def test_vod_without_endlist():
    text = playlist("#EXT-X-PLAYLIST-TYPE:VOD", "#EXT-X-TARGETDURATION:6", "#EXTINF:6,", "a.ts")
    assert errors(text) == {"MISSING_ENDLIST"}


def test_vod_with_endlist():
    text = playlist(
        "#EXT-X-PLAYLIST-TYPE:VOD", "#EXT-X-TARGETDURATION:6", "#EXTINF:6,", "a.ts", "#EXT-X-ENDLIST"
    )
    assert errors(text) == set()


# --- combinations ----------------------------------------------------------------

def test_multiple_errors_together():
    text = playlist(
        "#EXT-X-PLAYLIST-TYPE:VOD",
        "#EXT-X-MEDIA-SEQUENCE:x",
        header=False,
    )
    assert errors(text) == {
        "MISSING_EXTM3U",
        "MISSING_TARGETDURATION",
        "MEDIA_SEQUENCE_NOT_INT",
        "NO_SEGMENTS",
        "MISSING_ENDLIST",
    }


def test_input_is_not_mutated_and_result_is_fresh():
    first = validate_media_playlist(playlist("#EXTINF:6,", "a.ts"))
    first.append("JUNK")
    assert validate_media_playlist(playlist("#EXTINF:6,", "a.ts")) == ["MISSING_TARGETDURATION"]
