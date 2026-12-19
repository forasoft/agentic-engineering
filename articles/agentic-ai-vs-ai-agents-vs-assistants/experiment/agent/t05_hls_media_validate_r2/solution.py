import math
import re

_UINT_RE = re.compile(r"[0-9]+")


def _tag_and_value(line):
    """Split a playlist line into (tag, value). Value is None when there is no colon."""
    if ":" in line:
        tag, value = line.split(":", 1)
        return tag, value.strip()
    return line, None


def _parse_float(text):
    try:
        value = float(text)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(value):
        return None
    return value


def validate_media_playlist(text: str) -> list:
    errors = set()
    lines = [ln.strip() for ln in text.splitlines()]
    lines = [ln for ln in lines if ln]

    # MISSING_EXTM3U: first non-empty line must be #EXTM3U
    if not lines or lines[0] != "#EXTM3U":
        errors.add("MISSING_EXTM3U")

    target_duration = None
    has_target = False
    has_segments = False
    has_endlist = False
    playlist_type = None
    media_sequence_values = []
    extinf_durations = []

    for line in lines:
        if not line.startswith("#"):
            continue  # URI line
        tag, value = _tag_and_value(line)
        if tag == "#EXT-X-TARGETDURATION":
            if not has_target:
                has_target = True
                if value is not None:
                    target_duration = _parse_float(value)
        elif tag == "#EXTINF":
            has_segments = True
            duration_text = (value or "").split(",", 1)[0].strip()
            extinf_durations.append(_parse_float(duration_text))
        elif tag == "#EXT-X-MEDIA-SEQUENCE":
            media_sequence_values.append(value)
        elif tag == "#EXT-X-ENDLIST":
            has_endlist = True
        elif tag == "#EXT-X-PLAYLIST-TYPE":
            if playlist_type is None:
                playlist_type = value

    if not has_target:
        errors.add("MISSING_TARGETDURATION")
    elif target_duration is not None:
        for duration in extinf_durations:
            if duration is None:
                continue
            if math.floor(duration + 0.5) > target_duration:
                errors.add("SEGMENT_EXCEEDS_TARGET")
                break

    for value in media_sequence_values:
        if value is None or not _UINT_RE.fullmatch(value):
            errors.add("MEDIA_SEQUENCE_NOT_INT")
            break

    if not has_segments:
        errors.add("NO_SEGMENTS")

    if playlist_type == "VOD" and not has_endlist:
        errors.add("MISSING_ENDLIST")

    return sorted(errors)
