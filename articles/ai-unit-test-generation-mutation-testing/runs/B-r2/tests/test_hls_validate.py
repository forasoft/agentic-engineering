"""Unit tests for hls_validate.validate_media_playlist (see spec/hls_validate.md)."""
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


def check(text):
    """Call the validator and enforce the generic contract: list, no dups,
    only known codes. Returns the codes as a set."""
    result = validate_media_playlist(text)
    assert isinstance(result, list)
    assert len(result) == len(set(result)), f"duplicates in {result}"
    assert set(result) <= ALL_CODES, f"unknown codes in {result}"
    return set(result)


def playlist(*lines):
    return "\n".join(lines) + "\n"


VALID_VOD = playlist(
    "#EXTM3U",
    "#EXT-X-VERSION:3",
    "#EXT-X-TARGETDURATION:6",
    "#EXT-X-MEDIA-SEQUENCE:0",
    "#EXT-X-PLAYLIST-TYPE:VOD",
    "#EXTINF:6.000,",
    "seg0.ts",
    "#EXTINF:5.005,",
    "seg1.ts",
    "#EXTINF:3.2,",
    "seg2.ts",
    "#EXT-X-ENDLIST",
)

VALID_LIVE = playlist(
    "#EXTM3U",
    "#EXT-X-TARGETDURATION:4",
    "#EXT-X-MEDIA-SEQUENCE:2680",
    "#EXTINF:4.000,",
    "https://cdn.example.com/live/2680.ts",
    "#EXTINF:3.96,",
    "https://cdn.example.com/live/2681.ts",
)


# ---------------------------------------------------------------- valid

def test_valid_vod_playlist():
    assert validate_media_playlist(VALID_VOD) == []


def test_valid_live_playlist():
    assert validate_media_playlist(VALID_LIVE) == []


def test_valid_without_media_sequence():
    text = playlist("#EXTM3U", "#EXT-X-TARGETDURATION:10", "#EXTINF:9.5,", "a.ts")
    assert validate_media_playlist(text) == []


def test_event_playlist_without_endlist_is_valid():
    text = playlist(
        "#EXTM3U", "#EXT-X-TARGETDURATION:6", "#EXT-X-PLAYLIST-TYPE:EVENT",
        "#EXTINF:6,", "a.ts",
    )
    assert validate_media_playlist(text) == []


def test_extinf_with_title():
    text = playlist("#EXTM3U", "#EXT-X-TARGETDURATION:10", "#EXTINF:9.9,Intro scene", "a.ts")
    assert validate_media_playlist(text) == []


# ---------------------------------------------------------------- MISSING_EXTM3U

def test_missing_extm3u():
    text = VALID_VOD.replace("#EXTM3U\n", "", 1)
    assert check(text) == {"MISSING_EXTM3U"}


def test_extm3u_not_first_line():
    text = VALID_VOD.replace("#EXTM3U\n#EXT-X-VERSION:3\n", "#EXT-X-VERSION:3\n#EXTM3U\n", 1)
    assert check(text) == {"MISSING_EXTM3U"}


def test_leading_blank_lines_before_extm3u_are_ok():
    assert check("\n\n" + VALID_VOD) == set()


def test_first_line_comment_is_not_extm3u():
    assert check("# my playlist\n" + VALID_VOD) == {"MISSING_EXTM3U"}


# ---------------------------------------------------------------- MISSING_TARGETDURATION

def test_missing_targetduration():
    text = VALID_LIVE.replace("#EXT-X-TARGETDURATION:4\n", "")
    assert check(text) == {"MISSING_TARGETDURATION"}


def test_no_segment_exceeds_check_without_targetduration():
    text = playlist("#EXTM3U", "#EXTINF:100.0,", "a.ts")
    assert check(text) == {"MISSING_TARGETDURATION"}


# ---------------------------------------------------------------- SEGMENT_EXCEEDS_TARGET

def _one_segment(target, extinf):
    return playlist("#EXTM3U", f"#EXT-X-TARGETDURATION:{target}", f"#EXTINF:{extinf},", "a.ts")


@pytest.mark.parametrize(
    "target, extinf",
    [
        (6, "6"),
        (6, "6.0"),
        (6, "6.000"),
        (6, "6.4"),
        (6, "6.49"),
        (6, "6.499"),
        (6, "5.5"),
        (6, "0.5"),
        (10, "10.006"),
    ],
)
def test_duration_rounding_to_target_is_ok(target, extinf):
    assert "SEGMENT_EXCEEDS_TARGET" not in check(_one_segment(target, extinf))


@pytest.mark.parametrize(
    "target, extinf",
    [
        (6, "6.5"),  # .5 rounds up -> 7
        (6, "6.51"),
        (6, "7"),
        (6, "7.0"),
        (6, "12.0"),
        (2, "2.5"),
        (4, "4.5"),  # banker's rounding would give 4; spec says round up
    ],
)
def test_duration_exceeding_target(target, extinf):
    assert check(_one_segment(target, extinf)) == {"SEGMENT_EXCEEDS_TARGET"}


def test_only_one_segment_exceeding_is_enough():
    text = playlist(
        "#EXTM3U", "#EXT-X-TARGETDURATION:6",
        "#EXTINF:6.0,", "a.ts",
        "#EXTINF:6.5,", "b.ts",
        "#EXTINF:5.0,", "c.ts",
    )
    assert check(text) == {"SEGMENT_EXCEEDS_TARGET"}


def test_multiple_exceeding_segments_reported_once():
    text = playlist(
        "#EXTM3U", "#EXT-X-TARGETDURATION:2",
        "#EXTINF:8,", "a.ts",
        "#EXTINF:9,", "b.ts",
    )
    assert validate_media_playlist(text) == ["SEGMENT_EXCEEDS_TARGET"]


@given(
    target=st.integers(min_value=1, max_value=60),
    millis=st.integers(min_value=1, max_value=70_000),
)
def test_property_round_half_up_rule(target, millis):
    extinf = f"{millis // 1000}.{millis % 1000:03d}"
    rounded = (millis + 500) // 1000  # round half up, exact integer math
    codes = check(_one_segment(target, extinf))
    assert ("SEGMENT_EXCEEDS_TARGET" in codes) == (rounded > target)


# ---------------------------------------------------------------- MEDIA_SEQUENCE_NOT_INT

@pytest.mark.parametrize("value", ["0", "1", "2680", "4294967295"])
def test_media_sequence_valid(value):
    text = VALID_LIVE.replace("#EXT-X-MEDIA-SEQUENCE:2680", f"#EXT-X-MEDIA-SEQUENCE:{value}")
    assert check(text) == set()


@pytest.mark.parametrize("value", ["-1", "abc", "1.5", "", "0x10", "1e3", "12a"])
def test_media_sequence_invalid(value):
    text = VALID_LIVE.replace("#EXT-X-MEDIA-SEQUENCE:2680", f"#EXT-X-MEDIA-SEQUENCE:{value}")
    assert check(text) == {"MEDIA_SEQUENCE_NOT_INT"}


# ---------------------------------------------------------------- NO_SEGMENTS

def test_no_segments():
    text = playlist("#EXTM3U", "#EXT-X-TARGETDURATION:6", "#EXT-X-MEDIA-SEQUENCE:0")
    assert check(text) == {"NO_SEGMENTS"}


def test_uri_without_extinf_is_not_a_segment():
    text = playlist("#EXTM3U", "#EXT-X-TARGETDURATION:6", "a.ts")
    assert check(text) == {"NO_SEGMENTS"}


# ---------------------------------------------------------------- MISSING_ENDLIST

def test_vod_without_endlist():
    text = VALID_VOD.replace("#EXT-X-ENDLIST\n", "")
    assert check(text) == {"MISSING_ENDLIST"}


def test_endlist_without_playlist_type_is_ok():
    assert check(VALID_LIVE + "#EXT-X-ENDLIST\n") == set()


def test_live_without_endlist_is_ok():
    assert "MISSING_ENDLIST" not in check(VALID_LIVE)


# ---------------------------------------------------------------- combinations

def test_empty_string():
    assert check("") == {"MISSING_EXTM3U", "MISSING_TARGETDURATION", "NO_SEGMENTS"}


def test_whitespace_only():
    assert check("\n\n   \n") >= {"MISSING_TARGETDURATION", "NO_SEGMENTS"}


def test_many_errors_at_once():
    text = playlist(
        "#EXT-X-VERSION:3",
        "#EXT-X-MEDIA-SEQUENCE:-5",
        "#EXT-X-PLAYLIST-TYPE:VOD",
    )
    assert check(text) == {
        "MISSING_EXTM3U",
        "MISSING_TARGETDURATION",
        "MEDIA_SEQUENCE_NOT_INT",
        "NO_SEGMENTS",
        "MISSING_ENDLIST",
    }


def test_exceeds_target_combined_with_other_errors():
    text = playlist(
        "#EXT-X-TARGETDURATION:2",
        "#EXT-X-MEDIA-SEQUENCE:x",
        "#EXT-X-PLAYLIST-TYPE:VOD",
        "#EXTINF:9.0,",
        "a.ts",
    )
    assert check(text) == {
        "MISSING_EXTM3U",
        "SEGMENT_EXCEEDS_TARGET",
        "MEDIA_SEQUENCE_NOT_INT",
        "MISSING_ENDLIST",
    }
