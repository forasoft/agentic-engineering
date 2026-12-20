"""Tests for hls_validate.validate_media_playlist (RFC 8216 media playlist checks)."""
import pytest
from hypothesis import given, strategies as st

from hls_validate import validate_media_playlist


def playlist(*body, header=True):
    lines = (["#EXTM3U"] if header else []) + list(body)
    return "\n".join(lines) + "\n"


VALID_VOD = playlist(
    "#EXT-X-VERSION:3",
    "#EXT-X-TARGETDURATION:10",
    "#EXT-X-PLAYLIST-TYPE:VOD",
    "#EXT-X-MEDIA-SEQUENCE:0",
    "#EXTINF:9.009,",
    "seg0.ts",
    "#EXTINF:9.009,",
    "seg1.ts",
    "#EXTINF:3.003,",
    "seg2.ts",
    "#EXT-X-ENDLIST",
)

VALID_LIVE = playlist(
    "#EXT-X-TARGETDURATION:6",
    "#EXT-X-MEDIA-SEQUENCE:100",
    "#EXTINF:6.0,",
    "seg100.ts",
    "#EXTINF:6.0,",
    "seg101.ts",
)


class TestValidPlaylists:
    def test_valid_vod(self):
        assert validate_media_playlist(VALID_VOD) == []

    def test_valid_live_without_endlist(self):
        assert validate_media_playlist(VALID_LIVE) == []

    def test_event_playlist_does_not_require_endlist(self):
        text = playlist("#EXT-X-TARGETDURATION:6", "#EXT-X-PLAYLIST-TYPE:EVENT", "#EXTINF:5,", "a.ts")
        assert validate_media_playlist(text) == []

    def test_crlf_blank_lines_and_trailing_spaces(self):
        text = "#EXTM3U  \r\n\r\n#EXT-X-TARGETDURATION:4\r\n#EXTINF:4.0,title\r\n\r\na.ts\r\n"
        assert validate_media_playlist(text) == []

    def test_extinf_without_comma(self):
        text = playlist("#EXT-X-TARGETDURATION:4", "#EXTINF:4", "a.ts")
        assert validate_media_playlist(text) == []

    def test_extinf_with_title(self):
        text = playlist("#EXT-X-TARGETDURATION:4", "#EXTINF:3.5,Camera 1, front door", "a.ts")
        assert validate_media_playlist(text) == []

    def test_segment_equal_to_target_is_allowed(self):
        text = playlist("#EXT-X-TARGETDURATION:6", "#EXTINF:6.000,", "a.ts")
        assert validate_media_playlist(text) == []

    def test_duration_rounding_down_to_target_is_allowed(self):
        # RFC 8216 4.3.3.1: EXTINF rounded to the nearest integer must be <= target.
        text = playlist("#EXT-X-TARGETDURATION:6", "#EXTINF:6.4,", "a.ts")
        assert validate_media_playlist(text) == []


class TestErrors:
    def test_missing_extm3u(self):
        text = playlist("#EXT-X-TARGETDURATION:6", "#EXTINF:6,", "a.ts", header=False)
        assert validate_media_playlist(text) == ["MISSING_EXTM3U"]

    def test_extm3u_not_on_first_line(self):
        text = "#EXT-X-TARGETDURATION:6\n#EXTM3U\n#EXTINF:6,\na.ts\n"
        assert validate_media_playlist(text) == ["MISSING_EXTM3U"]

    def test_empty_input(self):
        errs = validate_media_playlist("")
        assert "MISSING_EXTM3U" in errs
        assert "MISSING_TARGETDURATION" in errs
        assert "NO_SEGMENTS" in errs

    def test_missing_target_duration(self):
        text = playlist("#EXTINF:6,", "a.ts")
        assert validate_media_playlist(text) == ["MISSING_TARGETDURATION"]

    def test_segment_exceeds_target(self):
        text = playlist("#EXT-X-TARGETDURATION:6", "#EXTINF:6,", "a.ts", "#EXTINF:8.0,", "b.ts")
        assert validate_media_playlist(text) == ["SEGMENT_EXCEEDS_TARGET"]

    def test_segment_exceeding_target_after_rounding(self):
        # 6.5 rounds to 7 (> 6); RFC 8216 requires the rounded value to be <= target.
        text = playlist("#EXT-X-TARGETDURATION:6", "#EXTINF:6.6,", "a.ts")
        assert validate_media_playlist(text) == ["SEGMENT_EXCEEDS_TARGET"]

    def test_segment_error_reported_once(self):
        text = playlist("#EXT-X-TARGETDURATION:2", "#EXTINF:5,", "a.ts", "#EXTINF:5,", "b.ts")
        assert validate_media_playlist(text).count("SEGMENT_EXCEEDS_TARGET") == 1

    def test_no_segments(self):
        text = playlist("#EXT-X-TARGETDURATION:6")
        assert validate_media_playlist(text) == ["NO_SEGMENTS"]

    def test_vod_missing_endlist(self):
        text = playlist("#EXT-X-TARGETDURATION:6", "#EXT-X-PLAYLIST-TYPE:VOD", "#EXTINF:6,", "a.ts")
        assert validate_media_playlist(text) == ["MISSING_ENDLIST"]

    def test_multiple_errors_reported_together(self):
        text = playlist("#EXT-X-PLAYLIST-TYPE:VOD", header=False)
        assert set(validate_media_playlist(text)) == {
            "MISSING_EXTM3U",
            "MISSING_TARGETDURATION",
            "NO_SEGMENTS",
            "MISSING_ENDLIST",
        }

    def test_returns_list(self):
        assert isinstance(validate_media_playlist(VALID_VOD), list)


durations = st.lists(
    st.floats(min_value=0.1, max_value=30, allow_nan=False, allow_infinity=False), min_size=1, max_size=20
)


def build(durs, target, vod=False, endlist=False):
    body = [f"#EXT-X-TARGETDURATION:{target}"]
    if vod:
        body.append("#EXT-X-PLAYLIST-TYPE:VOD")
    for i, d in enumerate(durs):
        body += [f"#EXTINF:{d:.3f},", f"seg{i}.ts"]
    if endlist:
        body.append("#EXT-X-ENDLIST")
    return playlist(*body)


@given(durs=durations, vod=st.booleans())
def test_generated_playlist_with_sufficient_target_is_valid(durs, vod):
    target = max(round(float(f"{d:.3f}")) for d in durs)
    target = max(target, 1)
    assert validate_media_playlist(build(durs, target, vod=vod, endlist=vod)) == []


@given(durs=durations, extra=st.floats(min_value=1.0, max_value=20))
def test_segment_well_over_target_is_flagged(durs, extra):
    target = max(1, max(round(float(f"{d:.3f}")) for d in durs))
    durs = durs + [target + extra]
    assert "SEGMENT_EXCEEDS_TARGET" in validate_media_playlist(build(durs, target))


@given(durs=durations)
def test_vod_without_endlist_is_always_flagged(durs):
    target = max(1, max(round(float(f"{d:.3f}")) for d in durs))
    assert "MISSING_ENDLIST" in validate_media_playlist(build(durs, target, vod=True, endlist=False))
