"""Tests for sdp_codecs.parse_sdp_codecs: extract media sections and codecs from SDP."""
import pytest
from hypothesis import given, strategies as st

from sdp_codecs import parse_sdp_codecs

CAMERA_SDP = """v=0
o=- 1 1 IN IP4 192.168.1.10
s=Session
c=IN IP4 0.0.0.0
t=0 0
m=video 0 RTP/AVP 96
a=rtpmap:96 H264/90000
a=fmtp:96 packetization-mode=1
a=control:trackID=1
m=audio 0 RTP/AVP 0
a=control:trackID=2
"""


def codec(pt, name, clock, channels=None):
    return {"pt": pt, "name": name, "clock": clock, "channels": channels}


class TestBasicParsing:
    def test_typical_camera_sdp(self):
        assert parse_sdp_codecs(CAMERA_SDP) == [
            {"media": "video", "port": 0, "codecs": [codec(96, "H264", 90000)]},
            {"media": "audio", "port": 0, "codecs": [codec(0, "PCMU", 8000)]},
        ]

    def test_crlf_line_endings(self):
        assert parse_sdp_codecs(CAMERA_SDP.replace("\n", "\r\n")) == parse_sdp_codecs(CAMERA_SDP)

    def test_no_media_sections(self):
        assert parse_sdp_codecs("v=0\ns=-\nt=0 0\n") == []

    def test_empty_string(self):
        assert parse_sdp_codecs("") == []

    def test_port_is_int(self):
        sdp = "m=video 5004 RTP/AVP 96\na=rtpmap:96 H265/90000\n"
        assert parse_sdp_codecs(sdp)[0]["port"] == 5004

    def test_codec_order_follows_m_line_format_order(self):
        sdp = (
            "m=audio 49170 RTP/AVP 8 0 97\n"
            "a=rtpmap:97 opus/48000/2\n"
            "a=rtpmap:0 PCMU/8000\n"
            "a=rtpmap:8 PCMA/8000\n"
        )
        assert [c["pt"] for c in parse_sdp_codecs(sdp)[0]["codecs"]] == [8, 0, 97]

    def test_channels_parsed_when_present(self):
        sdp = "m=audio 9 RTP/AVP 111\na=rtpmap:111 opus/48000/2\n"
        assert parse_sdp_codecs(sdp)[0]["codecs"] == [codec(111, "opus", 48000, 2)]

    def test_encoding_name_case_preserved(self):
        sdp = "m=audio 9 RTP/AVP 97\na=rtpmap:97 MPEG4-GENERIC/44100/2\n"
        assert parse_sdp_codecs(sdp)[0]["codecs"][0]["name"] == "MPEG4-GENERIC"

    def test_rtpmap_before_m_line_still_applies(self):
        sdp = "a=rtpmap:96 VP8/90000\nm=video 9 RTP/AVP 96\n"
        assert parse_sdp_codecs(sdp)[0]["codecs"] == [codec(96, "VP8", 90000)]

    def test_extra_whitespace_in_rtpmap(self):
        sdp = "m=video 9 RTP/AVP 96\na=rtpmap:96   H264/90000  \n"
        assert parse_sdp_codecs(sdp)[0]["codecs"] == [codec(96, "H264", 90000)]


class TestStaticPayloadTypes:
    """RFC 3551 static payload types may appear without an a=rtpmap line."""

    @pytest.mark.parametrize(
        "pt, name, clock",
        [(0, "PCMU", 8000), (8, "PCMA", 8000), (9, "G722", 8000)],
    )
    def test_common_static_audio(self, pt, name, clock):
        sdp = f"m=audio 0 RTP/AVP {pt}\n"
        assert parse_sdp_codecs(sdp)[0]["codecs"] == [codec(pt, name, clock)]

    def test_explicit_rtpmap_overrides_static_default(self):
        sdp = "m=audio 0 RTP/AVP 0\na=rtpmap:0 PCMU/8000/1\n"
        assert parse_sdp_codecs(sdp)[0]["codecs"] == [codec(0, "PCMU", 8000, 1)]

    @pytest.mark.parametrize(
        "pt, name, clock",
        [(3, "GSM", 8000), (18, "G729", 8000), (26, "JPEG", 90000), (32, "MPV", 90000), (33, "MP2T", 90000)],
    )
    def test_other_static_payload_types_do_not_crash(self, pt, name, clock):
        sdp = f"m=audio 0 RTP/AVP {pt}\n"
        result = parse_sdp_codecs(sdp)
        assert result[0]["codecs"][0]["pt"] == pt
        assert result[0]["codecs"][0]["name"] == name
        assert result[0]["codecs"][0]["clock"] == clock


class TestRobustness:
    def test_dynamic_pt_without_rtpmap_does_not_crash(self):
        sdp = "m=video 0 RTP/AVP 96 97\na=rtpmap:96 H264/90000\n"
        result = parse_sdp_codecs(sdp)
        assert [c["pt"] for c in result[0]["codecs"]] == [96, 97]
        assert result[0]["codecs"][0] == codec(96, "H264", 90000)

    def test_rtpmap_is_scoped_to_its_media_section(self):
        # Payload type numbers are per m-section; the same PT may mean different codecs.
        sdp = (
            "m=audio 49170 RTP/AVP 96\n"
            "a=rtpmap:96 opus/48000/2\n"
            "m=video 49172 RTP/AVP 96\n"
            "a=rtpmap:96 VP8/90000\n"
        )
        audio, video = parse_sdp_codecs(sdp)
        assert audio["codecs"] == [codec(96, "opus", 48000, 2)]
        assert video["codecs"] == [codec(96, "VP8", 90000)]

    def test_port_with_port_count(self):
        # RFC 4566: m=<media> <port>/<number of ports> <proto> <fmt> ...
        sdp = "m=video 49170/2 RTP/AVP 96\na=rtpmap:96 H264/90000\n"
        result = parse_sdp_codecs(sdp)
        assert result[0]["port"] == 49170
        assert result[0]["codecs"] == [codec(96, "H264", 90000)]

    def test_non_rtp_media_section_does_not_crash(self):
        # WebRTC data channel: format is a token, not a payload type number.
        sdp = (
            "m=video 9 UDP/TLS/RTP/SAVPF 96\n"
            "a=rtpmap:96 VP8/90000\n"
            "m=application 9 UDP/DTLS/SCTP webrtc-datachannel\n"
        )
        result = parse_sdp_codecs(sdp)
        assert result[0]["codecs"] == [codec(96, "VP8", 90000)]
        assert result[1]["media"] == "application"
        assert result[1]["port"] == 9


names = st.text(alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-", min_size=1, max_size=12)


@given(
    entries=st.dictionaries(
        st.integers(min_value=96, max_value=127),
        st.tuples(names, st.integers(min_value=1000, max_value=200000), st.none() | st.integers(1, 8)),
        min_size=1,
        max_size=10,
    ),
    port=st.integers(min_value=0, max_value=65535),
)
def test_rtpmap_round_trip(entries, port):
    pts = list(entries)
    lines = [f"m=video {port} RTP/AVP {' '.join(map(str, pts))}"]
    for pt, (name, clock, ch) in entries.items():
        lines.append(f"a=rtpmap:{pt} {name}/{clock}" + (f"/{ch}" if ch else ""))
    result = parse_sdp_codecs("\r\n".join(lines) + "\r\n")
    assert len(result) == 1
    assert result[0]["port"] == port
    assert result[0]["codecs"] == [
        codec(pt, entries[pt][0], entries[pt][1], entries[pt][2]) for pt in pts
    ]
