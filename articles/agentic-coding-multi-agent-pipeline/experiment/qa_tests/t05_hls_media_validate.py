def run(f):
    def chk(name, text, expected):
        got = f(text)
        assert isinstance(got, list), f"{name}: result not a list"
        assert len(got) == len(set(got)), f"{name}: duplicates in {got}"
        assert sorted(got) == sorted(expected), f"{name}: expected {sorted(expected)}, got {sorted(got)}"

    chk("valid VOD",
        "#EXTM3U\n#EXT-X-TARGETDURATION:10\n#EXT-X-PLAYLIST-TYPE:VOD\n"
        "#EXTINF:9.5,\na.ts\n#EXTINF:4.0,\nb.ts\n#EXT-X-ENDLIST\n", [])
    chk("leading blank lines ok",
        "\n\n#EXTM3U\n#EXT-X-TARGETDURATION:6\n#EXT-X-MEDIA-SEQUENCE:0\n#EXTINF:6,\na.ts\n", [])
    chk("missing extm3u",
        "#EXT-X-TARGETDURATION:10\n#EXTINF:5,\na.ts\n", ["MISSING_EXTM3U"])
    chk("missing targetduration",
        "#EXTM3U\n#EXTINF:5,\na.ts\n", ["MISSING_TARGETDURATION"])
    chk("6.5 rounds up to 7 > 6, two segments one code",
        "#EXTM3U\n#EXT-X-TARGETDURATION:6\n#EXTINF:6.5,\na.ts\n#EXTINF:8,\nb.ts\n",
        ["SEGMENT_EXCEEDS_TARGET"])
    chk("6.4 rounds to 6, ok",
        "#EXTM3U\n#EXT-X-TARGETDURATION:6\n#EXTINF:6.4,\na.ts\n", [])
    chk("media sequence not int",
        "#EXTM3U\n#EXT-X-TARGETDURATION:6\n#EXT-X-MEDIA-SEQUENCE:abc\n#EXTINF:5,\na.ts\n",
        ["MEDIA_SEQUENCE_NOT_INT"])
    chk("negative media sequence",
        "#EXTM3U\n#EXT-X-TARGETDURATION:6\n#EXT-X-MEDIA-SEQUENCE:-1\n#EXTINF:5,\na.ts\n",
        ["MEDIA_SEQUENCE_NOT_INT"])
    chk("no segments",
        "#EXTM3U\n#EXT-X-TARGETDURATION:10\n", ["NO_SEGMENTS"])
    chk("VOD without endlist",
        "#EXTM3U\n#EXT-X-TARGETDURATION:10\n#EXT-X-PLAYLIST-TYPE:VOD\n#EXTINF:5,\na.ts\n",
        ["MISSING_ENDLIST"])
    chk("EVENT without endlist ok",
        "#EXTM3U\n#EXT-X-TARGETDURATION:10\n#EXT-X-PLAYLIST-TYPE:EVENT\n#EXTINF:5,\na.ts\n", [])
    chk("garbage",
        "hello\n", ["MISSING_EXTM3U", "MISSING_TARGETDURATION", "NO_SEGMENTS"])
