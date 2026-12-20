"""Parse the codec list of each media section of a (WebRTC) SDP."""

# RFC 3551 static payload types (tables 4 and 5). Channels are left as None,
# matching the spec ("channels None" for static types without an rtpmap).
STATIC_PAYLOAD_TYPES = {
    0: ("PCMU", 8000),
    3: ("GSM", 8000),
    4: ("G723", 8000),
    5: ("DVI4", 8000),
    6: ("DVI4", 16000),
    7: ("LPC", 8000),
    8: ("PCMA", 8000),
    9: ("G722", 8000),
    10: ("L16", 44100),
    11: ("L16", 44100),
    12: ("QCELP", 8000),
    13: ("CN", 8000),
    14: ("MPA", 90000),
    15: ("G728", 8000),
    16: ("DVI4", 11025),
    17: ("DVI4", 22050),
    18: ("G729", 8000),
    25: ("CelB", 90000),
    26: ("JPEG", 90000),
    28: ("nv", 90000),
    31: ("H261", 90000),
    32: ("MPV", 90000),
    33: ("MP2T", 90000),
    34: ("H263", 90000),
}


def _parse_rtpmap(value):
    """Parse '<pt> <name>/<clock>[/<channels>]' -> (pt, name, clock, channels) or None."""
    parts = value.split(None, 1)
    if len(parts) != 2:
        return None
    try:
        pt = int(parts[0])
    except ValueError:
        return None
    enc = parts[1].strip().split("/")
    if len(enc) < 2 or not enc[0]:
        return None
    try:
        clock = int(enc[1])
        channels = int(enc[2]) if len(enc) > 2 and enc[2] != "" else None
    except ValueError:
        return None
    return pt, enc[0], clock, channels


def _finish(section):
    codecs = []
    for pt in section["pts"]:
        if pt in section["rtpmap"]:
            name, clock, channels = section["rtpmap"][pt]
        elif pt in STATIC_PAYLOAD_TYPES:
            name, clock = STATIC_PAYLOAD_TYPES[pt]
            channels = None
        else:
            # Dynamic payload type without an rtpmap: nothing is known.
            name, clock, channels = None, None, None
        codecs.append({"pt": pt, "name": name, "clock": clock, "channels": channels})
    return {"media": section["media"], "port": section["port"], "codecs": codecs}


def parse_sdp_codecs(sdp):
    """Return one dict per m-line: {"media", "port", "codecs": [...]}, in order.

    Non-numeric formats on an m-line (e.g. "webrtc-datachannel") are not
    payload types and are skipped. rtpmap lines before the first m-line
    (session level) are ignored. If an rtpmap is repeated for the same PT
    within a section, the first one wins.
    """
    result = []
    section = None
    for raw in sdp.splitlines():
        line = raw.strip()
        if line.startswith("m="):
            if section is not None:
                result.append(_finish(section))
            fields = line[2:].split()
            if len(fields) < 3:
                raise ValueError("malformed m-line: %r" % raw)
            # Port may be written as "<port>/<number of ports>".
            port = int(fields[1].split("/")[0])
            pts = []
            for fmt in fields[3:]:
                if fmt.isdigit():
                    pts.append(int(fmt))
            section = {"media": fields[0], "port": port, "pts": pts, "rtpmap": {}}
        elif line.startswith("a=rtpmap:") and section is not None:
            parsed = _parse_rtpmap(line[len("a=rtpmap:"):])
            if parsed is not None:
                pt, name, clock, channels = parsed
                section["rtpmap"].setdefault(pt, (name, clock, channels))
    if section is not None:
        result.append(_finish(section))
    return result
