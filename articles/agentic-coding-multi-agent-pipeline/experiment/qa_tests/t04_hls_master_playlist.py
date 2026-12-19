import re


def _attrs(line):
    assert line.startswith("#EXT-X-STREAM-INF:"), "bad tag line: %r" % line
    s = line[len("#EXT-X-STREAM-INF:"):]
    out = {}
    for m in re.finditer(r'([A-Z0-9-]+)=("[^"]*"|[^,]*)', s):
        assert m.group(1) not in out, "duplicate attribute " + m.group(1)
        out[m.group(1)] = m.group(2)
    return out


def _parse(text, label):
    assert isinstance(text, str), label + ": not a str"
    assert text.endswith("\n"), label + ": must end with newline"
    assert "\r" not in text, label + ": CR found"
    lines = text[:-1].split("\n")
    assert lines[0] == "#EXTM3U", label + ": first line must be #EXTM3U"
    body = lines[1:]
    assert len(body) % 2 == 0, label + ": tag/URI lines must pair up"
    res = []
    for i in range(0, len(body), 2):
        a = _attrs(body[i])
        uri = body[i + 1]
        assert uri and not uri.startswith("#"), label + ": URI must follow tag"
        res.append((a, uri))
    return res


def _R(bw, w, h, c, u):
    return {"bandwidth": bw, "width": w, "height": h, "codecs": c, "uri": u}


def _check(f, rends, expected, label):
    """expected: list of (bw, w, h, codecs, uri) in required order."""
    text = f([dict(r) for r in rends])
    got = _parse(text, label)
    assert len(got) == len(expected), label + ": expected %d renditions, got %d" % (len(expected), len(got))
    for i, ((a, uri), (bw, w, h, c, u)) in enumerate(zip(got, expected)):
        assert a.get("BANDWIDTH") == str(bw), "%s: #%d BANDWIDTH %r != %s" % (label, i, a.get("BANDWIDTH"), bw)
        assert a.get("RESOLUTION") == "%dx%d" % (w, h), "%s: #%d RESOLUTION %r" % (label, i, a.get("RESOLUTION"))
        assert a.get("CODECS") == '"%s"' % c, "%s: #%d CODECS %r" % (label, i, a.get("CODECS"))
        assert uri == u, "%s: #%d URI %r != %r" % (label, i, uri, u)


def run(f):
    lo = _R(800000, 640, 360, "avc1.4d401e,mp4a.40.2", "low/index.m3u8")
    mid = _R(1400000, 1280, 720, "avc1.64001f,mp4a.40.2", "mid/index.m3u8")
    hi = _R(5000000, 1920, 1080, "avc1.640028,mp4a.40.2", "high/index.m3u8")
    e = lambda r: (r["bandwidth"], r["width"], r["height"], r["codecs"], r["uri"])

    # 1 exact text for a single rendition (attribute order flexible)
    t = f([dict(lo)])
    assert t.startswith("#EXTM3U\n#EXT-X-STREAM-INF:"), "single: header"
    assert t.endswith("\nlow/index.m3u8\n"), "single: URI line / trailing newline"
    assert t.count("\n") == 3, "single: expected exactly 3 lines"
    _check(f, [lo], [e(lo)], "single")

    # 2 already ascending
    _check(f, [lo, mid, hi], [e(lo), e(mid), e(hi)], "ascending")

    # 3 descending input gets reversed
    _check(f, [hi, mid, lo], [e(lo), e(mid), e(hi)], "descending")

    # 4 shuffled input
    _check(f, [mid, hi, lo], [e(lo), e(mid), e(hi)], "shuffled")

    # 5 empty list -> just header
    assert f([]) == "#EXTM3U\n", "empty: expected '#EXTM3U\\n', got %r" % (f([]),)

    # 6 numeric (not string) sort: 900000 < 1000000 < 10000000
    a = _R(10000000, 3840, 2160, "hvc1.1.6.L150.90", "uhd.m3u8")
    b = _R(900000, 426, 240, "avc1.42c00d", "a.m3u8")
    c = _R(1000000, 640, 360, "avc1.42c01e", "b.m3u8")
    _check(f, [a, c, b], [e(b), e(c), e(a)], "numeric sort")

    # 7 codecs with comma stays inside one quoted string; URI with path/query kept verbatim
    q = _R(2500000, 854, 480, "avc1.4d401f,mp4a.40.2", "https://cdn.example.com/v/480p.m3u8?token=a&b=1")
    _check(f, [q], [e(q)], "quoted codecs/uri")
    assert 'CODECS="avc1.4d401f,mp4a.40.2"' in f([dict(q)]), "codecs must be quoted verbatim"

    # 8 equal bandwidths: both kept, adjacent pairs intact, order between them free
    x = _R(1000000, 640, 360, "avc1.42c01e", "x.m3u8")
    y = _R(1000000, 1280, 720, "avc1.64001f", "y.m3u8")
    z = _R(500000, 320, 180, "avc1.42c00c", "z.m3u8")
    got = _parse(f([x, y, z]), "ties")
    assert [u for _, u in got][0] == "z.m3u8", "ties: lowest first"
    assert sorted(u for _, u in got[1:]) == ["x.m3u8", "y.m3u8"], "ties: both kept"
    for a_, u in got:
        want = {"x.m3u8": "640x360", "y.m3u8": "1280x720", "z.m3u8": "320x180"}[u]
        assert a_["RESOLUTION"] == want, "ties: tag/URI mismatch for " + u

    # 9 input list must not be mutated / still correct on repeat call
    inp = [dict(hi), dict(lo), dict(mid)]
    snap = [dict(r) for r in inp]
    f(inp)
    assert inp == snap, "input list or dicts were mutated"
    assert f(inp) == f(snap), "not deterministic"

    # 10 large bandwidth > 32-bit, portrait resolution (W x H order)
    big = _R(12345678901, 1080, 1920, "hvc1.2.4.L153.B0", "p.m3u8")
    _check(f, [lo, big], [e(lo), e(big)], "large/portrait")
