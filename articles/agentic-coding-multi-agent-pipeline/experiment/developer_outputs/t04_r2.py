def build_master_playlist(renditions: list) -> str:
    lines = ["#EXTM3U"]
    for r in sorted(renditions, key=lambda r: int(r["bandwidth"])):
        lines.append(
            "#EXT-X-STREAM-INF:"
            f"BANDWIDTH={int(r['bandwidth'])},"
            f"RESOLUTION={int(r['width'])}x{int(r['height'])},"
            f"CODECS=\"{r['codecs']}\""
        )
        lines.append(r["uri"])
    return "\n".join(lines) + "\n"
