import pytest
from hypothesis import given, strategies as st

from hls_validate import validate_media_playlist


def playlist(*lines):
    return "\n".join(lines) + "\n"


VALID = playlist(
    "#EXTM3U",
    "#EXT-X-VERSION:3",
    "#EXT-X-TARGETDURATION:6",
    "#EXT-X-MEDIA-SEQUENCE:0",
    "#EXT-X-PLAYLIST-TYPE:VOD",
    "#EXTINF:6.0,",
    "seg0.ts",
    "#EXTINF:5.5,",
    "seg1.ts",
    "#EXT-X-ENDLIST",
)


def errors(text):
    result = validate_media_playlist(text)
    assert isinstance(result, list)
    assert len(result) == len(set(result)), "duplicates in error list"
    return set(result)


def test_valid_playlist_has_no_errors():
    assert validate_media_playlist(VALID) == []


def test_valid_live_playlist_without_endlist():
    text = playlist("#EXTM3U", "#EXT-X-TARGETDURATION:4", "#EXTINF:4,", "a.ts")
    assert errors(text) == set()


def test_crlf_and_leading_blank_lines_accepted():
    assert errors("\n\n" + VALID.replace("\n", "\r\n")) == set()


@pytest.mark.parametrize("first", ["#EXT-X-VERSION:3", "EXTM3U", "#extm3u", "garbage"])
def test_missing_extm3u(first):
    text = playlist(first, "#EXT-X-TARGETDURATION:6", "#EXTINF:6,", "a.ts")
    assert errors(text) == {"MISSING_EXTM3U"}


def test_extm3u_not_first_is_an_error():
    text = playlist("#EXT-X-TARGETDURATION:6", "#EXTM3U", "#EXTINF:6,", "a.ts")
    assert "MISSING_EXTM3U" in errors(text)


def test_empty_text():
    assert errors("") == {"MISSING_EXTM3U", "MISSING_TARGETDURATION", "NO_SEGMENTS"}


def test_missing_targetduration_skips_segment_check():
    text = playlist("#EXTM3U", "#EXTINF:100,", "a.ts")
    assert errors(text) == {"MISSING_TARGETDURATION"}


@pytest.mark.parametrize("duration,exceeds", [
    ("6", False), ("6.0", False), ("6.4", False), ("6.49", False), ("6.499", False),
    ("6.5", True),  # .5 rounds up -> 7
    ("6.51", True), ("7", True), ("10.0", True),
])
def test_segment_exceeds_target_rounding(duration, exceeds):
    text = playlist("#EXTM3U", "#EXT-X-TARGETDURATION:6", f"#EXTINF:{duration},title", "a.ts")
    assert ("SEGMENT_EXCEEDS_TARGET" in errors(text)) is exceeds


def test_exceeding_reported_once_for_many_segments():
    text = playlist("#EXTM3U", "#EXT-X-TARGETDURATION:2",
                    "#EXTINF:9,", "a.ts", "#EXTINF:9,", "b.ts")
    assert validate_media_playlist(text) == ["SEGMENT_EXCEEDS_TARGET"]


@pytest.mark.parametrize("value", ["-1", "abc", "1.5", "", " 1x"])
def test_media_sequence_not_int(value):
    text = playlist("#EXTM3U", "#EXT-X-TARGETDURATION:6", f"#EXT-X-MEDIA-SEQUENCE:{value}",
                    "#EXTINF:6,", "a.ts")
    assert errors(text) == {"MEDIA_SEQUENCE_NOT_INT"}


@pytest.mark.parametrize("value", ["0", "7", "4294967296"])
def test_media_sequence_valid(value):
    text = playlist("#EXTM3U", "#EXT-X-TARGETDURATION:6", f"#EXT-X-MEDIA-SEQUENCE:{value}",
                    "#EXTINF:6,", "a.ts")
    assert errors(text) == set()


def test_no_segments():
    text = playlist("#EXTM3U", "#EXT-X-TARGETDURATION:6", "#EXT-X-ENDLIST")
    assert errors(text) == {"NO_SEGMENTS"}


def test_vod_missing_endlist():
    text = playlist("#EXTM3U", "#EXT-X-TARGETDURATION:6", "#EXT-X-PLAYLIST-TYPE:VOD",
                    "#EXTINF:6,", "a.ts")
    assert errors(text) == {"MISSING_ENDLIST"}


def test_event_playlist_does_not_need_endlist():
    text = playlist("#EXTM3U", "#EXT-X-TARGETDURATION:6", "#EXT-X-PLAYLIST-TYPE:EVENT",
                    "#EXTINF:6,", "a.ts")
    assert errors(text) == set()


def test_multiple_errors_reported_together():
    text = playlist("#EXT-X-PLAYLIST-TYPE:VOD", "#EXT-X-MEDIA-SEQUENCE:x")
    assert errors(text) == {"MISSING_EXTM3U", "MISSING_TARGETDURATION",
                            "MEDIA_SEQUENCE_NOT_INT", "NO_SEGMENTS", "MISSING_ENDLIST"}


@given(target=st.integers(1, 30),
       durations=st.lists(st.integers(1, 40000).map(lambda ms: ms / 1000), min_size=1, max_size=20))
def test_exceeds_property(target, durations):
    lines = ["#EXTM3U", f"#EXT-X-TARGETDURATION:{target}"]
    for d in durations:
        lines += [f"#EXTINF:{d:.3f},", "s.ts"]
    # reference rounding using exact millisecond integers, half-up
    expected = any((round(d * 1000) + 500) // 1000 > target for d in durations)
    assert ("SEGMENT_EXCEEDS_TARGET" in errors(playlist(*lines))) is expected
