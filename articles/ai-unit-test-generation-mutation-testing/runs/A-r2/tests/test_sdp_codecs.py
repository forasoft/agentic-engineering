"""Tests for sdp_codecs.parse_sdp_codecs (see spec/sdp_codecs.md)."""
import os
import sys

import pytest
from hypothesis import given, strategies as st

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sdp_codecs import parse_sdp_codecs  # noqa: E402


def sdp(*lines, eol="\r\n"):
    return eol.join(lines) + eol


SESSION = (
    "v=0",
    "o=- 4611731400430051336 2 IN IP4 127.0.0.1",
    "s=-",
    "t=0 0",
    "a=group:BUNDLE 0 1",
)

BROWSER_OFFER = sdp(
    *SESSION,
    "m=audio 9 UDP/TLS/RTP/SAVPF 111 103 0 8 9",
    "c=IN IP4 0.0.0.0",
    "a=mid:0",
    "a=rtpmap:111 opus/48000/2",
    "a=fmtp:111 minptime=10;useinbandfec=1",
    "a=rtpmap:103 ISAC/16000",
    "a=rtpmap:0 PCMU/8000",
    "a=rtpmap:8 PCMA/8000",
    "a=rtpmap:9 G722/8000",
    "m=video 9 UDP/TLS/RTP/SAVPF 96 97 102",
    "c=IN IP4 0.0.0.0",
    "a=mid:1",
    "a=rtpmap:96 VP8/90000",
    "a=rtcp-fb:96 nack",
    "a=rtpmap:97 rtx/90000",
    "a=fmtp:97 apt=96",
    "a=rtpmap:102 H264/90000",
    "a=fmtp:102 level-asymmetry-allowed=1;packetization-mode=1;profile-level-id=42001f",
)


def codec(pt, name, clock, channels=None):
    return {"pt": pt, "name": name, "clock": clock, "channels": channels}


# --- full browser offer -------------------------------------------------------

def test_browser_offer():
    assert parse_sdp_codecs(BROWSER_OFFER) == [
        {
            "media": "audio",
            "port": 9,
            "codecs": [
                codec(111, "opus", 48000, 2),
                codec(103, "ISAC", 16000),
                codec(0, "PCMU", 8000),
                codec(8, "PCMA", 8000),
                codec(9, "G722", 8000),
            ],
        },
        {
            "media": "video",
            "port": 9,
            "codecs": [
                codec(96, "VP8", 90000),
                codec(97, "rtx", 90000),
                codec(102, "H264", 90000),
            ],
        },
    ]


def test_lf_line_endings_same_result():
    assert parse_sdp_codecs(BROWSER_OFFER.replace("\r\n", "\n")) == parse_sdp_codecs(BROWSER_OFFER)


def test_mixed_line_endings():
    text = "v=0\r\nm=audio 5004 RTP/AVP 111\na=rtpmap:111 opus/48000/2\r\n"
    assert parse_sdp_codecs(text) == [
        {"media": "audio", "port": 5004, "codecs": [codec(111, "opus", 48000, 2)]}
    ]


def test_types_of_fields():
    for section in parse_sdp_codecs(BROWSER_OFFER):
        assert isinstance(section["media"], str)
        assert isinstance(section["port"], int)
        for c in section["codecs"]:
            assert isinstance(c["pt"], int)
            assert isinstance(c["name"], str)
            assert isinstance(c["clock"], int)
            assert c["channels"] is None or isinstance(c["channels"], int)


# --- ordering -----------------------------------------------------------------

def test_codecs_follow_m_line_order_not_rtpmap_order():
    text = sdp(
        *SESSION,
        "m=video 9 UDP/TLS/RTP/SAVPF 102 96",
        "a=rtpmap:96 VP8/90000",
        "a=rtpmap:102 H264/90000",
    )
    assert [c["pt"] for c in parse_sdp_codecs(text)[0]["codecs"]] == [102, 96]


def test_sections_returned_in_order():
    text = sdp(
        *SESSION,
        "m=video 9 UDP/TLS/RTP/SAVPF 96",
        "a=rtpmap:96 VP8/90000",
        "m=audio 9 UDP/TLS/RTP/SAVPF 111",
        "a=rtpmap:111 opus/48000/2",
        "m=audio 9 UDP/TLS/RTP/SAVPF 0",
    )
    assert [s["media"] for s in parse_sdp_codecs(text)] == ["video", "audio", "audio"]


# --- channels -------------------------------------------------------------------

def test_channels_none_when_absent():
    text = sdp(*SESSION, "m=audio 9 RTP/AVP 103", "a=rtpmap:103 ISAC/16000")
    assert parse_sdp_codecs(text)[0]["codecs"][0]["channels"] is None


@pytest.mark.parametrize("ch", [1, 2, 6])
def test_channels_parsed(ch):
    text = sdp(*SESSION, "m=audio 9 RTP/AVP 111", f"a=rtpmap:111 opus/48000/{ch}")
    assert parse_sdp_codecs(text)[0]["codecs"][0]["channels"] == ch


# --- static payload types -------------------------------------------------------

@pytest.mark.parametrize(
    "pt, name",
    [(0, "PCMU"), (8, "PCMA"), (9, "G722")],
)
def test_static_payload_without_rtpmap(pt, name):
    text = sdp(*SESSION, f"m=audio 9 RTP/AVP {pt}")
    assert parse_sdp_codecs(text) == [
        {"media": "audio", "port": 9, "codecs": [codec(pt, name, 8000)]}
    ]


def test_static_payloads_mixed_with_dynamic():
    text = sdp(*SESSION, "m=audio 9 RTP/AVP 111 0 8 9", "a=rtpmap:111 opus/48000/2")
    assert parse_sdp_codecs(text)[0]["codecs"] == [
        codec(111, "opus", 48000, 2),
        codec(0, "PCMU", 8000),
        codec(8, "PCMA", 8000),
        codec(9, "G722", 8000),
    ]


def test_explicit_rtpmap_for_static_payload_is_used():
    # G.722's RTP clock rate is 8000 by convention, but an explicit rtpmap wins
    text = sdp(*SESSION, "m=audio 9 RTP/AVP 9", "a=rtpmap:9 G722/16000")
    assert parse_sdp_codecs(text)[0]["codecs"] == [codec(9, "G722", 16000)]


# --- rtpmap scoping per media section ---------------------------------------------

def test_same_payload_type_in_different_sections():
    text = sdp(
        *SESSION,
        "m=audio 9 UDP/TLS/RTP/SAVPF 96",
        "a=rtpmap:96 opus/48000/2",
        "m=video 9 UDP/TLS/RTP/SAVPF 96",
        "a=rtpmap:96 VP8/90000",
    )
    audio, video = parse_sdp_codecs(text)
    assert audio["codecs"] == [codec(96, "opus", 48000, 2)]
    assert video["codecs"] == [codec(96, "VP8", 90000)]


def test_rtpmap_from_other_section_does_not_override_static():
    # a=rtpmap:0 in the video section must not affect PT 0 in the audio section
    text = sdp(
        *SESSION,
        "m=audio 9 RTP/AVP 0",
        "m=video 9 RTP/AVP 0",
        "a=rtpmap:0 FAKE/90000",
    )
    audio, video = parse_sdp_codecs(text)
    assert audio["codecs"] == [codec(0, "PCMU", 8000)]
    assert video["codecs"] == [codec(0, "FAKE", 90000)]


def test_rtpmap_in_earlier_section_not_applied_to_later_static_pt():
    text = sdp(
        *SESSION,
        "m=video 9 RTP/AVP 8",
        "a=rtpmap:8 FAKE/90000",
        "m=audio 9 RTP/AVP 8",
    )
    assert parse_sdp_codecs(text)[1]["codecs"] == [codec(8, "PCMA", 8000)]


# --- misc -----------------------------------------------------------------------

def test_no_media_sections():
    assert parse_sdp_codecs(sdp(*SESSION)) == []


def test_empty_string():
    assert parse_sdp_codecs("") == []


def test_port_values():
    text = sdp(*SESSION, "m=audio 0 RTP/AVP 0", "m=video 50000 RTP/AVP 96", "a=rtpmap:96 VP8/90000")
    assert [s["port"] for s in parse_sdp_codecs(text)] == [0, 50000]


# --- properties -------------------------------------------------------------------

NAMES = ["opus", "VP8", "VP9", "H264", "AV1", "rtx", "red", "ulpfec", "telephone-event", "ISAC"]
CLOCKS = [8000, 16000, 32000, 48000, 90000]


@st.composite
def media_section(draw):
    media = draw(st.sampled_from(["audio", "video"]))
    port = draw(st.integers(min_value=0, max_value=65535))
    pts = draw(st.lists(st.integers(min_value=96, max_value=127), min_size=1, max_size=8, unique=True))
    codecs = [
        codec(
            pt,
            draw(st.sampled_from(NAMES)),
            draw(st.sampled_from(CLOCKS)),
            draw(st.one_of(st.none(), st.integers(min_value=1, max_value=8))),
        )
        for pt in pts
    ]
    rtpmap_order = draw(st.permutations(codecs))
    lines = [f"m={media} {port} UDP/TLS/RTP/SAVPF {' '.join(str(p) for p in pts)}", "c=IN IP4 0.0.0.0"]
    for c in rtpmap_order:
        enc = f"{c['name']}/{c['clock']}" + (f"/{c['channels']}" if c["channels"] is not None else "")
        lines.append(f"a=rtpmap:{c['pt']} {enc}")
    return {"media": media, "port": port, "codecs": codecs}, lines


@given(st.lists(media_section(), max_size=5), st.sampled_from(["\r\n", "\n"]))
def test_property_roundtrip(sections, eol):
    lines = list(SESSION)
    for _, sec_lines in sections:
        lines.extend(sec_lines)
    expected = [s for s, _ in sections]
    assert parse_sdp_codecs(sdp(*lines, eol=eol)) == expected
