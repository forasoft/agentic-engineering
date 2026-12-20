"""Validate an HLS media playlist."""
import math
import re

_UINT_RE = re.compile(r"^[0-9]+$")


def _round_half_up(x):
    return math.floor(x + 0.5)


def _tag_value(line, tag):
    return line[len(tag):].strip()


def validate_media_playlist(text: str) -> list:
    """Return a list of unique error codes (empty when the playlist is valid)."""
    errors = []

    def add(code):
        if code not in errors:
            errors.append(code)

    lines = [ln.strip() for ln in text.splitlines()]
    non_empty = [ln for ln in lines if ln]
    if not non_empty or non_empty[0] != "#EXTM3U":
        add("MISSING_EXTM3U")

    target = None
    has_target = False
    durations = []
    has_endlist = False
    playlist_type = None

    for line in non_empty:
        if line.startswith("#EXT-X-TARGETDURATION:"):
            has_target = True
            try:
                target = float(_tag_value(line, "#EXT-X-TARGETDURATION:"))
            except ValueError:
                target = None
        elif line.startswith("#EXTINF:"):
            value = _tag_value(line, "#EXTINF:").split(",", 1)[0].strip()
            try:
                durations.append(float(value))
            except ValueError:
                durations.append(None)
        elif line.startswith("#EXT-X-MEDIA-SEQUENCE:"):
            if not _UINT_RE.match(_tag_value(line, "#EXT-X-MEDIA-SEQUENCE:")):
                add("MEDIA_SEQUENCE_NOT_INT")
        elif line == "#EXT-X-MEDIA-SEQUENCE":
            add("MEDIA_SEQUENCE_NOT_INT")
        elif line.startswith("#EXT-X-PLAYLIST-TYPE:"):
            playlist_type = _tag_value(line, "#EXT-X-PLAYLIST-TYPE:").upper()
        elif line == "#EXT-X-ENDLIST":
            has_endlist = True

    if not has_target:
        add("MISSING_TARGETDURATION")
    elif target is not None:
        for d in durations:
            if d is not None and _round_half_up(d) > target:
                add("SEGMENT_EXCEEDS_TARGET")
                break

    if not durations:
        add("NO_SEGMENTS")

    if playlist_type == "VOD" and not has_endlist:
        add("MISSING_ENDLIST")

    return errors
