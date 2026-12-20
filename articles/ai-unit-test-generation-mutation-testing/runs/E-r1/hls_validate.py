"""Minimal validation of an HLS media playlist (RFC 8216)."""

import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

__all__ = ["validate_media_playlist"]

_UINT_RE = re.compile(r"^[0-9]+$")


def _round_half_up(value: str):
    """Round a decimal string to the nearest integer, .5 rounding up.

    Returns None if the value is not a number.
    """
    try:
        d = Decimal(value.strip())
    except InvalidOperation:
        return None
    if not d.is_finite():
        return None
    return int(d.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _tag_value(line: str, tag: str):
    """Return the value after 'TAG:' if line is that tag, else None."""
    prefix = tag + ":"
    if line.startswith(prefix):
        return line[len(prefix):].strip()
    return None


def validate_media_playlist(text: str) -> list:
    """Return a sorted list of distinct error codes; [] when the playlist is valid."""
    errors = set()
    lines = [ln.strip() for ln in text.splitlines()]
    non_empty = [ln for ln in lines if ln]

    if not non_empty or non_empty[0] != "#EXTM3U":
        errors.add("MISSING_EXTM3U")

    target = None
    has_target = False
    durations = []
    has_extinf = False
    has_endlist = False
    playlist_type = None

    for ln in non_empty:
        v = _tag_value(ln, "#EXT-X-TARGETDURATION")
        if v is not None:
            has_target = True
            target = _round_half_up(v) if _UINT_RE.match(v) else None
            continue
        v = _tag_value(ln, "#EXTINF")
        if v is not None:
            has_extinf = True
            durations.append(v.split(",", 1)[0])
            continue
        v = _tag_value(ln, "#EXT-X-MEDIA-SEQUENCE")
        if v is not None:
            if not _UINT_RE.match(v):
                errors.add("MEDIA_SEQUENCE_NOT_INT")
            continue
        if ln == "#EXT-X-MEDIA-SEQUENCE":  # tag present with no value
            errors.add("MEDIA_SEQUENCE_NOT_INT")
            continue
        v = _tag_value(ln, "#EXT-X-PLAYLIST-TYPE")
        if v is not None:
            playlist_type = v.upper()
            continue
        if ln == "#EXT-X-ENDLIST":
            has_endlist = True
        elif ln == "#EXT-X-TARGETDURATION":
            has_target = True

    if not has_target:
        errors.add("MISSING_TARGETDURATION")
    elif target is not None:
        for d in durations:
            r = _round_half_up(d)
            if r is not None and r > target:
                errors.add("SEGMENT_EXCEEDS_TARGET")
                break

    if not has_extinf:
        errors.add("NO_SEGMENTS")

    if playlist_type == "VOD" and not has_endlist:
        errors.add("MISSING_ENDLIST")

    return sorted(errors)
