import math


def validate_media_playlist(text):
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    errs = []
    if not lines or lines[0] != "#EXTM3U":
        errs.append("MISSING_EXTM3U")
    target = None
    durs = []
    vod = False
    end = False
    for l in lines:
        if l.startswith("#EXT-X-TARGETDURATION:"):
            target = int(l.split(":", 1)[1])
        elif l.startswith("#EXT-X-MEDIA-SEQUENCE:"):
            v = l.split(":", 1)[1].strip()
            if not v.isdigit():
                errs.append("MEDIA_SEQUENCE_NOT_INT")
        elif l.startswith("#EXTINF:"):
            durs.append(float(l.split(":", 1)[1].split(",")[0]))
        elif l.startswith("#EXT-X-PLAYLIST-TYPE:"):
            vod = l.split(":", 1)[1].strip() == "VOD"
        elif l == "#EXT-X-ENDLIST":
            end = True
    if target is None:
        errs.append("MISSING_TARGETDURATION")
    elif any(math.floor(d + 0.5) > target for d in durs):
        errs.append("SEGMENT_EXCEEDS_TARGET")
    if not durs:
        errs.append("NO_SEGMENTS")
    if vod and not end:
        errs.append("MISSING_ENDLIST")
    return errs
