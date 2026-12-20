def parse_sdp_codecs(sdp):
    maps = {}
    for l in sdp.splitlines():
        if l.startswith("a=rtpmap:"):
            pt, enc = l[9:].split(None, 1); b = enc.strip().split("/")
            maps[int(pt)] = (b[0], int(b[1]), int(b[2]) if len(b) > 2 else None)
    out = []
    for l in sdp.splitlines():
        if l.startswith("m="):
            p = l[2:].split()
            cs = []
            for pt in map(int, p[3:]):
                n, c, ch = maps.get(pt, ({0: "PCMU", 8: "PCMA", 9: "G722"}[pt], 8000, None))
                cs.append({"pt": pt, "name": n, "clock": c, "channels": ch})
            out.append({"media": p[0], "port": int(p[1]), "codecs": cs})
    return out
