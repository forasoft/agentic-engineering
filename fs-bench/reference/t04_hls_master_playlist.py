def build_master_playlist(renditions):
    lines = ["#EXTM3U", "#EXT-X-VERSION:3"]
    for r in sorted(renditions, key=lambda r: r["bandwidth"]):
        lines.append('#EXT-X-STREAM-INF:BANDWIDTH=%d,RESOLUTION=%dx%d,CODECS="%s"'
                     % (r["bandwidth"], r["width"], r["height"], r["codecs"]))
        lines.append(r["uri"])
    return "\n".join(lines) + "\n"
