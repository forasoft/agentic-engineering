"""Tests for sdp_codecs.parse_sdp_codecs: list media sections and their codecs from an SDP."""
import pytest
from hypothesis import given, strategies as st

from sdp_codecs import parse_sdp_codecs

BASE = [
    "v=0",
    "o=- 4242 1 IN IP4 192.0.2.10",
    "s=Camera",
    "c=IN IP4 192.0.2.10",
    "t=0 0",
]


def sdp(*lines):
    return "\r\n".join(BASE + list(lines)) + "\r\n"


def codec(pt, name, clock, channels=None):
    return {"pt": pt, "name": name, "clock": clock, "channels": channels}


def test_typical_camera_sdp():
    text = sdp(
        "m=video 5000 RTP/AVP 96",
        "a=rtpmap:96 H264/90000",
        "a=fmtp:96 packetization-mode=1;profile-level-id=42e01f",
        "m=audio 5002 RTP/AVP 97 0",
        "a=rtpmap:97 opus/48000/2",
    )
    assert parse_sdp_codecs(text) == [
        {"media": "video", "port": 5000, "codecs": [codec(96, "H264", 90000)]},
        {"media": "audio", "port": 5002, "codecs": [codec(97, "opus", 48000, 2), codec(0, "PCMU", 8000)]},
    ]


def test_no_media_sections():
    assert parse_sdp_codecs(sdp()) == []


def test_empty_string():
    assert parse_sdp_codecs("") == []


def test_codec_order_follows_m_line_not_rtpmap_order():
    text = sdp("m=audio 4000 RTP/AVP 8 97 96",
               "a=rtpmap:96 opus/48000/2", "a=rtpmap:97 telephone-event/8000")
    assert [c["pt"] for c in parse_sdp_codecs(text)[0]["codecs"]] == [8, 97, 96]


@pytest.mark.parametrize("pt,name", [(0, "PCMU"), (8, "PCMA"), (9, "G722")])
def test_static_payload_types_without_rtpmap(pt, name):
    out = parse_sdp_codecs(sdp(f"m=audio 4000 RTP/AVP {pt}"))
    assert out[0]["codecs"] == [codec(pt, name, 8000)]


def test_explicit_rtpmap_overrides_static_default():
    out = parse_sdp_codecs(sdp("m=audio 4000 RTP/AVP 0", "a=rtpmap:0 PCMU/8000/1"))
    assert out[0]["codecs"] == [codec(0, "PCMU", 8000, 1)]


def test_lf_only_line_endings():
    text = "\n".join(BASE + ["m=video 6000 RTP/AVP 96", "a=rtpmap:96 H265/90000"])
    assert parse_sdp_codecs(text)[0]["codecs"] == [codec(96, "H265", 90000)]


def test_port_zero_rejected_stream_still_listed():
    out = parse_sdp_codecs(sdp("m=video 0 RTP/AVP 96", "a=rtpmap:96 H264/90000"))
    assert out == [{"media": "video", "port": 0, "codecs": [codec(96, "H264", 90000)]}]


def test_rtpmap_with_extra_whitespace():
    out = parse_sdp_codecs(sdp("m=video 5000 RTP/AVP 96", "a=rtpmap:96   H264/90000  "))
    assert out[0]["codecs"] == [codec(96, "H264", 90000)]


# rtpmap is a media-level attribute (RFC 4566 §6): the same dynamic payload type may
# mean different codecs in different m= sections.
def test_dynamic_pt_is_scoped_to_its_media_section():
    text = sdp(
        "m=audio 5002 RTP/AVP 96",
        "a=rtpmap:96 opus/48000/2",
        "m=video 5000 RTP/AVP 96",
        "a=rtpmap:96 H264/90000",
    )
    out = parse_sdp_codecs(text)
    assert out[0]["codecs"] == [codec(96, "opus", 48000, 2)]
    assert out[1]["codecs"] == [codec(96, "H264", 90000)]


# Other static audio payload types from RFC 3551 Table 4 should not crash the parser.
@pytest.mark.parametrize("pt,name", [(3, "GSM"), (18, "G729")])
def test_other_static_payload_types(pt, name):
    out = parse_sdp_codecs(sdp(f"m=audio 4000 RTP/AVP {pt}"))
    assert out[0]["codecs"] == [codec(pt, name, 8000)]


@given(st.lists(
    st.tuples(st.sampled_from(["audio", "video"]),
              st.integers(min_value=0, max_value=65535),
              st.lists(st.integers(min_value=96, max_value=127), min_size=1, max_size=5, unique=True),
              st.sampled_from(["H264", "H265", "opus", "VP8"]),
              st.sampled_from([8000, 48000, 90000])),
    max_size=4))
def test_roundtrip_generated_sdp(sections):
    lines = []
    for media, port, pts, name, clock in sections:
        lines.append(f"m={media} {port} RTP/AVP {' '.join(map(str, pts))}")
        lines += [f"a=rtpmap:{pt} {name}/{clock}" for pt in pts]
    out = parse_sdp_codecs(sdp(*lines))
    assert len(out) == len(sections)
    for got, (media, port, pts, name, clock) in zip(out, sections):
        assert got["media"] == media and got["port"] == port
        assert got["codecs"] == [codec(pt, name, clock) for pt in pts]
