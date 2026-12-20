"""Tests for hls_validate.validate_media_playlist (see spec/hls_validate.md)."""
import os
import sys

import pytest
from hypothesis import given, strategies as st

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from hls_validate import validate_media_playlist  # noqa: E402

ALL_CODES = {
    "MISSING_EXTM3U",
    "MISSING_TARGETDURATION",
    "SEGMENT_EXCEEDS_TARGET",
    "MEDIA_SEQUENCE_NOT_INT",
    "NO_SEGMENTS",
    "MISSING_ENDLIST",
}


def playlist(*lines, header=True, target=6, durations=(6.0, 6.0, 4.0), endlist=True, extra=()):
    out = []
    if header:
        out.append("#EXTM3U")
    out.append("#EXT-X-VERSION:3")
    if target is not None:
        out.append(f"#EXT-X-TARGETDURATION:{target}")
    out.extend(extra)
    out.extend(lines)
    for i, d in enumerate(durations):
        out.append(f"#EXTINF:{d},")
        out.append(f"seg{i}.ts")
    if endlist:
        out.append("#EXT-X-ENDLIST")
    return "\n".join(out) + "\n"


def check(text):
    """Run the validator and enforce the return-value contract."""
    result = validate_media_playlist(text)
    assert isinstance(result, list)
    assert len(result) == len(set(result)), f"duplicate codes: {result}"
    assert set(result) <= ALL_CODES, f"unknown codes: {result}"
    return set(result)


# --- valid playlists ----------------------------------------------------------

VALID_VOD = """#EXTM3U
#EXT-X-VERSION:3
#EXT-X-TARGETDURATION:10
#EXT-X-MEDIA-SEQUENCE:0
#EXT-X-PLAYLIST-TYPE:VOD
#EXTINF:9.009,
http://media.example.com/first.ts
#EXTINF:9.009,
http://media.example.com/second.ts
#EXTINF:3.003,
http://media.example.com/third.ts
#EXT-X-ENDLIST
"""


def test_valid_vod_playlist():
    assert validate_media_playlist(VALID_VOD) == []


def test_valid_live_playlist_without_endlist():
    text = playlist(extra=["#EXT-X-MEDIA-SEQUENCE:2680"], endlist=False)
    assert check(text) == set()


def test_valid_event_playlist_without_endlist():
    assert check(playlist(extra=["#EXT-X-PLAYLIST-TYPE:EVENT"], endlist=False)) == set()


def test_crlf_line_endings():
    assert check(VALID_VOD.replace("\n", "\r\n")) == set()


def test_leading_blank_lines_before_extm3u():
    assert check("\n\n  \n" + VALID_VOD) == set()


def test_extinf_with_title():
    text = "#EXTM3U\n#EXT-X-TARGETDURATION:6\n#EXTINF:5.5,Intro scene\nintro.ts\n#EXT-X-ENDLIST\n"
    assert check(text) == set()


# --- MISSING_EXTM3U -----------------------------------------------------------

def test_missing_extm3u():
    assert check(playlist(header=False)) == {"MISSING_EXTM3U"}


def test_extm3u_not_first_line():
    text = "#EXT-X-VERSION:3\n#EXTM3U\n#EXT-X-TARGETDURATION:6\n#EXTINF:5,\na.ts\n"
    assert check(text) == {"MISSING_EXTM3U"}


def test_empty_text():
    assert check("") == {"MISSING_EXTM3U", "MISSING_TARGETDURATION", "NO_SEGMENTS"}


# --- MISSING_TARGETDURATION ---------------------------------------------------

def test_missing_targetduration():
    assert check(playlist(target=None)) == {"MISSING_TARGETDURATION"}


def test_segment_check_skipped_without_targetduration():
    result = check(playlist(target=None, durations=(100.0,)))
    assert "SEGMENT_EXCEEDS_TARGET" not in result
    assert "MISSING_TARGETDURATION" in result


# --- SEGMENT_EXCEEDS_TARGET ---------------------------------------------------

@pytest.mark.parametrize(
    "duration, exceeds",
    [
        (6.0, False),
        (6.4, False),
        (6.499, False),
        (5.5, False),   # rounds to 6
        (6.5, True),    # .5 rounds up to 7
        (6.6, True),    # rounds to 7 (would be missed by truncation)
        (6.999, True),
        (7.0, True),
        (12, True),
    ],
)
def test_segment_duration_rounding_against_target(duration, exceeds):
    result = check(playlist(target=6, durations=(4.0, duration, 4.0)))
    assert ("SEGMENT_EXCEEDS_TARGET" in result) is exceeds
    assert result - {"SEGMENT_EXCEEDS_TARGET"} == set()


def test_multiple_exceeding_segments_reported_once():
    result = validate_media_playlist(playlist(target=2, durations=(5, 6, 7)))
    assert result.count("SEGMENT_EXCEEDS_TARGET") == 1


# --- MEDIA_SEQUENCE_NOT_INT ---------------------------------------------------

@pytest.mark.parametrize("value", ["0", "1", "2680", "4294967295"])
def test_media_sequence_valid(value):
    assert check(playlist(extra=[f"#EXT-X-MEDIA-SEQUENCE:{value}"])) == set()


@pytest.mark.parametrize("value", ["-1", "1.5", "abc", "", "0x10", "1e3"])
def test_media_sequence_not_int(value):
    assert check(playlist(extra=[f"#EXT-X-MEDIA-SEQUENCE:{value}"])) == {"MEDIA_SEQUENCE_NOT_INT"}


def test_media_sequence_absent_is_fine():
    assert "MEDIA_SEQUENCE_NOT_INT" not in check(playlist())


# --- NO_SEGMENTS ----------------------------------------------------------------

def test_no_segments():
    assert check(playlist(durations=(), endlist=False)) == {"NO_SEGMENTS"}


def test_uri_without_extinf_is_no_segments():
    text = "#EXTM3U\n#EXT-X-TARGETDURATION:6\nseg0.ts\n"
    assert check(text) == {"NO_SEGMENTS"}


# --- MISSING_ENDLIST --------------------------------------------------------------

def test_vod_without_endlist():
    text = playlist(extra=["#EXT-X-PLAYLIST-TYPE:VOD"], endlist=False)
    assert check(text) == {"MISSING_ENDLIST"}


def test_vod_with_endlist():
    assert check(playlist(extra=["#EXT-X-PLAYLIST-TYPE:VOD"])) == set()


def test_event_without_endlist_is_not_error():
    text = playlist(extra=["#EXT-X-PLAYLIST-TYPE:EVENT"], endlist=False)
    assert "MISSING_ENDLIST" not in check(text)


# --- combinations ---------------------------------------------------------------

def test_several_errors_at_once():
    text = (
        "#EXT-X-MEDIA-SEQUENCE:x\n"
        "#EXT-X-PLAYLIST-TYPE:VOD\n"
    )
    assert check(text) == {
        "MISSING_EXTM3U",
        "MISSING_TARGETDURATION",
        "MEDIA_SEQUENCE_NOT_INT",
        "NO_SEGMENTS",
        "MISSING_ENDLIST",
    }


def test_all_errors_that_can_coexist_with_segment_check():
    text = (
        "#EXT-X-TARGETDURATION:4\n"
        "#EXT-X-MEDIA-SEQUENCE:-5\n"
        "#EXT-X-PLAYLIST-TYPE:VOD\n"
        "#EXTINF:10.0,\nseg.ts\n"
    )
    assert check(text) == {
        "MISSING_EXTM3U",
        "SEGMENT_EXCEEDS_TARGET",
        "MEDIA_SEQUENCE_NOT_INT",
        "MISSING_ENDLIST",
    }


# --- properties -------------------------------------------------------------------

def round_half_up_ms(ms):
    return (ms + 500) // 1000


@given(
    target=st.integers(min_value=1, max_value=30),
    data=st.data(),
)
def test_property_segment_exceeds_matches_round_half_up(target, data):
    ms = data.draw(st.lists(st.integers(min_value=1, max_value=60_000), min_size=1, max_size=20))
    durations = [f"{m // 1000}.{m % 1000:03d}" for m in ms]
    result = check(playlist(target=target, durations=durations))
    expected = any(round_half_up_ms(m) > target for m in ms)
    assert ("SEGMENT_EXCEEDS_TARGET" in result) is expected
    assert result - {"SEGMENT_EXCEEDS_TARGET"} == set()


@given(st.integers(min_value=0, max_value=10**12))
def test_property_any_non_negative_media_sequence_is_valid(n):
    assert check(playlist(extra=[f"#EXT-X-MEDIA-SEQUENCE:{n}"])) == set()
