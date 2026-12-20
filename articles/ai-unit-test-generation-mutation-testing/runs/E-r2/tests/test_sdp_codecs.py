import pytest
from hypothesis import given, strategies as st

from sdp_codecs import parse_sdp_codecs

WEBRTC_SDP = """v=0
o=- 4611731400430051336 2 IN IP4 127.0.0.1
s=-
t=0 0
a=group:BUNDLE 0 1 2
m=audio 9 UDP/TLS/RTP/SAVPF 111 0 8 9
c=IN IP4 0.0.0.0
a=mid:0
a=rtpmap:111 opus/48000/2
a=fmtp:111 minptime=10;useinbandfec=1
m=video 9 UDP/TLS/RTP/SAVPF 96 97 98
c=IN IP4 0.0.0.0
a=mid:1
a=rtpmap:96 VP8/90000
a=rtcp-fb:96 nack
a=rtpmap:97 rtx/90000
a=fmtp:97 apt=96
a=rtpmap:98 H264/90000
m=application 9 UDP/DTLS/SCTP webrtc-datachannel
a=mid:2
"""


def codec(pt, name, clock, channels=None):
    return {"pt": pt, "name": name, "clock": clock, "channels": channels}


def test_full_webrtc_offer():
    result = parse_sdp_codecs(WEBRTC_SDP)
    assert result == [
        {"media": "audio", "port": 9, "codecs": [
            codec(111, "opus", 48000, 2),
            codec(0, "PCMU", 8000),
            codec(8, "PCMA", 8000),
            codec(9, "G722", 8000),
        ]},
        {"media": "video", "port": 9, "codecs": [
            codec(96, "VP8", 90000),
            codec(97, "rtx", 90000),
            codec(98, "H264", 90000),
        ]},
        {"media": "application", "port": 9, "codecs": []},
    ]


def test_crlf_line_endings_give_same_result():
    assert parse_sdp_codecs(WEBRTC_SDP.replace("\n", "\r\n")) == parse_sdp_codecs(WEBRTC_SDP)


def test_codec_order_follows_m_line_not_rtpmap_order():
    sdp = "v=0\nm=audio 5004 RTP/AVP 102 101\na=rtpmap:101 telephone-event/8000\na=rtpmap:102 opus/48000/2\n"
    [section] = parse_sdp_codecs(sdp)
    assert [c["pt"] for c in section["codecs"]] == [102, 101]


def test_rtpmap_belongs_to_its_own_section():
    # PT 96 means different codecs in audio and video sections.
    sdp = ("v=0\nm=audio 1000 RTP/AVP 96\na=rtpmap:96 opus/48000/2\n"
           "m=video 2000 RTP/AVP 96\na=rtpmap:96 VP9/90000\n")
    audio, video = parse_sdp_codecs(sdp)
    assert audio["codecs"] == [codec(96, "opus", 48000, 2)]
    assert video["codecs"] == [codec(96, "VP9", 90000)]
    assert (audio["port"], video["port"]) == (1000, 2000)


def test_rtpmap_before_first_m_line_is_ignored():
    sdp = "v=0\na=rtpmap:96 bogus/1\nm=video 9 RTP/AVP 96\na=rtpmap:96 VP8/90000\n"
    assert parse_sdp_codecs(sdp)[0]["codecs"] == [codec(96, "VP8", 90000)]


def test_rtpmap_in_later_section_does_not_leak_backwards():
    sdp = "v=0\nm=audio 9 RTP/AVP 0\nm=video 9 RTP/AVP 0\na=rtpmap:0 X/1\n"
    audio, video = parse_sdp_codecs(sdp)
    assert audio["codecs"] == [codec(0, "PCMU", 8000)]
    assert video["codecs"] == [codec(0, "X", 1)]


@pytest.mark.parametrize("pt,name", [(0, "PCMU"), (8, "PCMA"), (9, "G722")])
def test_static_payload_types_without_rtpmap(pt, name):
    [section] = parse_sdp_codecs(f"v=0\nm=audio 9 RTP/AVP {pt}\n")
    assert section["codecs"] == [codec(pt, name, 8000, None)]


def test_explicit_rtpmap_overrides_static_table():
    [section] = parse_sdp_codecs("v=0\nm=audio 9 RTP/AVP 0\na=rtpmap:0 PCMU/8000/1\n")
    assert section["codecs"] == [codec(0, "PCMU", 8000, 1)]


def test_channels_none_when_absent_and_int_when_present():
    sdp = "v=0\nm=audio 9 RTP/AVP 100 101\na=rtpmap:100 L16/16000\na=rtpmap:101 L16/16000/6\n"
    codecs = parse_sdp_codecs(sdp)[0]["codecs"]
    assert codecs[0]["channels"] is None
    assert codecs[1]["channels"] == 6
    assert all(isinstance(c["pt"], int) and isinstance(c["clock"], int) for c in codecs)


def test_port_is_int_and_handles_port_count():
    [section] = parse_sdp_codecs("v=0\nm=video 49170/2 RTP/AVP 31\n")
    assert section["port"] == 49170
    assert isinstance(section["port"], int)


def test_no_media_sections():
    assert parse_sdp_codecs("v=0\ns=-\n") == []
    assert parse_sdp_codecs("") == []


def test_dynamic_pt_without_rtpmap_is_skipped():
    [section] = parse_sdp_codecs("v=0\nm=video 9 RTP/AVP 96 97\na=rtpmap:96 VP8/90000\n")
    assert [c["pt"] for c in section["codecs"]] == [96]


@given(st.lists(st.tuples(st.integers(96, 127), st.sampled_from(["opus", "VP8", "H264", "AV1"]),
                          st.sampled_from([8000, 48000, 90000]), st.one_of(st.none(), st.integers(1, 8))),
                unique_by=lambda x: x[0], min_size=1, max_size=10),
       st.booleans())
def test_roundtrip_generated_section(entries, crlf):
    pts = " ".join(str(e[0]) for e in entries)
    lines = ["v=0", f"m=audio 9 UDP/TLS/RTP/SAVPF {pts}"]
    for pt, name, clock, ch in reversed(entries):
        lines.append(f"a=rtpmap:{pt} {name}/{clock}" + (f"/{ch}" if ch is not None else ""))
    sdp = ("\r\n" if crlf else "\n").join(lines) + "\n"
    [section] = parse_sdp_codecs(sdp)
    assert section["codecs"] == [codec(pt, name, clock, ch) for pt, name, clock, ch in entries]
