"""Parse codecs per media section from a WebRTC SDP."""

# RFC 3551 static payload types: pt -> (name, clock, channels)
STATIC_PAYLOAD_TYPES = {
    0: ("PCMU", 8000, None),
    3: ("GSM", 8000, None),
    4: ("G723", 8000, None),
    5: ("DVI4", 8000, None),
    6: ("DVI4", 16000, None),
    7: ("LPC", 8000, None),
    8: ("PCMA", 8000, None),
    9: ("G722", 8000, None),
    10: ("L16", 44100, 2),
    11: ("L16", 44100, None),
    12: ("QCELP", 8000, None),
    13: ("CN", 8000, None),
    14: ("MPA", 90000, None),
    15: ("G728", 8000, None),
    16: ("DVI4", 11025, None),
    17: ("DVI4", 22050, None),
    18: ("G729", 8000, None),
    25: ("CelB", 90000, None),
    26: ("JPEG", 90000, None),
    28: ("nv", 90000, None),
    31: ("H261", 90000, None),
    32: ("MPV", 90000, None),
    33: ("MP2T", 90000, None),
    34: ("H263", 90000, None),
}


def _parse_rtpmap(value):
    """'111 opus/48000/2' -> (111, ('opus', 48000, 2)) or None if malformed."""
    parts = value.strip().split(None, 1)
    if len(parts) != 2:
        return None
    try:
        pt = int(parts[0])
        enc = parts[1].strip().split("/")
        name = enc[0]
        clock = int(enc[1])
        channels = int(enc[2]) if len(enc) > 2 and enc[2] != "" else None
    except (ValueError, IndexError):
        return None
    return pt, (name, clock, channels)


def parse_sdp_codecs(sdp: str) -> list:
    """Return [{"media", "port", "codecs": [{"pt","name","clock","channels"}]}] per m-line.

    Payload types on the m-line that are not integers (e.g. webrtc-datachannel)
    are ignored, as are dynamic payload types with neither an rtpmap nor a
    static RFC 3551 entry.
    """
    sections = []  # list of (media, port, [pts], {pt: rtpmap})
    for raw in sdp.splitlines():
        line = raw.strip()
        if line.startswith("m="):
            fields = line[2:].split()
            if len(fields) < 3:
                continue
            media = fields[0]
            port = int(fields[1].split("/")[0])
            pts = []
            for fmt in fields[3:]:
                try:
                    pts.append(int(fmt))
                except ValueError:
                    pass
            sections.append((media, port, pts, {}))
        elif line.startswith("a=rtpmap:") and sections:
            parsed = _parse_rtpmap(line[len("a=rtpmap:"):])
            if parsed is not None:
                sections[-1][3].setdefault(parsed[0], parsed[1])

    result = []
    for media, port, pts, rtpmaps in sections:
        codecs = []
        for pt in pts:
            info = rtpmaps.get(pt) or STATIC_PAYLOAD_TYPES.get(pt)
            if info is None:
                continue
            name, clock, channels = info
            codecs.append({"pt": pt, "name": name, "clock": clock, "channels": channels})
        result.append({"media": media, "port": port, "codecs": codecs})
    return result
