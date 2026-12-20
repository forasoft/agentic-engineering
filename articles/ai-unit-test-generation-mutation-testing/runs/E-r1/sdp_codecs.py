"""Parse codec information from a (WebRTC) SDP, one entry per m-line."""

import re

__all__ = ["parse_sdp_codecs", "STATIC_PAYLOAD_TYPES"]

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

_RTPMAP_RE = re.compile(r"^a=rtpmap:(\d+)\s+([^/\s]+)/(\d+)(?:/(\d+))?\s*$")


def _codec(pt, rtpmap):
    if pt in rtpmap:
        name, clock, channels = rtpmap[pt]
    elif pt in STATIC_PAYLOAD_TYPES:
        name, clock, channels = STATIC_PAYLOAD_TYPES[pt]
    else:
        # Dynamic payload type without an rtpmap: nothing is known about it.
        name, clock, channels = None, None, None
    return {"pt": pt, "name": name, "clock": clock, "channels": channels}


def parse_sdp_codecs(sdp: str) -> list:
    """Return [{"media", "port", "codecs": [{"pt","name","clock","channels"}]}].

    Session-level lines (before the first m-line) are ignored. Formats on the
    m-line that are not integers (e.g. "webrtc-datachannel") are skipped.
    A dynamic payload type with no rtpmap is reported with name/clock/channels
    set to None.
    """
    sections = []  # list of (media, port, [pts], {pt: (name, clock, ch)})
    for raw in sdp.splitlines():
        line = raw.strip()
        if line.startswith("m="):
            parts = line[2:].split()
            if len(parts) < 3:
                raise ValueError("malformed m-line: %r" % raw)
            media = parts[0]
            port = int(parts[1].split("/")[0])  # "port/count" form allowed
            pts = [int(f) for f in parts[3:] if f.isdigit()]
            sections.append((media, port, pts, {}))
        elif line.startswith("a=rtpmap:") and sections:
            m = _RTPMAP_RE.match(line)
            if not m:
                continue
            pt = int(m.group(1))
            ch = int(m.group(4)) if m.group(4) is not None else None
            # First rtpmap for a pt in a section wins.
            sections[-1][3].setdefault(pt, (m.group(2), int(m.group(3)), ch))

    return [
        {"media": media, "port": port, "codecs": [_codec(pt, rtpmap) for pt in pts]}
        for media, port, pts, rtpmap in sections
    ]
