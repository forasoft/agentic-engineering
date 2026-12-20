"""Unit tests for hls_validate.validate_media_playlist (see spec/hls_validate.md)."""
import pytest
from hypothesis import given, strategies as st

from hls_validate import validate_media_playlist


def playlist(*lines, header="#EXTM3U"):
    out = [header] if header is not None else []
    out.extend(lines)
    return "\n".join(out) + "\n"


VALID_VOD = playlist(
    "#EXT-X-VERSION:3",
    "#EXT-X-TARGETDURATION:6",
    "#EXT-X-MEDIA-SEQUENCE:0",
    "#EXT-X-PLAYLIST-TYPE:VOD",
    "#EXTINF:6.0,",
    "seg0.ts",
    "#EXTINF:5.5,",
    "seg1.ts",
    "#EXTINF:3.2,",
    "seg2.ts",
    "#EXT-X-ENDLIST",
)

VALID_LIVE = playlist(
    "#EXT-X-TARGETDURATION:4",
    "#EXT-X-MEDIA-SEQUENCE:1234",
    "#EXTINF:4.000,",
    "seg1234.ts",
    "#EXTINF:3.98,",
    "seg1235.ts",
)


def codes(text):
    result = validate_media_playlist(text)
    assert isinstance(result, list)
    assert len(result) == len(set(result)), f"duplicates in {result}"
    return set(result)


# --- valid playlists -------------------------------------------------------

def test_valid_vod_playlist_has_no_errors():
    assert validate_media_playlist(VALID_VOD) == []


def test_valid_live_playlist_without_endlist_or_type_has_no_errors():
    assert validate_media_playlist(VALID_LIVE) == []


def test_event_playlist_without_endlist_is_valid():
    text = playlist("#EXT-X-TARGETDURATION:6", "#EXT-X-PLAYLIST-TYPE:EVENT",
                    "#EXTINF:6,", "a.ts")
    assert validate_media_playlist(text) == []


def test_media_sequence_is_optional():
    text = playlist("#EXT-X-TARGETDURATION:10", "#EXTINF:9.9,", "a.ts", "#EXT-X-ENDLIST")
    assert validate_media_playlist(text) == []


def test_leading_blank_lines_before_extm3u_are_allowed():
    assert validate_media_playlist("\n\n" + VALID_VOD) == []


def test_extinf_with_title_is_parsed():
    text = playlist("#EXT-X-TARGETDURATION:6", "#EXTINF:5.005,Intro scene", "a.ts")
    assert validate_media_playlist(text) == []


def test_integer_extinf_duration_is_accepted():
    text = playlist("#EXT-X-TARGETDURATION:6", "#EXTINF:6,", "a.ts")
    assert validate_media_playlist(text) == []


# --- MISSING_EXTM3U --------------------------------------------------------

def test_missing_extm3u_header():
    text = playlist("#EXT-X-TARGETDURATION:6", "#EXTINF:6,", "a.ts", header=None)
    assert codes(text) == {"MISSING_EXTM3U"}


def test_extm3u_not_on_first_non_empty_line():
    text = playlist("#EXT-X-TARGETDURATION:6", "#EXTM3U", "#EXTINF:6,", "a.ts",
                    header="#EXT-X-VERSION:3")
    assert codes(text) == {"MISSING_EXTM3U"}


def test_empty_text_reports_all_structural_errors():
    assert codes("") == {"MISSING_EXTM3U", "MISSING_TARGETDURATION", "NO_SEGMENTS"}


# --- MISSING_TARGETDURATION / SEGMENT_EXCEEDS_TARGET ----------------------

def test_missing_targetduration():
    text = playlist("#EXTINF:6,", "a.ts")
    assert codes(text) == {"MISSING_TARGETDURATION"}


def test_exceeds_target_not_reported_without_targetduration():
    text = playlist("#EXTINF:60.0,", "a.ts")
    assert codes(text) == {"MISSING_TARGETDURATION"}


@pytest.mark.parametrize("duration", ["6.5", "6.50", "6.9", "7", "7.0", "12.345"])
def test_segment_exceeds_target_after_rounding(duration):
    text = playlist("#EXT-X-TARGETDURATION:6", f"#EXTINF:{duration},", "a.ts")
    assert codes(text) == {"SEGMENT_EXCEEDS_TARGET"}


@pytest.mark.parametrize("duration", ["6.4", "6.49", "6.499", "6.0", "0.5", "1"])
def test_segment_within_target_after_rounding(duration):
    text = playlist("#EXT-X-TARGETDURATION:6", f"#EXTINF:{duration},", "a.ts")
    assert validate_media_playlist(text) == []


def test_round_half_up_not_bankers_rounding():
    # round(4.5) == 4 in Python (banker's); spec requires 4.5 -> 5 > 4.
    text = playlist("#EXT-X-TARGETDURATION:4", "#EXTINF:4.5,", "a.ts")
    assert codes(text) == {"SEGMENT_EXCEEDS_TARGET"}


def test_only_one_offending_segment_among_many_is_detected():
    text = playlist("#EXT-X-TARGETDURATION:6",
                    "#EXTINF:6,", "a.ts", "#EXTINF:6,", "b.ts",
                    "#EXTINF:6.6,", "c.ts", "#EXTINF:2,", "d.ts")
    assert codes(text) == {"SEGMENT_EXCEEDS_TARGET"}


def test_multiple_offending_segments_reported_once():
    text = playlist("#EXT-X-TARGETDURATION:2",
                    "#EXTINF:5,", "a.ts", "#EXTINF:9,", "b.ts")
    assert validate_media_playlist(text) == ["SEGMENT_EXCEEDS_TARGET"]


@given(target=st.integers(min_value=1, max_value=30),
       millis=st.integers(min_value=1, max_value=40_000))
def test_exceeds_target_property(target, millis):
    dur = f"{millis // 1000}.{millis % 1000:03d}"
    text = playlist(f"#EXT-X-TARGETDURATION:{target}", f"#EXTINF:{dur},", "a.ts")
    rounded = (millis + 500) // 1000  # round half up
    expected = {"SEGMENT_EXCEEDS_TARGET"} if rounded > target else set()
    assert codes(text) == expected


# --- MEDIA_SEQUENCE_NOT_INT ------------------------------------------------

@pytest.mark.parametrize("value", ["abc", "-1", "1.5", "", "0x10"])
def test_media_sequence_not_non_negative_integer(value):
    text = playlist("#EXT-X-TARGETDURATION:6", f"#EXT-X-MEDIA-SEQUENCE:{value}",
                    "#EXTINF:6,", "a.ts")
    assert codes(text) == {"MEDIA_SEQUENCE_NOT_INT"}


@pytest.mark.parametrize("value", ["0", "1", "4294967295"])
def test_media_sequence_valid_values(value):
    text = playlist("#EXT-X-TARGETDURATION:6", f"#EXT-X-MEDIA-SEQUENCE:{value}",
                    "#EXTINF:6,", "a.ts")
    assert validate_media_playlist(text) == []


# --- NO_SEGMENTS -----------------------------------------------------------

def test_no_segments():
    text = playlist("#EXT-X-TARGETDURATION:6", "#EXT-X-MEDIA-SEQUENCE:0")
    assert codes(text) == {"NO_SEGMENTS"}


def test_no_segments_vod_with_endlist():
    text = playlist("#EXT-X-TARGETDURATION:6", "#EXT-X-PLAYLIST-TYPE:VOD", "#EXT-X-ENDLIST")
    assert codes(text) == {"NO_SEGMENTS"}


# --- MISSING_ENDLIST -------------------------------------------------------

def test_vod_without_endlist():
    text = playlist("#EXT-X-TARGETDURATION:6", "#EXT-X-PLAYLIST-TYPE:VOD",
                    "#EXTINF:6,", "a.ts")
    assert codes(text) == {"MISSING_ENDLIST"}


def test_endlist_without_playlist_type_is_fine():
    text = playlist("#EXT-X-TARGETDURATION:6", "#EXTINF:6,", "a.ts", "#EXT-X-ENDLIST")
    assert validate_media_playlist(text) == []


# --- combinations ----------------------------------------------------------

def test_multiple_independent_errors_are_all_reported():
    text = playlist("#EXT-X-TARGETDURATION:6", "#EXT-X-MEDIA-SEQUENCE:x",
                    "#EXT-X-PLAYLIST-TYPE:VOD", "#EXTINF:8,", "a.ts", header=None)
    assert codes(text) == {"MISSING_EXTM3U", "MEDIA_SEQUENCE_NOT_INT",
                           "SEGMENT_EXCEEDS_TARGET", "MISSING_ENDLIST"}


def test_every_error_at_once():
    text = playlist("#EXT-X-MEDIA-SEQUENCE:-5", "#EXT-X-PLAYLIST-TYPE:VOD", header=None)
    assert codes(text) == {"MISSING_EXTM3U", "MISSING_TARGETDURATION",
                           "MEDIA_SEQUENCE_NOT_INT", "NO_SEGMENTS", "MISSING_ENDLIST"}


def test_result_only_contains_known_codes():
    known = {"MISSING_EXTM3U", "MISSING_TARGETDURATION", "SEGMENT_EXCEEDS_TARGET",
             "MEDIA_SEQUENCE_NOT_INT", "NO_SEGMENTS", "MISSING_ENDLIST"}
    for text in ["", "garbage", VALID_VOD, "#EXTM3U\n#EXTINF:99,\nx.ts\n"]:
        assert codes(text) <= known
