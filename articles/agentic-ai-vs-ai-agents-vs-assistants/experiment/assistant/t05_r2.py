import math
import re


def validate_media_playlist(text: str) -> list:
    errors = set()
    lines = [ln.strip() for ln in text.splitlines()]
    nonempty = [ln for ln in lines if ln]

    if not nonempty or nonempty[0] != "#EXTM3U":
        errors.add("MISSING_EXTM3U")

    has_target = False
    target = None
    has_extinf = False
    segment_durations = []
    media_seq_values = []
    playlist_type = None
    has_endlist = False

    for ln in nonempty:
        if ln.startswith("#EXT-X-TARGETDURATION:"):
            has_target = True
            if target is None:
                try:
                    target = float(ln.split(":", 1)[1].strip())
                except ValueError:
                    target = None
        elif ln.startswith("#EXTINF:"):
            has_extinf = True
            value = ln.split(":", 1)[1].split(",", 1)[0].strip()
            try:
                segment_durations.append(float(value))
            except ValueError:
                pass
        elif ln.startswith("#EXT-X-MEDIA-SEQUENCE:"):
            media_seq_values.append(ln.split(":", 1)[1].strip())
        elif ln.startswith("#EXT-X-PLAYLIST-TYPE:"):
            playlist_type = ln.split(":", 1)[1].strip()
        elif ln == "#EXT-X-ENDLIST":
            has_endlist = True

    if not has_target:
        errors.add("MISSING_TARGETDURATION")
    elif target is not None:
        if any(math.floor(d + 0.5) > target for d in segment_durations):
            errors.add("SEGMENT_EXCEEDS_TARGET")

    if any(not re.fullmatch(r"[0-9]+", v) for v in media_seq_values):
        errors.add("MEDIA_SEQUENCE_NOT_INT")

    if not has_extinf:
        errors.add("NO_SEGMENTS")

    if playlist_type == "VOD" and not has_endlist:
        errors.add("MISSING_ENDLIST")

    return sorted(errors)
