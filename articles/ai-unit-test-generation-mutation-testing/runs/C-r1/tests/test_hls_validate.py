"""Unit tests for hls_validate.validate_media_playlist (from spec/hls_validate.md)."""
import pytest

from hls_validate import validate_media_playlist


def playlist(
    target="6",
    durations=("6.0", "6.0"),
    extra=(),
    endlist=True,
    header="#EXTM3U",
    seq=None,
):
    lines = []
    if header is not None:
        lines.append(header)
    lines.append("#EXT-X-VERSION:3")
    if target is not None:
        lines.append(f"#EXT-X-TARGETDURATION:{target}")
    if seq is not None:
        lines.append(f"#EXT-X-MEDIA-SEQUENCE:{seq}")
    lines.extend(extra)
    for i, d in enumerate(durations):
        lines.append(f"#EXTINF:{d},")
        lines.append(f"seg{i}.ts")
    if endlist:
        lines.append("#EXT-X-ENDLIST")
    return "\n".join(lines) + "\n"


def codes(text):
    res = validate_media_playlist(text)
    assert isinstance(res, list)
    assert len(res) == len(set(res)), "duplicate error codes"
    return set(res)


def test_valid_playlist_returns_empty_list():
    assert validate_media_playlist(playlist()) == []


def test_valid_playlist_with_media_sequence_and_vod():
    p = playlist(seq="0", extra=["#EXT-X-PLAYLIST-TYPE:VOD"])
    assert validate_media_playlist(p) == []


def test_crlf_line_endings_valid():
    assert validate_media_playlist(playlist().replace("\n", "\r\n")) == []


# --- MISSING_EXTM3U -------------------------------------------------------

def test_missing_extm3u():
    assert "MISSING_EXTM3U" in codes(playlist(header=None))


def test_wrong_first_line():
    assert "MISSING_EXTM3U" in codes(playlist(header="#EXTM3"))


def test_extm3u_not_first_nonempty_line():
    text = "#EXT-X-VERSION:3\n" + playlist()
    assert "MISSING_EXTM3U" in codes(text)


def test_leading_blank_lines_allowed_before_extm3u():
    assert "MISSING_EXTM3U" not in codes("\n\n" + playlist())


def test_empty_input_reports_missing_header():
    assert "MISSING_EXTM3U" in codes("")


# --- MISSING_TARGETDURATION ----------------------------------------------

def test_missing_targetduration():
    assert codes(playlist(target=None)) == {"MISSING_TARGETDURATION"}


def test_no_exceeds_check_without_targetduration():
    res = codes(playlist(target=None, durations=("100.0",)))
    assert "SEGMENT_EXCEEDS_TARGET" not in res
    assert "MISSING_TARGETDURATION" in res


# --- SEGMENT_EXCEEDS_TARGET ----------------------------------------------

@pytest.mark.parametrize(
    "dur,target,bad",
    [
        ("6.0", "6", False),
        ("6.4", "6", False),   # rounds to 6
        ("6.49", "6", False),
        ("6.5", "6", True),    # .5 rounds up to 7
        ("6.51", "6", True),
        ("7.0", "6", True),
        ("6.5", "7", False),   # 7 <= 7
        ("0.4", "1", False),
        ("10.0", "10", False),
        ("11.0", "10", True),
    ],
)
def test_segment_rounding_rule(dur, target, bad):
    res = codes(playlist(target=target, durations=("2.0", dur)))
    assert ("SEGMENT_EXCEEDS_TARGET" in res) is bad


def test_exceeding_segment_alone_is_only_error():
    assert codes(playlist(target="6", durations=("9.0",))) == {"SEGMENT_EXCEEDS_TARGET"}


def test_multiple_exceeding_segments_reported_once():
    res = validate_media_playlist(playlist(target="2", durations=("5.0", "6.0", "7.0")))
    assert res.count("SEGMENT_EXCEEDS_TARGET") == 1


def test_exceeding_segment_not_first():
    assert "SEGMENT_EXCEEDS_TARGET" in codes(playlist(target="6", durations=("6.0", "6.0", "8.0")))


def test_extinf_with_title_is_parsed():
    p = playlist(target="6", durations=("9.0,some title",))
    assert "SEGMENT_EXCEEDS_TARGET" in codes(p)


# --- MEDIA_SEQUENCE_NOT_INT ----------------------------------------------

@pytest.mark.parametrize("val", ["abc", "-1", "1.5", "", "1e3", "0x10"])
def test_media_sequence_invalid(val):
    assert "MEDIA_SEQUENCE_NOT_INT" in codes(playlist(seq=val))


@pytest.mark.parametrize("val", ["0", "1", "42", "123456789"])
def test_media_sequence_valid(val):
    assert "MEDIA_SEQUENCE_NOT_INT" not in codes(playlist(seq=val))


def test_media_sequence_absent_is_fine():
    assert "MEDIA_SEQUENCE_NOT_INT" not in codes(playlist(seq=None))


# --- NO_SEGMENTS ----------------------------------------------------------

def test_no_segments():
    assert codes(playlist(durations=())) == {"NO_SEGMENTS"}


def test_segments_present_no_error():
    assert "NO_SEGMENTS" not in codes(playlist(durations=("1.0",)))


# --- MISSING_ENDLIST ------------------------------------------------------

def test_vod_without_endlist():
    p = playlist(extra=["#EXT-X-PLAYLIST-TYPE:VOD"], endlist=False)
    assert codes(p) == {"MISSING_ENDLIST"}


def test_vod_with_endlist_ok():
    p = playlist(extra=["#EXT-X-PLAYLIST-TYPE:VOD"], endlist=True)
    assert "MISSING_ENDLIST" not in codes(p)


def test_event_without_endlist_ok():
    p = playlist(extra=["#EXT-X-PLAYLIST-TYPE:EVENT"], endlist=False)
    assert "MISSING_ENDLIST" not in codes(p)


def test_no_playlist_type_without_endlist_ok():
    assert validate_media_playlist(playlist(endlist=False)) == []


# --- combinations ---------------------------------------------------------

def test_multiple_errors_reported_together():
    text = "#EXT-X-MEDIA-SEQUENCE:x\n#EXT-X-PLAYLIST-TYPE:VOD\n"
    res = codes(text)
    assert {
        "MISSING_EXTM3U",
        "MISSING_TARGETDURATION",
        "MEDIA_SEQUENCE_NOT_INT",
        "NO_SEGMENTS",
        "MISSING_ENDLIST",
    } <= res


def test_result_independent_of_order_use_sets():
    p = playlist(target="2", durations=("9.0",), seq="bad", extra=["#EXT-X-PLAYLIST-TYPE:VOD"], endlist=False)
    assert codes(p) == {"SEGMENT_EXCEEDS_TARGET", "MEDIA_SEQUENCE_NOT_INT", "MISSING_ENDLIST"}
