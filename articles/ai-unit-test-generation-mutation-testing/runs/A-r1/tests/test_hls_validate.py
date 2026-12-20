"""Tests for hls_validate.validate_media_playlist (spec/hls_validate.md)."""
import pytest
from hypothesis import given, strategies as st

from hls_validate import validate_media_playlist

ALL_CODES = {
    "MISSING_EXTM3U", "MISSING_TARGETDURATION", "SEGMENT_EXCEEDS_TARGET",
    "MEDIA_SEQUENCE_NOT_INT", "NO_SEGMENTS", "MISSING_ENDLIST",
}


def playlist(*lines, header=True, target=6, eol="\n"):
    out = []
    if header:
        out.append("#EXTM3U")
    out.append("#EXT-X-VERSION:3")
    if target is not None:
        out.append(f"#EXT-X-TARGETDURATION:{target}")
    out.extend(lines)
    return eol.join(out) + eol


SEGS = ["#EXTINF:6.0,", "seg0.ts", "#EXTINF:5.5,", "seg1.ts"]


def errors(text):
    result = validate_media_playlist(text)
    assert isinstance(result, list)
    assert len(result) == len(set(result)), "duplicate error codes"
    assert set(result) <= ALL_CODES
    return set(result)


def test_valid_live_playlist():
    assert validate_media_playlist(playlist("#EXT-X-MEDIA-SEQUENCE:0", *SEGS)) == []


def test_valid_vod_playlist():
    text = playlist("#EXT-X-PLAYLIST-TYPE:VOD", "#EXT-X-MEDIA-SEQUENCE:12", *SEGS, "#EXT-X-ENDLIST")
    assert validate_media_playlist(text) == []


def test_crlf_and_blank_lines_accepted():
    text = "\r\n\r\n" + playlist(*SEGS, eol="\r\n").replace("seg0.ts", "seg0.ts\r\n")
    assert errors(text) == set()


# --- MISSING_EXTM3U -----------------------------------------------------------

def test_missing_extm3u():
    assert errors(playlist(*SEGS, header=False)) == {"MISSING_EXTM3U"}


def test_extm3u_not_first_line():
    text = "#EXT-X-VERSION:3\n#EXTM3U\n#EXT-X-TARGETDURATION:6\n#EXTINF:6,\na.ts\n"
    assert errors(text) == {"MISSING_EXTM3U"}


def test_leading_blank_lines_before_extm3u_ok():
    assert errors("\n\n   \n" + playlist(*SEGS)) == set()


def test_empty_text_reports_all_structural_errors():
    assert errors("") == {"MISSING_EXTM3U", "MISSING_TARGETDURATION", "NO_SEGMENTS"}


# --- MISSING_TARGETDURATION ---------------------------------------------------

def test_missing_target_duration():
    assert errors(playlist(*SEGS, target=None)) == {"MISSING_TARGETDURATION"}


def test_no_segment_exceeds_check_without_target():
    text = playlist("#EXTINF:100.0,", "a.ts", target=None)
    assert errors(text) == {"MISSING_TARGETDURATION"}


# --- SEGMENT_EXCEEDS_TARGET ---------------------------------------------------

@pytest.mark.parametrize("dur,exceeds", [
    ("6", False),
    ("6.0", False),
    ("6.4", False),
    ("6.49", False),
    ("6.5", True),   # round half up -> 7
    ("6.51", True),
    ("7.0", True),
    ("5.5", False),  # rounds to 6
    ("0.5", False),
])
def test_segment_exceeds_target_rounding(dur, exceeds):
    text = playlist(f"#EXTINF:{dur},", "a.ts")
    assert ("SEGMENT_EXCEEDS_TARGET" in errors(text)) is exceeds


def test_only_one_long_segment_triggers():
    text = playlist("#EXTINF:4,", "a.ts", "#EXTINF:9.2,", "b.ts", "#EXTINF:4,", "c.ts")
    assert errors(text) == {"SEGMENT_EXCEEDS_TARGET"}


def test_multiple_long_segments_reported_once():
    text = playlist("#EXTINF:9,", "a.ts", "#EXTINF:10,", "b.ts")
    result = validate_media_playlist(text)
    assert result.count("SEGMENT_EXCEEDS_TARGET") == 1


def test_extinf_with_title():
    text = playlist("#EXTINF:5.005,Some title, with comma", "a.ts")
    assert errors(text) == set()


def test_target_after_segments_still_counts():
    text = "#EXTM3U\n#EXTINF:9.0,\na.ts\n#EXT-X-TARGETDURATION:6\n"
    assert errors(text) == {"SEGMENT_EXCEEDS_TARGET"}


# --- MEDIA_SEQUENCE_NOT_INT ---------------------------------------------------

@pytest.mark.parametrize("value", ["0", "1", "123456789"])
def test_media_sequence_valid(value):
    assert errors(playlist(f"#EXT-X-MEDIA-SEQUENCE:{value}", *SEGS)) == set()


@pytest.mark.parametrize("value", ["-1", "1.5", "abc", "", "0x10", "1e3"])
def test_media_sequence_invalid(value):
    assert errors(playlist(f"#EXT-X-MEDIA-SEQUENCE:{value}", *SEGS)) == {"MEDIA_SEQUENCE_NOT_INT"}


def test_media_sequence_absent_is_fine():
    assert "MEDIA_SEQUENCE_NOT_INT" not in errors(playlist(*SEGS))


# --- NO_SEGMENTS --------------------------------------------------------------

def test_no_segments():
    assert errors(playlist("#EXT-X-MEDIA-SEQUENCE:0")) == {"NO_SEGMENTS"}


def test_uri_without_extinf_is_no_segments():
    assert errors(playlist("a.ts")) == {"NO_SEGMENTS"}


# --- MISSING_ENDLIST ----------------------------------------------------------

def test_vod_without_endlist():
    assert errors(playlist("#EXT-X-PLAYLIST-TYPE:VOD", *SEGS)) == {"MISSING_ENDLIST"}


def test_event_without_endlist_ok():
    assert errors(playlist("#EXT-X-PLAYLIST-TYPE:EVENT", *SEGS)) == set()


def test_live_without_playlist_type_ok():
    assert errors(playlist(*SEGS)) == set()


def test_endlist_without_vod_ok():
    assert errors(playlist(*SEGS, "#EXT-X-ENDLIST")) == set()


# --- combinations -------------------------------------------------------------

def test_many_errors_at_once():
    text = "#EXT-X-PLAYLIST-TYPE:VOD\n#EXT-X-MEDIA-SEQUENCE:x\n"
    assert errors(text) == {
        "MISSING_EXTM3U", "MISSING_TARGETDURATION", "NO_SEGMENTS",
        "MEDIA_SEQUENCE_NOT_INT", "MISSING_ENDLIST",
    }


def test_order_independent_set_semantics():
    text = playlist("#EXT-X-PLAYLIST-TYPE:VOD", "#EXTINF:12,", "a.ts", header=False)
    assert errors(text) == {"MISSING_EXTM3U", "SEGMENT_EXCEEDS_TARGET", "MISSING_ENDLIST"}


# --- property-based -----------------------------------------------------------

def round_half_up(x_milli):
    return (x_milli + 500) // 1000


@given(st.integers(1, 30), st.lists(st.integers(1, 40000), min_size=1, max_size=20))
def test_property_exceeds_matches_round_half_up(target, durs_ms):
    lines = []
    for i, d in enumerate(durs_ms):
        lines += [f"#EXTINF:{d // 1000}.{d % 1000:03d},", f"s{i}.ts"]
    expected = any(round_half_up(d) > target for d in durs_ms)
    got = errors(playlist(*lines, target=target))
    assert ("SEGMENT_EXCEEDS_TARGET" in got) is expected
    assert got <= {"SEGMENT_EXCEEDS_TARGET"}


@given(st.integers(0, 10**12))
def test_property_any_nonneg_media_sequence_ok(n):
    assert errors(playlist(f"#EXT-X-MEDIA-SEQUENCE:{n}", *SEGS)) == set()
