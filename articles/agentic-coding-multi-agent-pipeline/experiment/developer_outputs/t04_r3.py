def build_master_playlist(renditions: list) -> str:
    lines = ["#EXTM3U"]
    for r in sorted(renditions, key=lambda item: int(item["bandwidth"])):
        lines.append(
            "#EXT-X-STREAM-INF:"
            f"BANDWIDTH={int(r['bandwidth'])},"
            f"RESOLUTION={int(r['width'])}x{int(r['height'])},"
            f"CODECS=\"{r['codecs']}\""
        )
        lines.append(str(r["uri"]))
    return "\n".join(lines) + "\n"
