import math
import re


def validate_media_playlist(text: str) -> list:
    errors = set()

    lines = [ln.strip() for ln in text.splitlines()]
    non_empty = [ln for ln in lines if ln]

    if not non_empty or non_empty[0] != "#EXTM3U":
        errors.add("MISSING_EXTM3U")

    has_target = False
    target = None
    has_extinf = False
    durations = []
    has_endlist = False
    playlist_type = None

    for ln in non_empty:
        if ln.startswith("#EXT-X-TARGETDURATION:") or ln == "#EXT-X-TARGETDURATION":
            has_target = True
            value = ln.split(":", 1)[1].strip() if ":" in ln else ""
            try:
                parsed = float(value)
                if math.isfinite(parsed):
                    target = parsed
            except ValueError:
                pass

        elif ln.startswith("#EXT-X-MEDIA-SEQUENCE:"):
            value = ln.split(":", 1)[1].strip()
            if not re.fullmatch(r"[0-9]+", value):
                errors.add("MEDIA_SEQUENCE_NOT_INT")

        elif ln.startswith("#EXT-X-PLAYLIST-TYPE:"):
            playlist_type = ln.split(":", 1)[1].strip()

        elif ln == "#EXT-X-ENDLIST":
            has_endlist = True

        elif ln.startswith("#EXTINF:"):
            has_extinf = True
            dur_text = ln[len("#EXTINF:"):].split(",", 1)[0].strip()
            try:
                d = float(dur_text)
                if math.isfinite(d):
                    durations.append(d)
            except ValueError:
                pass

    if not has_target:
        errors.add("MISSING_TARGETDURATION")

    if has_target and target is not None:
        for d in durations:
            if math.floor(d + 0.5) > target:
                errors.add("SEGMENT_EXCEEDS_TARGET")
                break

    if not has_extinf:
        errors.add("NO_SEGMENTS")

    if playlist_type == "VOD" and not has_endlist:
        errors.add("MISSING_ENDLIST")

    return list(errors)
