"""Tests for sdp_codecs.parse_sdp_codecs (spec/sdp_codecs.md)."""
import pytest

from sdp_codecs import parse_sdp_codecs

WEBRTC_OFFER = """v=0
o=- 4611731400430051336 2 IN IP4 127.0.0.1
s=-
t=0 0
a=group:BUNDLE 0 1
a=msid-semantic: WMS
m=audio 9 UDP/TLS/RTP/SAVPF 111 63 9 0 8 13 110 126
c=IN IP4 0.0.0.0
a=rtcp:9 IN IP4 0.0.0.0
a=mid:0
a=rtpmap:111 opus/48000/2
a=rtcp-fb:111 transport-cc
a=fmtp:111 minptime=10;useinbandfec=1
a=rtpmap:63 red/48000/2
a=fmtp:63 111/111
a=rtpmap:9 G722/8000
a=rtpmap:0 PCMU/8000
a=rtpmap:8 PCMA/8000
a=rtpmap:13 CN/8000
a=rtpmap:110 telephone-event/48000
a=rtpmap:126 telephone-event/8000
m=video 9 UDP/TLS/RTP/SAVPF 96 97 102 103
c=IN IP4 0.0.0.0
a=mid:1
a=rtpmap:96 VP8/90000
a=rtcp-fb:96 nack
a=rtpmap:97 rtx/90000
a=fmtp:97 apt=96
a=rtpmap:102 H264/90000
a=fmtp:102 level-asymmetry-allowed=1;packetization-mode=1;profile-level-id=42001f
a=rtpmap:103 rtx/90000
a=fmtp:103 apt=102
"""


def codec(pt, name, clock, channels=None):
    return {"pt": pt, "name": name, "clock": clock, "channels": channels}


EXPECTED_OFFER = [
    {
        "media": "audio",
        "port": 9,
        "codecs": [
            codec(111, "opus", 48000, 2),
            codec(63, "red", 48000, 2),
            codec(9, "G722", 8000),
            codec(0, "PCMU", 8000),
            codec(8, "PCMA", 8000),
            codec(13, "CN", 8000),
            codec(110, "telephone-event", 48000),
            codec(126, "telephone-event", 8000),
        ],
    },
    {
        "media": "video",
        "port": 9,
        "codecs": [
            codec(96, "VP8", 90000),
            codec(97, "rtx", 90000),
            codec(102, "H264", 90000),
            codec(103, "rtx", 90000),
        ],
    },
]


def test_full_webrtc_offer():
    assert parse_sdp_codecs(WEBRTC_OFFER) == EXPECTED_OFFER


def test_crlf_line_endings():
    assert parse_sdp_codecs(WEBRTC_OFFER.replace("\n", "\r\n")) == EXPECTED_OFFER


def test_no_trailing_newline():
    assert parse_sdp_codecs(WEBRTC_OFFER.rstrip("\n")) == EXPECTED_OFFER


def test_codec_order_follows_m_line_not_rtpmap_order():
    sdp = (
        "v=0\n"
        "m=audio 5004 RTP/AVP 0 111 8\n"
        "a=rtpmap:8 PCMA/8000\n"
        "a=rtpmap:111 opus/48000/2\n"
        "a=rtpmap:0 PCMU/8000\n"
    )
    assert [c["pt"] for c in parse_sdp_codecs(sdp)[0]["codecs"]] == [0, 111, 8]


def test_port_is_int_and_media_type_preserved():
    result = parse_sdp_codecs("v=0\nm=video 50002 RTP/AVP 96\na=rtpmap:96 H265/90000\n")
    assert result == [{"media": "video", "port": 50002, "codecs": [codec(96, "H265", 90000)]}]
    assert isinstance(result[0]["port"], int)


@pytest.mark.parametrize(
    "pt, name",
    [(0, "PCMU"), (8, "PCMA"), (9, "G722")],
)
def test_static_payload_without_rtpmap(pt, name):
    sdp = f"v=0\nm=audio 49170 RTP/AVP {pt}\n"
    assert parse_sdp_codecs(sdp) == [
        {"media": "audio", "port": 49170, "codecs": [codec(pt, name, 8000, None)]}
    ]


def test_static_payloads_mixed_with_dynamic():
    sdp = "v=0\nm=audio 49170 RTP/AVP 0 8 9 101\na=rtpmap:101 telephone-event/8000\n"
    assert parse_sdp_codecs(sdp)[0]["codecs"] == [
        codec(0, "PCMU", 8000),
        codec(8, "PCMA", 8000),
        codec(9, "G722", 8000),
        codec(101, "telephone-event", 8000),
    ]


def test_rtpmap_overrides_static_table():
    sdp = "v=0\nm=audio 49170 RTP/AVP 0\na=rtpmap:0 PCMU/16000\n"
    assert parse_sdp_codecs(sdp)[0]["codecs"] == [codec(0, "PCMU", 16000)]


def test_channels_parsed_when_present():
    sdp = "v=0\nm=audio 1 RTP/AVP 100 101\na=rtpmap:100 L16/44100/2\na=rtpmap:101 L16/44100\n"
    assert parse_sdp_codecs(sdp)[0]["codecs"] == [
        codec(100, "L16", 44100, 2),
        codec(101, "L16", 44100, None),
    ]


def test_same_payload_type_different_sections():
    # PT 96 means different codecs in audio and video sections.
    sdp = (
        "v=0\n"
        "m=audio 9 UDP/TLS/RTP/SAVPF 96\n"
        "a=rtpmap:96 opus/48000/2\n"
        "m=video 9 UDP/TLS/RTP/SAVPF 96\n"
        "a=rtpmap:96 VP9/90000\n"
    )
    result = parse_sdp_codecs(sdp)
    assert result[0]["codecs"] == [codec(96, "opus", 48000, 2)]
    assert result[1]["codecs"] == [codec(96, "VP9", 90000)]


def test_rtpmap_in_other_section_does_not_override_static_default():
    # rtpmap:0 in the video section must not leak into the audio section.
    sdp = (
        "v=0\n"
        "m=audio 9 RTP/AVP 0\n"
        "m=video 9 RTP/AVP 0\n"
        "a=rtpmap:0 Weird/90000\n"
    )
    result = parse_sdp_codecs(sdp)
    assert result[0]["codecs"] == [codec(0, "PCMU", 8000)]
    assert result[1]["codecs"] == [codec(0, "Weird", 90000)]


def test_session_level_rtpmap_before_first_m_line_is_ignored():
    sdp = "v=0\na=rtpmap:0 Bogus/1234\nm=audio 9 RTP/AVP 0\n"
    assert parse_sdp_codecs(sdp)[0]["codecs"] == [codec(0, "PCMU", 8000)]


def test_three_sections_keep_order():
    sdp = (
        "v=0\n"
        "m=video 1 RTP/AVP 96\na=rtpmap:96 VP8/90000\n"
        "m=audio 2 RTP/AVP 0\n"
        "m=video 3 RTP/AVP 97\na=rtpmap:97 AV1/90000\n"
    )
    result = parse_sdp_codecs(sdp)
    assert [(m["media"], m["port"]) for m in result] == [("video", 1), ("audio", 2), ("video", 3)]
    assert result[2]["codecs"] == [codec(97, "AV1", 90000)]


def test_no_m_lines_returns_empty_list():
    assert parse_sdp_codecs("v=0\no=- 0 0 IN IP4 127.0.0.1\ns=-\nt=0 0\n") == []


def test_empty_string_returns_empty_list():
    assert parse_sdp_codecs("") == []


def test_port_zero_rejected_section_still_listed():
    sdp = "v=0\nm=video 0 UDP/TLS/RTP/SAVPF 96\na=rtpmap:96 VP8/90000\n"
    assert parse_sdp_codecs(sdp) == [{"media": "video", "port": 0, "codecs": [codec(96, "VP8", 90000)]}]
