"""Unit tests for sdp_codecs.parse_sdp_codecs (see spec/sdp_codecs.md)."""
import pytest

from sdp_codecs import parse_sdp_codecs


def sdp(*lines, eol="\r\n"):
    return eol.join(lines) + eol


SESSION = (
    "v=0",
    "o=- 4611731400430051336 2 IN IP4 127.0.0.1",
    "s=-",
    "t=0 0",
)

BROWSER_OFFER = sdp(
    *SESSION,
    "a=group:BUNDLE 0 1",
    "m=audio 9 UDP/TLS/RTP/SAVPF 111 9 0 8",
    "c=IN IP4 0.0.0.0",
    "a=mid:0",
    "a=rtpmap:111 opus/48000/2",
    "a=fmtp:111 minptime=10;useinbandfec=1",
    "a=rtpmap:9 G722/8000",
    "a=rtpmap:0 PCMU/8000",
    "a=rtpmap:8 PCMA/8000",
    "m=video 9 UDP/TLS/RTP/SAVPF 96 97 98",
    "c=IN IP4 0.0.0.0",
    "a=mid:1",
    "a=rtpmap:96 VP8/90000",
    "a=rtcp-fb:96 nack",
    "a=rtpmap:97 rtx/90000",
    "a=fmtp:97 apt=96",
    "a=rtpmap:98 H264/90000",
    "a=fmtp:98 profile-level-id=42e01f;packetization-mode=1",
)


def codec(pt, name, clock, channels=None):
    return {"pt": pt, "name": name, "clock": clock, "channels": channels}


def test_full_browser_offer():
    assert parse_sdp_codecs(BROWSER_OFFER) == [
        {
            "media": "audio",
            "port": 9,
            "codecs": [
                codec(111, "opus", 48000, 2),
                codec(9, "G722", 8000),
                codec(0, "PCMU", 8000),
                codec(8, "PCMA", 8000),
            ],
        },
        {
            "media": "video",
            "port": 9,
            "codecs": [
                codec(96, "VP8", 90000),
                codec(97, "rtx", 90000),
                codec(98, "H264", 90000),
            ],
        },
    ]


def test_return_types():
    result = parse_sdp_codecs(BROWSER_OFFER)
    assert isinstance(result, list)
    for section in result:
        assert isinstance(section["media"], str)
        assert type(section["port"]) is int
        for c in section["codecs"]:
            assert type(c["pt"]) is int
            assert isinstance(c["name"], str)
            assert type(c["clock"]) is int
            assert c["channels"] is None or type(c["channels"]) is int


def test_lf_line_endings_give_same_result_as_crlf():
    lf = BROWSER_OFFER.replace("\r\n", "\n")
    assert "\r" not in lf
    assert parse_sdp_codecs(lf) == parse_sdp_codecs(BROWSER_OFFER)


def test_mixed_line_endings():
    text = (
        "v=0\r\n"
        "m=audio 5004 RTP/AVP 111\n"
        "a=rtpmap:111 opus/48000/2\r\n"
    )
    assert parse_sdp_codecs(text) == [
        {"media": "audio", "port": 5004, "codecs": [codec(111, "opus", 48000, 2)]}
    ]


def test_no_trailing_newline():
    text = "v=0\nm=audio 5004 RTP/AVP 111\na=rtpmap:111 opus/48000/2"
    assert parse_sdp_codecs(text)[0]["codecs"] == [codec(111, "opus", 48000, 2)]


def test_codec_order_follows_m_line_not_rtpmap_order():
    text = sdp(
        *SESSION,
        "m=video 50000 UDP/TLS/RTP/SAVPF 100 96 98",
        "a=rtpmap:96 VP8/90000",
        "a=rtpmap:98 VP9/90000",
        "a=rtpmap:100 H264/90000",
    )
    assert [c["pt"] for c in parse_sdp_codecs(text)[0]["codecs"]] == [100, 96, 98]
    assert [c["name"] for c in parse_sdp_codecs(text)[0]["codecs"]] == ["H264", "VP8", "VP9"]


def test_channels_none_when_absent_and_int_when_present():
    text = sdp(
        *SESSION,
        "m=audio 9 RTP/AVP 111 103 104",
        "a=rtpmap:111 opus/48000/2",
        "a=rtpmap:103 ISAC/16000",
        "a=rtpmap:104 L16/44100/1",
    )
    codecs = parse_sdp_codecs(text)[0]["codecs"]
    assert codecs == [
        codec(111, "opus", 48000, 2),
        codec(103, "ISAC", 16000, None),
        codec(104, "L16", 44100, 1),
    ]


@pytest.mark.parametrize(
    "pt, name",
    [(0, "PCMU"), (8, "PCMA"), (9, "G722")],
)
def test_static_payload_type_without_rtpmap_uses_rfc3551(pt, name):
    text = sdp(*SESSION, f"m=audio 49170 RTP/AVP {pt}")
    assert parse_sdp_codecs(text) == [
        {"media": "audio", "port": 49170, "codecs": [codec(pt, name, 8000, None)]}
    ]


def test_static_payload_types_mixed_with_dynamic():
    text = sdp(
        *SESSION,
        "m=audio 49170 RTP/AVP 111 0 8 9",
        "a=rtpmap:111 opus/48000/2",
    )
    assert parse_sdp_codecs(text)[0]["codecs"] == [
        codec(111, "opus", 48000, 2),
        codec(0, "PCMU", 8000),
        codec(8, "PCMA", 8000),
        codec(9, "G722", 8000),
    ]


def test_explicit_rtpmap_takes_precedence_for_static_pt():
    # The rule says values "come from the matching a=rtpmap line"; the
    # static table is only a fallback when no rtpmap exists.
    text = sdp(*SESSION, "m=audio 49170 RTP/AVP 0", "a=rtpmap:0 PCMU/8000/1")
    assert parse_sdp_codecs(text)[0]["codecs"] == [codec(0, "PCMU", 8000, 1)]


def test_rtpmap_scoped_to_its_media_section():
    # The same dynamic PT means different codecs in each section.
    text = sdp(
        *SESSION,
        "m=audio 9 UDP/TLS/RTP/SAVPF 96",
        "a=rtpmap:96 opus/48000/2",
        "m=video 9 UDP/TLS/RTP/SAVPF 96",
        "a=rtpmap:96 VP8/90000",
    )
    result = parse_sdp_codecs(text)
    assert result[0]["codecs"] == [codec(96, "opus", 48000, 2)]
    assert result[1]["codecs"] == [codec(96, "VP8", 90000)]


def test_later_section_rtpmap_does_not_override_static_fallback_in_earlier_section():
    # Section 2 remaps PT 0; section 1 has no rtpmap for 0 and must still use
    # the RFC 3551 default.
    text = sdp(
        *SESSION,
        "m=audio 9 RTP/AVP 0",
        "m=audio 10 RTP/AVP 0",
        "a=rtpmap:0 FOO/16000/2",
    )
    result = parse_sdp_codecs(text)
    assert result[0]["codecs"] == [codec(0, "PCMU", 8000)]
    assert result[1]["codecs"] == [codec(0, "FOO", 16000, 2)]


def test_non_rtpmap_attributes_are_ignored():
    text = sdp(
        *SESSION,
        "m=video 9 UDP/TLS/RTP/SAVPF 96",
        "a=rtcp-fb:96 goog-remb",
        "a=fmtp:96 max-fr=30",
        "a=rtpmap:96 VP8/90000",
        "a=extmap:1 urn:ietf:params:rtp-hdrext:toffset",
        "a=ssrc:1234 cname:abc",
    )
    assert parse_sdp_codecs(text)[0]["codecs"] == [codec(96, "VP8", 90000)]


def test_ports_and_media_types_preserved_per_section():
    text = sdp(
        *SESSION,
        "m=audio 0 RTP/AVP 0",
        "m=video 51372 RTP/AVP 96",
        "a=rtpmap:96 H265/90000",
    )
    result = parse_sdp_codecs(text)
    assert [(s["media"], s["port"]) for s in result] == [("audio", 0), ("video", 51372)]


def test_three_sections_in_order():
    text = sdp(
        *SESSION,
        "m=video 1000 RTP/AVP 96",
        "a=rtpmap:96 VP8/90000",
        "m=audio 2000 RTP/AVP 0",
        "m=video 3000 RTP/AVP 97",
        "a=rtpmap:97 AV1/90000",
    )
    result = parse_sdp_codecs(text)
    assert [s["media"] for s in result] == ["video", "audio", "video"]
    assert [s["port"] for s in result] == [1000, 2000, 3000]


def test_no_media_sections_returns_empty_list():
    assert parse_sdp_codecs(sdp(*SESSION)) == []


def test_session_level_lines_do_not_create_sections():
    text = sdp(*SESSION, "a=group:BUNDLE 0", "a=msid-semantic: WMS", "m=audio 9 RTP/AVP 0")
    assert len(parse_sdp_codecs(text)) == 1
