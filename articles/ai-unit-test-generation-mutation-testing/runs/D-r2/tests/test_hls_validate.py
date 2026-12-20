"""Unit tests for hls_validate.validate_media_playlist (HLS media playlists, RFC 8216)."""
import pytest
from hypothesis import assume, given, strategies as st

from hls_validate import validate_media_playlist


def playlist(*lines):
    return "\n".join(lines) + "\n"


VALID_VOD = playlist(
    "#EXTM3U",
    "#EXT-X-VERSION:3",
    "#EXT-X-TARGETDURATION:10",
    "#EXT-X-PLAYLIST-TYPE:VOD",
    "#EXT-X-MEDIA-SEQUENCE:0",
    "#EXTINF:9.009,",
    "seg0.ts",
    "#EXTINF:10.0,",
    "seg1.ts",
    "#EXTINF:3.003,",
    "seg2.ts",
    "#EXT-X-ENDLIST",
)

VALID_LIVE = playlist(
    "#EXTM3U",
    "#EXT-X-TARGETDURATION:6",
    "#EXT-X-MEDIA-SEQUENCE:120",
    "#EXTINF:6.0,",
    "seg120.ts",
    "#EXTINF:5.5,",
    "seg121.ts",
)


def test_valid_vod_playlist_has_no_errors():
    assert validate_media_playlist(VALID_VOD) == []


def test_valid_live_playlist_without_endlist_has_no_errors():
    assert validate_media_playlist(VALID_LIVE) == []


def test_event_playlist_without_endlist_is_valid():
    text = VALID_LIVE.replace("#EXTM3U\n", "#EXTM3U\n#EXT-X-PLAYLIST-TYPE:EVENT\n")
    assert validate_media_playlist(text) == []


def test_crlf_blank_lines_and_surrounding_whitespace_tolerated():
    text = "\r\n\r\n" + VALID_VOD.replace("\n", "\r\n\r\n  ")
    assert validate_media_playlist(text) == []


def test_extinf_with_title_and_without_comma():
    text = playlist("#EXTM3U", "#EXT-X-TARGETDURATION:4", "#EXTINF:4,Title text", "a.ts", "#EXTINF:3", "b.ts")
    assert validate_media_playlist(text) == []


def test_missing_extm3u():
    assert validate_media_playlist(VALID_VOD.replace("#EXTM3U\n", "")) == ["MISSING_EXTM3U"]


def test_extm3u_not_on_first_line():
    text = VALID_VOD.replace("#EXTM3U\n", "").replace("#EXT-X-VERSION:3", "#EXT-X-VERSION:3\n#EXTM3U")
    assert "MISSING_EXTM3U" in validate_media_playlist(text)


def test_missing_targetduration():
    text = VALID_VOD.replace("#EXT-X-TARGETDURATION:10\n", "")
    assert validate_media_playlist(text) == ["MISSING_TARGETDURATION"]


def test_segment_exceeding_target():
    text = VALID_VOD.replace("#EXTINF:10.0,", "#EXTINF:12.0,")
    assert validate_media_playlist(text) == ["SEGMENT_EXCEEDS_TARGET"]


def test_segment_equal_to_target_is_ok():
    text = playlist("#EXTM3U", "#EXT-X-TARGETDURATION:10", "#EXTINF:10,", "a.ts")
    assert validate_media_playlist(text) == []


def test_segment_rounding_down_to_target_is_ok():
    text = playlist("#EXTM3U", "#EXT-X-TARGETDURATION:10", "#EXTINF:10.4,", "a.ts")
    assert validate_media_playlist(text) == []


def test_segment_rounding_up_above_target_is_an_error():
    # RFC 8216 4.3.3.1: each EXTINF duration, *rounded to the nearest integer*, MUST be <= target.
    text = playlist("#EXTM3U", "#EXT-X-TARGETDURATION:10", "#EXTINF:10.6,", "a.ts")
    assert validate_media_playlist(text) == ["SEGMENT_EXCEEDS_TARGET"]


def test_no_segments():
    text = playlist("#EXTM3U", "#EXT-X-TARGETDURATION:10")
    assert validate_media_playlist(text) == ["NO_SEGMENTS"]


def test_vod_missing_endlist():
    text = VALID_VOD.replace("#EXT-X-ENDLIST\n", "")
    assert validate_media_playlist(text) == ["MISSING_ENDLIST"]


def test_empty_input_reports_all_structural_errors():
    errs = validate_media_playlist("")
    assert set(errs) == {"MISSING_EXTM3U", "MISSING_TARGETDURATION", "NO_SEGMENTS"}


def test_multiple_errors_reported_together():
    text = playlist("#EXT-X-PLAYLIST-TYPE:VOD", "#EXT-X-TARGETDURATION:2", "#EXTINF:5,", "a.ts")
    assert set(validate_media_playlist(text)) == {"MISSING_EXTM3U", "SEGMENT_EXCEEDS_TARGET", "MISSING_ENDLIST"}


def test_errors_are_not_duplicated_for_multiple_long_segments():
    text = playlist("#EXTM3U", "#EXT-X-TARGETDURATION:2", "#EXTINF:5,", "a.ts", "#EXTINF:6,", "b.ts")
    assert validate_media_playlist(text) == ["SEGMENT_EXCEEDS_TARGET"]


def test_input_not_mutated_and_result_is_fresh_list():
    a = validate_media_playlist(VALID_VOD)
    a.append("X")
    assert validate_media_playlist(VALID_VOD) == []


@pytest.mark.parametrize("bad", ["#EXT-X-TARGETDURATION:abc", "#EXT-X-TARGETDURATION:"])
def test_malformed_targetduration_is_reported_not_raised(bad):
    text = VALID_VOD.replace("#EXT-X-TARGETDURATION:10", bad)
    errs = validate_media_playlist(text)
    assert errs, "a malformed playlist must produce at least one error"


def test_malformed_extinf_is_reported_not_raised():
    text = VALID_VOD.replace("#EXTINF:9.009,", "#EXTINF:nine,")
    assert validate_media_playlist(text)


# ---- Property-based ----

@given(
    target=st.integers(1, 30),
    durs=st.lists(st.floats(0.1, 60, allow_nan=False), min_size=1, max_size=20),
    vod=st.booleans(),
)
def test_generated_playlists(target, durs, vod):
    # Avoid exact .5 ties, where 'nearest integer' rounding direction is ambiguous.
    assume(all(f"{d:.3f}".split(".")[1] != "500" for d in durs))
    lines = ["#EXTM3U", f"#EXT-X-TARGETDURATION:{target}"]
    if vod:
        lines.append("#EXT-X-PLAYLIST-TYPE:VOD")
    for i, d in enumerate(durs):
        lines += [f"#EXTINF:{d:.3f},", f"s{i}.ts"]
    if vod:
        lines.append("#EXT-X-ENDLIST")
    errs = validate_media_playlist(playlist(*lines))
    exceeds = any(round(float(f"{d:.3f}")) > target for d in durs)
    assert errs == (["SEGMENT_EXCEEDS_TARGET"] if exceeds else [])
