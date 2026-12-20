# Property-based test for an SDP codec parser (Hypothesis).
# The oracle is built from the spec, not from the parser's code.
from hypothesis import given, strategies as st
from sdp_codecs import parse_sdp_codecs

STATIC = {0: ("PCMU", 8000), 8: ("PCMA", 8000), 9: ("G722", 8000)}
codec = st.tuples(st.sampled_from(["opus", "VP8", "H264", "AV1"]),
                  st.sampled_from([8000, 48000, 90000]),
                  st.none() | st.integers(1, 2))

@st.composite
def sections(draw):
    out, used = [], set()
    for media in draw(st.lists(st.sampled_from(["audio", "video"]), min_size=1, max_size=3)):
        dyn = draw(st.lists(st.integers(96, 127), unique=True, max_size=3))
        stat = draw(st.lists(st.sampled_from(sorted(STATIC)), unique=True, max_size=2))
        maps = {pt: draw(codec) for pt in dyn}   # same pt may differ per section
        out.append((media, draw(st.permutations(dyn + stat)), maps))
    return out

def render(secs, eol):
    lines = ["v=0", "o=- 1 2 IN IP4 127.0.0.1", "s=-", "t=0 0"]
    for media, pts, maps in secs:
        lines.append(f"m={media} 9 UDP/TLS/RTP/SAVPF " + " ".join(map(str, pts)))
        for pt, (name, clock, ch) in maps.items():
            lines.append(f"a=rtpmap:{pt} {name}/{clock}" + (f"/{ch}" if ch else ""))
    return eol.join(lines) + eol

@given(sections(), st.sampled_from(["\r\n", "\n"]))
def test_codecs_follow_their_own_section(secs, eol):
    got = parse_sdp_codecs(render(secs, eol))
    assert [s["media"] for s in got] == [m for m, _, _ in secs]
    for (media, pts, maps), sec in zip(secs, got):
        assert [c["pt"] for c in sec["codecs"]] == list(pts)
        for c in sec["codecs"]:
            name, clock, ch = maps.get(c["pt"], STATIC.get(c["pt"], (None, None)) + (None,))
            assert (c["name"], c["clock"], c["channels"]) == (name, clock, ch)
