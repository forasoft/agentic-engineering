"""Validate an HLS media playlist (RFC 8216 subset). Standard library only."""

import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

_NON_NEG_INT = re.compile(r"[0-9]+")


def _parse_decimal(text):
    try:
        value = Decimal(text.strip())
    except (InvalidOperation, AttributeError):
        return None
    if not value.is_finite():
        return None
    return value


def _tag_value(line, prefix):
    return line[len(prefix):]


def validate_media_playlist(text: str) -> list:
    errors = set()

    if text is None:
        text = ""
    if text.startswith("\ufeff"):
        text = text[1:]
    lines = [raw.strip() for raw in text.splitlines()]
    lines = [line for line in lines if line]

    # MISSING_EXTM3U: first non-empty line must be #EXTM3U
    if not lines or lines[0] != "#EXTM3U":
        errors.add("MISSING_EXTM3U")

    target_duration = None
    has_target_tag = False
    media_sequence_values = []
    playlist_type = None
    has_endlist = False
    extinf_durations = []
    has_extinf = False

    for line in lines:
        if line.startswith("#EXT-X-TARGETDURATION:"):
            has_target_tag = True
            if target_duration is None:
                target_duration = _parse_decimal(
                    _tag_value(line, "#EXT-X-TARGETDURATION:"))
        elif line == "#EXT-X-TARGETDURATION":
            has_target_tag = True
        elif line.startswith("#EXT-X-MEDIA-SEQUENCE"):
            if line.startswith("#EXT-X-MEDIA-SEQUENCE:"):
                media_sequence_values.append(
                    _tag_value(line, "#EXT-X-MEDIA-SEQUENCE:"))
            else:
                media_sequence_values.append("")
        elif line.startswith("#EXT-X-PLAYLIST-TYPE:"):
            playlist_type = _tag_value(line, "#EXT-X-PLAYLIST-TYPE:").strip()
        elif line == "#EXT-X-ENDLIST":
            has_endlist = True
        elif line.startswith("#EXTINF:") or line == "#EXTINF":
            has_extinf = True
            if line.startswith("#EXTINF:"):
                duration_text = _tag_value(line, "#EXTINF:").split(",", 1)[0]
                duration = _parse_decimal(duration_text)
                if duration is not None:
                    extinf_durations.append(duration)

    # MISSING_TARGETDURATION
    if not has_target_tag:
        errors.add("MISSING_TARGETDURATION")

    # SEGMENT_EXCEEDS_TARGET: only when TARGETDURATION exists
    if has_target_tag and target_duration is not None:
        for duration in extinf_durations:
            rounded = duration.quantize(Decimal(1), rounding=ROUND_HALF_UP)
            if rounded > target_duration:
                errors.add("SEGMENT_EXCEEDS_TARGET")
                break

    # MEDIA_SEQUENCE_NOT_INT
    for value in media_sequence_values:
        if not _NON_NEG_INT.fullmatch(value.strip()):
            errors.add("MEDIA_SEQUENCE_NOT_INT")
            break

    # NO_SEGMENTS
    if not has_extinf:
        errors.add("NO_SEGMENTS")

    # MISSING_ENDLIST for VOD playlists
    if playlist_type == "VOD" and not has_endlist:
        errors.add("MISSING_ENDLIST")

    return sorted(errors)
