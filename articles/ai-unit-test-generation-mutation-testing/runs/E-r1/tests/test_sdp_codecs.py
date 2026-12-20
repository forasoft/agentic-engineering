import pytest
from hypothesis import given, strategies as st

from sdp_codecs import parse_sdp_codecs

CHROME_OFFER = """v=0
o=- 4611731400430051336 2 IN IP4 127.0.0.1
s=-
t=0 0
a=group:BUNDLE 0 1
m=audio 9 UDP/TLS/RTP/SAVPF 111 0 8 9
c=IN IP4 0.0.0.0
a=mid:0
a=rtpmap:111 opus/48000/2
a=fmtp:111 minptime=10;useinbandfec=1
m=video 9 UDP/TLS/RTP/SAVPF 96 97
c=IN IP4 0.0.0.0
a=mid:1
a=rtpmap:96 VP8/90000
a=rtpmap:97 rtx/90000
a=fmtp:97 apt=96
"""


def test_full_offer():
    assert parse_sdp_codecs(CHROME_OFFER) == [
        {"media": "audio", "port": 9, "codecs": [
            {"pt": 111, "name": "opus", "clock": 48000, "channels": 2},
            {"pt": 0, "name": "PCMU", "clock": 8000, "channels": None},
            {"pt": 8, "name": "PCMA", "clock": 8000, "channels": None},
            {"pt": 9, "name": "G722", "clock": 8000, "channels": None},
        ]},
        {"media": "video", "port": 9, "codecs": [
            {"pt": 96, "name": "VP8", "clock": 90000, "channels": None},
            {"pt": 97, "name": "rtx", "clock": 90000, "channels": None},
        ]},
    ]


def test_crlf_line_endings_give_same_result():
    assert parse_sdp_codecs(CHROME_OFFER.replace("\n", "\r\n")) == parse_sdp_codecs(CHROME_OFFER)


def test_codec_order_follows_m_line_not_rtpmap_order():
    sdp = "m=video 5000 RTP/AVP 98 96\na=rtpmap:96 VP8/90000\na=rtpmap:98 H264/90000\n"
    assert [c["pt"] for c in parse_sdp_codecs(sdp)[0]["codecs"]] == [98, 96]


def test_rtpmap_scoped_to_its_media_section():
    # pt 96 means different codecs in audio and video sections.
    sdp = ("m=audio 1 RTP/AVP 96\na=rtpmap:96 opus/48000/2\n"
           "m=video 2 RTP/AVP 96\na=rtpmap:96 H264/90000\n")
    audio, video = parse_sdp_codecs(sdp)
    assert audio["codecs"][0]["name"] == "opus"
    assert video["codecs"][0] == {"pt": 96, "name": "H264", "clock": 90000, "channels": None}


def test_rtpmap_in_earlier_section_does_not_leak():
    sdp = ("m=audio 1 RTP/AVP 0\na=rtpmap:0 FOO/16000\n"
           "m=audio 2 RTP/AVP 0\n")
    first, second = parse_sdp_codecs(sdp)
    assert first["codecs"][0]["name"] == "FOO"  # explicit rtpmap overrides table
    assert second["codecs"][0] == {"pt": 0, "name": "PCMU", "clock": 8000, "channels": None}


def test_session_level_rtpmap_is_ignored():
    sdp = "v=0\na=rtpmap:96 VP8/90000\nm=video 9 RTP/AVP 96\n"
    assert parse_sdp_codecs(sdp)[0]["codecs"][0]["name"] is None


@pytest.mark.parametrize("pt,name", [(0, "PCMU"), (8, "PCMA"), (9, "G722")])
def test_static_payload_types(pt, name):
    sdp = "m=audio 4000 RTP/AVP %d\n" % pt
    assert parse_sdp_codecs(sdp)[0]["codecs"] == [
        {"pt": pt, "name": name, "clock": 8000, "channels": None}]


def test_channels_parsed_as_int():
    sdp = "m=audio 9 RTP/AVP 100\na=rtpmap:100 L16/44100/6\n"
    assert parse_sdp_codecs(sdp)[0]["codecs"][0]["channels"] == 6


def test_port_is_int_and_rejected_section_port_zero():
    sdp = "m=audio 0 RTP/AVP 0\nm=video 50000 RTP/AVP 96\na=rtpmap:96 VP8/90000\n"
    result = parse_sdp_codecs(sdp)
    assert [r["port"] for r in result] == [0, 50000]
    assert all(isinstance(r["port"], int) for r in result)


def test_application_section_without_payload_types():
    sdp = "m=application 9 UDP/DTLS/SCTP webrtc-datachannel\na=sctp-port:5000\n"
    assert parse_sdp_codecs(sdp) == [{"media": "application", "port": 9, "codecs": []}]


def test_empty_sdp_and_no_media():
    assert parse_sdp_codecs("") == []
    assert parse_sdp_codecs("v=0\ns=-\n") == []


@given(st.lists(st.integers(96, 127), min_size=1, max_size=10, unique=True),
       st.sampled_from(["\n", "\r\n"]))
def test_property_dynamic_pts_roundtrip(pts, eol):
    lines = ["m=video 9 RTP/AVP " + " ".join(map(str, pts))]
    lines += ["a=rtpmap:%d C%d/90000" % (pt, pt) for pt in reversed(pts)]
    codecs = parse_sdp_codecs(eol.join(lines) + eol)[0]["codecs"]
    assert [c["pt"] for c in codecs] == pts
    assert all(c["name"] == "C%d" % c["pt"] and c["clock"] == 90000 for c in codecs)
