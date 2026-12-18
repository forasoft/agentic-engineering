import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from _common import main, eq, close
import re

R = [
    {"bandwidth": 5000000, "width": 1920, "height": 1080, "codecs": "avc1.640028,mp4a.40.2", "uri": "1080p/index.m3u8"},
    {"bandwidth": 800000, "width": 640, "height": 360, "codecs": "avc1.4d401e,mp4a.40.2", "uri": "360p/index.m3u8"},
    {"bandwidth": 2500000, "width": 1280, "height": 720, "codecs": "avc1.4d401f,mp4a.40.2", "uri": "720p/index.m3u8"},
]


def parse_attrs(s):
    out = {}
    for m in re.finditer(r'([A-Z0-9-]+)=("[^"]*"|[^,]*)', s):
        out[m.group(1)] = m.group(2)
    return out


def cases(f):
    text = f(list(R))
    assert isinstance(text, str), "must return a string"
    assert text.endswith("\n"), "playlist must end with a newline"
    lines = [l for l in text.split("\n") if l.strip()]
    eq(lines[0], "#EXTM3U", "first line")
    variants = []
    for i, l in enumerate(lines):
        if l.startswith("#EXT-X-STREAM-INF:"):
            a = parse_attrs(l.split(":", 1)[1])
            assert i + 1 < len(lines) and not lines[i + 1].startswith("#"), "URI must follow STREAM-INF"
            variants.append((a, lines[i + 1].strip()))
    eq(len(variants), 3, "number of variants")
    want = sorted(R, key=lambda r: r["bandwidth"])
    for (a, uri), r in zip(variants, want):
        eq(int(a.get("BANDWIDTH", "-1")), r["bandwidth"], "BANDWIDTH order/value")
        eq(a.get("RESOLUTION"), "%dx%d" % (r["width"], r["height"]), "RESOLUTION")
        eq(a.get("CODECS"), '"%s"' % r["codecs"], "CODECS must be a quoted string")
        eq(uri, r["uri"], "URI")


main("build_master_playlist", cases)
