import pytest

from hls_validate import validate_media_playlist


def playlist(target="6", segs=("6.0",), extra=(), head=("#EXTM3U",), end=False):
    lines = list(head)
    if target is not None:
        lines.append(f"#EXT-X-TARGETDURATION:{target}")
    lines.extend(extra)
    for i, d in enumerate(segs):
        lines.append(f"#EXTINF:{d},")
        lines.append(f"seg{i}.ts")
    if end:
        lines.append("#EXT-X-ENDLIST")
    return "\n".join(lines) + "\n"


def errs(text):
    result = validate_media_playlist(text)
    assert len(result) == len(set(result)), "duplicate error codes"
    return set(result)


def test_valid_playlist_returns_empty_list():
    assert validate_media_playlist(playlist()) == []


def test_valid_vod_with_endlist_and_sequence():
    text = playlist(
        extra=("#EXT-X-PLAYLIST-TYPE:VOD", "#EXT-X-MEDIA-SEQUENCE:0"),
        segs=("6.0", "5.5", "6.006"),
        end=True,
    )
    assert validate_media_playlist(text) == []


def test_crlf_line_endings_valid():
    assert validate_media_playlist(playlist().replace("\n", "\r\n")) == []


# --- MISSING_EXTM3U
def test_missing_extm3u():
    assert errs(playlist(head=())) == {"MISSING_EXTM3U"}


def test_extm3u_not_first_line():
    text = "#EXT-X-VERSION:3\n" + playlist()
    assert "MISSING_EXTM3U" in errs(text)


def test_leading_blank_lines_before_extm3u_ok():
    assert errs("\n\n" + playlist()) == set()


def test_empty_string():
    assert errs("") >= {"MISSING_EXTM3U", "MISSING_TARGETDURATION", "NO_SEGMENTS"}


# --- MISSING_TARGETDURATION
def test_missing_targetduration():
    assert errs(playlist(target=None)) == {"MISSING_TARGETDURATION"}


def test_segment_exceeds_not_checked_without_target():
    # Huge segment, but no target to compare against.
    assert errs(playlist(target=None, segs=("100.0",))) == {"MISSING_TARGETDURATION"}


# --- SEGMENT_EXCEEDS_TARGET
@pytest.mark.parametrize(
    "dur,target,bad",
    [
        ("6.0", "6", False),
        ("6.4", "6", False),     # rounds to 6
        ("6.49", "6", False),
        ("6.5", "6", True),      # .5 rounds up to 7
        ("6.5", "7", False),
        ("6.9", "6", True),
        ("7.0", "6", True),
        ("2.5", "2", True),      # half-up, not banker's rounding
        ("3.5", "3", True),
        ("0.4", "1", False),
        ("10", "9", True),       # integer duration without decimal point
    ],
)
def test_segment_exceeds_target_rounding(dur, target, bad):
    result = errs(playlist(target=target, segs=(dur,)))
    assert result == ({"SEGMENT_EXCEEDS_TARGET"} if bad else set())


def test_exceeds_reported_once_for_many_bad_segments():
    result = validate_media_playlist(playlist(target="2", segs=("9", "9", "9")))
    assert result == ["SEGMENT_EXCEEDS_TARGET"]


def test_any_segment_exceeding_triggers():
    assert errs(playlist(target="6", segs=("6", "6", "8", "6"))) == {"SEGMENT_EXCEEDS_TARGET"}


def test_extinf_with_title_parsed():
    text = "#EXTM3U\n#EXT-X-TARGETDURATION:4\n#EXTINF:9.0,some title\na.ts\n"
    assert errs(text) == {"SEGMENT_EXCEEDS_TARGET"}


# --- MEDIA_SEQUENCE_NOT_INT
@pytest.mark.parametrize("value", ["abc", "-1", "1.5", "", "1e3", "0x10"])
def test_media_sequence_invalid(value):
    text = playlist(extra=(f"#EXT-X-MEDIA-SEQUENCE:{value}",))
    assert errs(text) == {"MEDIA_SEQUENCE_NOT_INT"}


@pytest.mark.parametrize("value", ["0", "1", "123456789"])
def test_media_sequence_valid(value):
    assert errs(playlist(extra=(f"#EXT-X-MEDIA-SEQUENCE:{value}",))) == set()


def test_media_sequence_absent_is_fine():
    assert "MEDIA_SEQUENCE_NOT_INT" not in errs(playlist())


# --- NO_SEGMENTS
def test_no_segments():
    assert errs(playlist(segs=())) == {"NO_SEGMENTS"}


# --- MISSING_ENDLIST
def test_vod_without_endlist():
    text = playlist(extra=("#EXT-X-PLAYLIST-TYPE:VOD",))
    assert errs(text) == {"MISSING_ENDLIST"}


def test_vod_with_endlist_ok():
    assert errs(playlist(extra=("#EXT-X-PLAYLIST-TYPE:VOD",), end=True)) == set()


def test_event_playlist_without_endlist_ok():
    assert errs(playlist(extra=("#EXT-X-PLAYLIST-TYPE:EVENT",))) == set()


def test_live_playlist_without_type_or_endlist_ok():
    assert errs(playlist()) == set()


# --- combinations
def test_multiple_errors_reported_together():
    text = (
        "#EXT-X-PLAYLIST-TYPE:VOD\n"
        "#EXT-X-MEDIA-SEQUENCE:x\n"
    )
    assert errs(text) == {
        "MISSING_EXTM3U",
        "MISSING_TARGETDURATION",
        "MEDIA_SEQUENCE_NOT_INT",
        "NO_SEGMENTS",
        "MISSING_ENDLIST",
    }


def test_exceeds_and_missing_endlist_together():
    text = playlist(target="2", segs=("9",), extra=("#EXT-X-PLAYLIST-TYPE:VOD",))
    assert errs(text) == {"SEGMENT_EXCEEDS_TARGET", "MISSING_ENDLIST"}


def test_returns_list_type():
    assert isinstance(validate_media_playlist(playlist()), list)
    assert isinstance(validate_media_playlist(""), list)
