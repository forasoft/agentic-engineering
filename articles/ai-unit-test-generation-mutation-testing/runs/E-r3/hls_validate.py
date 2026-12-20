"""Minimal validation of an HLS media playlist (RFC 8216)."""

import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

_UINT = re.compile(r"[0-9]+\Z")


def _round_half_up(value):
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _tag_value(line, tag):
    """Return the value after 'TAG:' if line is that tag, else None."""
    prefix = tag + ":"
    if line.startswith(prefix):
        return line[len(prefix):].strip()
    return None


def validate_media_playlist(text):
    """Return a list of error codes (no duplicates); [] when the playlist is valid.

    Unparseable #EXTINF durations or #EXT-X-TARGETDURATION values are ignored
    for the SEGMENT_EXCEEDS_TARGET check (no error code exists for them).
    """
    errors = []

    def add(code):
        if code not in errors:
            errors.append(code)

    if text.startswith("\ufeff"):
        text = text[1:]
    lines = [ln.strip() for ln in text.splitlines()]

    first = next((ln for ln in lines if ln), None)
    if first != "#EXTM3U":
        add("MISSING_EXTM3U")

    target = None
    has_target = False
    durations = []
    has_extinf = False
    has_endlist = False
    playlist_type = None

    for ln in lines:
        value = _tag_value(ln, "#EXT-X-TARGETDURATION")
        if value is not None:
            has_target = True
            try:
                target = Decimal(value)
            except InvalidOperation:
                target = None
            continue
        value = _tag_value(ln, "#EXTINF")
        if value is not None:
            has_extinf = True
            dur = value.split(",", 1)[0].strip()
            try:
                d = Decimal(dur)
                if d.is_finite():
                    durations.append(d)
            except InvalidOperation:
                pass
            continue
        value = _tag_value(ln, "#EXT-X-MEDIA-SEQUENCE")
        if value is not None:
            if not _UINT.match(value):
                add("MEDIA_SEQUENCE_NOT_INT")
            continue
        value = _tag_value(ln, "#EXT-X-PLAYLIST-TYPE")
        if value is not None:
            playlist_type = value
            continue
        if ln == "#EXT-X-ENDLIST":
            has_endlist = True
        elif ln == "#EXT-X-MEDIA-SEQUENCE":  # tag present with no value
            add("MEDIA_SEQUENCE_NOT_INT")

    if not has_target:
        add("MISSING_TARGETDURATION")
    elif target is not None and target.is_finite():
        if any(_round_half_up(d) > target for d in durations):
            add("SEGMENT_EXCEEDS_TARGET")
    if not has_extinf:
        add("NO_SEGMENTS")
    if playlist_type == "VOD" and not has_endlist:
        add("MISSING_ENDLIST")
    return errors
