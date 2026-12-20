"""Tests for sdp_codecs.parse_sdp_codecs (spec/sdp_codecs.md)."""
import pytest
from hypothesis import given, strategies as st

from sdp_codecs import parse_sdp_codecs

BROWSER_OFFER = "\n".join([
    "v=0",
    "o=- 4611731400430051336 2 IN IP4 127.0.0.1",
    "s=-",
    "t=0 0",
    "a=group:BUNDLE 0 1",
    "m=audio 9 UDP/TLS/RTP/SAVPF 111 9 0 8",
    "c=IN IP4 0.0.0.0",
    "a=mid:0",
    "a=rtpmap:111 opus/48000/2",
    "a=fmtp:111 minptime=10;useinbandfec=1",
    "m=video 9 UDP/TLS/RTP/SAVPF 96 97 98",
    "c=IN IP4 0.0.0.0",
    "a=mid:1",
    "a=rtpmap:96 VP8/90000",
    "a=rtpmap:97 rtx/90000",
    "a=fmtp:97 apt=96",
    "a=rtpmap:98 H264/90000",
    "",
])


def codec(pt, name, clock, channels=None):
    return {"pt": pt, "name": name, "clock": clock, "channels": channels}


def test_full_browser_offer():
    assert parse_sdp_codecs(BROWSER_OFFER) == [
        {"media": "audio", "port": 9, "codecs": [
            codec(111, "opus", 48000, 2),
            codec(9, "G722", 8000),
            codec(0, "PCMU", 8000),
            codec(8, "PCMA", 8000),
        ]},
        {"media": "video", "port": 9, "codecs": [
            codec(96, "VP8", 90000),
            codec(97, "rtx", 90000),
            codec(98, "H264", 90000),
        ]},
    ]


def test_crlf_line_endings_give_same_result():
    assert parse_sdp_codecs(BROWSER_OFFER.replace("\n", "\r\n")) == parse_sdp_codecs(BROWSER_OFFER)


def test_crlf_does_not_leak_into_values():
    sdp = "v=0\r\nm=audio 5004 RTP/AVP 111\r\na=rtpmap:111 opus/48000/2\r\n"
    [m] = parse_sdp_codecs(sdp)
    assert m["codecs"] == [codec(111, "opus", 48000, 2)]
    assert m["port"] == 5004


def test_channels_none_when_absent_and_int_when_present():
    sdp = "m=audio 1 RTP/AVP 100 101\na=rtpmap:100 L16/44100/2\na=rtpmap:101 telephone-event/8000\n"
    [m] = parse_sdp_codecs(sdp)
    assert m["codecs"][0]["channels"] == 2
    assert isinstance(m["codecs"][0]["channels"], int)
    assert m["codecs"][1]["channels"] is None


def test_codec_order_follows_m_line_not_rtpmap_order():
    sdp = "m=video 9 RTP/AVP 98 96\na=rtpmap:96 VP8/90000\na=rtpmap:98 H264/90000\n"
    [m] = parse_sdp_codecs(sdp)
    assert [c["pt"] for c in m["codecs"]] == [98, 96]


@pytest.mark.parametrize("pt,name", [(0, "PCMU"), (8, "PCMA"), (9, "G722")])
def test_static_payload_types_without_rtpmap(pt, name):
    [m] = parse_sdp_codecs(f"m=audio 9 RTP/AVP {pt}\n")
    assert m["codecs"] == [codec(pt, name, 8000, None)]


def test_explicit_rtpmap_overrides_static_table():
    [m] = parse_sdp_codecs("m=audio 9 RTP/AVP 0\na=rtpmap:0 PCMU/8000/1\n")
    assert m["codecs"] == [codec(0, "PCMU", 8000, 1)]


def test_rtpmap_belongs_to_its_own_media_section():
    # Same dynamic PT reused with a different meaning in two sections.
    sdp = "\n".join([
        "v=0",
        "m=audio 9 RTP/AVP 96",
        "a=rtpmap:96 opus/48000/2",
        "m=video 9 RTP/AVP 96",
        "a=rtpmap:96 VP8/90000",
    ])
    audio, video = parse_sdp_codecs(sdp)
    assert audio["codecs"] == [codec(96, "opus", 48000, 2)]
    assert video["codecs"] == [codec(96, "VP8", 90000)]


def test_static_pt_in_one_section_not_overridden_by_rtpmap_in_other():
    sdp = "m=audio 9 RTP/AVP 0\nm=video 9 RTP/AVP 0\na=rtpmap:0 FOO/90000\n"
    audio, video = parse_sdp_codecs(sdp)
    assert audio["codecs"] == [codec(0, "PCMU", 8000)]
    assert video["codecs"] == [codec(0, "FOO", 90000)]


def test_session_level_lines_before_first_m_line_ignored():
    sdp = "v=0\ns=-\nt=0 0\nm=audio 4000 RTP/AVP 8\n"
    assert parse_sdp_codecs(sdp) == [{"media": "audio", "port": 4000, "codecs": [codec(8, "PCMA", 8000)]}]


def test_no_m_lines_returns_empty_list():
    assert parse_sdp_codecs("v=0\ns=-\nt=0 0\n") == []


def test_port_zero_rejected_section_still_reported():
    sdp = "m=audio 9 RTP/AVP 0\nm=video 0 RTP/AVP 96\na=rtpmap:96 VP8/90000\n"
    out = parse_sdp_codecs(sdp)
    assert [(m["media"], m["port"]) for m in out] == [("audio", 9), ("video", 0)]


def test_three_sections_order_preserved():
    sdp = "m=audio 1 RTP/AVP 0\nm=video 2 RTP/AVP 8\nm=audio 3 RTP/AVP 9\n"
    assert [(m["media"], m["port"]) for m in parse_sdp_codecs(sdp)] == [("audio", 1), ("video", 2), ("audio", 3)]


def test_result_types():
    [a, v] = parse_sdp_codecs(BROWSER_OFFER)[:2]
    for m in (a, v):
        assert isinstance(m["port"], int)
        for c in m["codecs"]:
            assert isinstance(c["pt"], int) and isinstance(c["clock"], int)
            assert isinstance(c["name"], str)


# --- property-based ---------------------------------------------------------

names = st.text(alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-", min_size=1, max_size=12)
rtpmap_entry = st.tuples(names, st.integers(1, 200000), st.one_of(st.none(), st.integers(1, 8)))


@st.composite
def sections(draw):
    n = draw(st.integers(1, 4))
    out = []
    for _ in range(n):
        pts = draw(st.lists(st.integers(96, 127), min_size=1, max_size=6, unique=True))
        maps = {pt: draw(rtpmap_entry) for pt in pts}
        media = draw(st.sampled_from(["audio", "video", "application"]))
        port = draw(st.integers(0, 65535))
        out.append((media, port, pts, maps))
    return out


def render(secs, eol):
    lines = ["v=0", "s=-", "t=0 0"]
    for media, port, pts, maps in secs:
        lines.append(f"m={media} {port} UDP/TLS/RTP/SAVPF " + " ".join(map(str, pts)))
        for pt in reversed(pts):
            name, clock, ch = maps[pt]
            lines.append(f"a=rtpmap:{pt} {name}/{clock}" + (f"/{ch}" if ch is not None else ""))
    return eol.join(lines) + eol


@given(sections(), st.sampled_from(["\n", "\r\n"]))
def test_roundtrip_generated_sdp(secs, eol):
    expected = [
        {"media": media, "port": port,
         "codecs": [codec(pt, *maps[pt]) for pt in pts]}
        for media, port, pts, maps in secs
    ]
    assert parse_sdp_codecs(render(secs, eol)) == expected
