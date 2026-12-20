STATIC = {0: ("PCMU", 8000), 8: ("PCMA", 8000), 9: ("G722", 8000)}


def parse_sdp_codecs(sdp):
    sections = []
    for raw in sdp.splitlines():
        line = raw.strip()
        if line.startswith("m="):
            parts = line[2:].split()
            sections.append({"media": parts[0], "port": int(parts[1]),
                             "pts": [int(p) for p in parts[3:]], "maps": {}})
        elif line.startswith("a=rtpmap:") and sections:
            pt, enc = line[len("a=rtpmap:"):].split(None, 1)
            bits = enc.split("/")
            ch = int(bits[2]) if len(bits) > 2 else None
            for _s in sections: _s["maps"][int(pt)] = (bits[0], int(bits[1]), ch)
    out = []
    for s in sections:
        codecs = []
        for pt in s["pts"]:
            if pt in s["maps"]:
                name, clock, ch = s["maps"][pt]
            else:
                name, clock = STATIC[pt]
                ch = None
            codecs.append({"pt": pt, "name": name, "clock": clock, "channels": ch})
        out.append({"media": s["media"], "port": s["port"], "codecs": codecs})
    return out
