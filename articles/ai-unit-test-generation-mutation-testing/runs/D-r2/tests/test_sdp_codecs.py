"""Unit tests for sdp_codecs.parse_sdp_codecs (SDP per RFC 4566 / RTP AV profile per RFC 3551)."""
import pytest
from hypothesis import given, strategies as st

from sdp_codecs import parse_sdp_codecs


def sdp(*lines):
    return "\r\n".join(lines) + "\r\n"


BASIC = sdp(
    "v=0",
    "o=- 0 0 IN IP4 127.0.0.1",
    "s=-",
    "c=IN IP4 127.0.0.1",
    "t=0 0",
    "m=audio 49170 RTP/AVP 0 96",
    "a=rtpmap:96 opus/48000/2",
    "m=video 51372 RTP/AVP 97",
    "a=rtpmap:97 H264/90000",
    "a=fmtp:97 packetization-mode=1",
)


def test_media_sections_in_order_with_ports():
    out = parse_sdp_codecs(BASIC)
    assert [(m["media"], m["port"]) for m in out] == [("audio", 49170), ("video", 51372)]


def test_dynamic_codec_with_channels():
    audio = parse_sdp_codecs(BASIC)[0]
    assert audio["codecs"][1] == {"pt": 96, "name": "opus", "clock": 48000, "channels": 2}


def test_codec_without_channel_field():
    video = parse_sdp_codecs(BASIC)[1]
    assert video["codecs"] == [{"pt": 97, "name": "H264", "clock": 90000, "channels": None}]


def test_codec_order_follows_m_line_format_list():
    text = sdp(
        "m=audio 5000 RTP/AVP 8 0 96",
        "a=rtpmap:96 opus/48000/2",
        "a=rtpmap:0 PCMU/8000",
        "a=rtpmap:8 PCMA/8000",
    )
    assert [c["pt"] for c in parse_sdp_codecs(text)[0]["codecs"]] == [8, 0, 96]


@pytest.mark.parametrize("pt,name", [(0, "PCMU"), (8, "PCMA"), (9, "G722")])
def test_static_payload_types_without_rtpmap(pt, name):
    out = parse_sdp_codecs(sdp(f"m=audio 5000 RTP/AVP {pt}"))
    # RFC 3551: G722 is advertised with an 8000 Hz RTP clock despite 16 kHz sampling.
    assert out[0]["codecs"] == [{"pt": pt, "name": name, "clock": 8000, "channels": None}]


def test_explicit_rtpmap_overrides_static_default():
    out = parse_sdp_codecs(sdp("m=audio 5000 RTP/AVP 0", "a=rtpmap:0 PCMU/16000"))
    assert out[0]["codecs"][0]["clock"] == 16000


def test_lf_only_line_endings():
    assert parse_sdp_codecs(BASIC.replace("\r\n", "\n")) == parse_sdp_codecs(BASIC)


def test_rtpmap_with_trailing_whitespace():
    out = parse_sdp_codecs(sdp("m=audio 5000 RTP/AVP 96", "a=rtpmap:96 opus/48000/2   "))
    assert out[0]["codecs"][0] == {"pt": 96, "name": "opus", "clock": 48000, "channels": 2}


def test_no_media_sections_returns_empty_list():
    assert parse_sdp_codecs(sdp("v=0", "s=-", "t=0 0")) == []


def test_empty_input():
    assert parse_sdp_codecs("") == []


def test_port_zero_rejected_stream_is_still_listed():
    out = parse_sdp_codecs(sdp("m=video 0 RTP/AVP 97", "a=rtpmap:97 VP8/90000"))
    assert out[0]["port"] == 0
    assert out[0]["codecs"][0]["name"] == "VP8"


# ---- Behaviour expected by the RFCs that real-world SDP exercises ----

def test_same_dynamic_pt_in_different_media_sections_is_scoped_per_section():
    # rtpmap attributes are media-level: PT 96 may mean different codecs in audio and video.
    text = sdp(
        "m=audio 5000 RTP/AVP 96",
        "a=rtpmap:96 opus/48000/2",
        "m=video 5002 RTP/AVP 96",
        "a=rtpmap:96 H264/90000",
    )
    audio, video = parse_sdp_codecs(text)
    assert audio["codecs"][0]["name"] == "opus"
    assert video["codecs"][0]["name"] == "H264"


def test_port_with_port_count():
    # RFC 4566 5.14: m=<media> <port>/<number of ports> <proto> <fmt> ...
    out = parse_sdp_codecs(sdp("m=video 49170/2 RTP/AVP 97", "a=rtpmap:97 H264/90000"))
    assert out[0]["port"] == 49170


@pytest.mark.parametrize("pt,name,clock", [(18, "G729", 8000), (26, "JPEG", 90000), (33, "MP2T", 90000)])
def test_other_static_payload_types_without_rtpmap(pt, name, clock):
    out = parse_sdp_codecs(sdp(f"m=video 5000 RTP/AVP {pt}"))
    assert out[0]["codecs"][0]["name"] == name
    assert out[0]["codecs"][0]["clock"] == clock


def test_non_rtp_media_section_does_not_crash():
    # WebRTC data channel: fmt is a token, not a payload type number.
    text = sdp(
        "m=audio 9 UDP/TLS/RTP/SAVPF 111",
        "a=rtpmap:111 opus/48000/2",
        "m=application 9 UDP/DTLS/SCTP webrtc-datachannel",
    )
    out = parse_sdp_codecs(text)
    assert [m["media"] for m in out] == ["audio", "application"]
    assert out[0]["codecs"][0]["name"] == "opus"


# ---- Property-based ----

codec_name = st.text(alphabet=st.characters(whitelist_categories=("Lu", "Ll", "Nd")), min_size=1, max_size=10)


@given(
    entries=st.dictionaries(
        st.integers(96, 127),
        st.tuples(codec_name, st.integers(1, 200000), st.one_of(st.none(), st.integers(1, 8))),
        min_size=1,
        max_size=8,
    ),
    port=st.integers(0, 65535),
)
def test_roundtrip_dynamic_codecs(entries, port):
    lines = ["v=0", f"m=audio {port} RTP/AVP " + " ".join(map(str, entries))]
    for pt, (name, clock, ch) in entries.items():
        lines.append(f"a=rtpmap:{pt} {name}/{clock}" + (f"/{ch}" if ch is not None else ""))
    out = parse_sdp_codecs(sdp(*lines))
    assert len(out) == 1 and out[0]["port"] == port
    assert out[0]["codecs"] == [
        {"pt": pt, "name": n, "clock": c, "channels": ch} for pt, (n, c, ch) in entries.items()
    ]
