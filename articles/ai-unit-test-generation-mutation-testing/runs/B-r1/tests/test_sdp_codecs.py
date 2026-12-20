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
    "a=group:BUNDLE 0 1",
)

BROWSER_OFFER = sdp(
    *SESSION,
    "m=audio 9 UDP/TLS/RTP/SAVPF 111 9 0 8",
    "c=IN IP4 0.0.0.0",
    "a=mid:0",
    "a=rtpmap:111 opus/48000/2",
    "a=fmtp:111 minptime=10;useinbandfec=1",
    "a=rtpmap:9 G722/8000",
    "a=rtpmap:0 PCMU/8000",
    "a=rtpmap:8 PCMA/8000",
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
                codec(102, "H264", 90000),
            ],
        },
    ]


def test_returns_list_with_one_entry_per_m_line_in_order():
    result = parse_sdp_codecs(BROWSER_OFFER)
    assert isinstance(result, list)
    assert [m["media"] for m in result] == ["audio", "video"]


def test_field_types():
    result = parse_sdp_codecs(BROWSER_OFFER)
    for m in result:
        assert isinstance(m["media"], str)
        assert type(m["port"]) is int
        for c in m["codecs"]:
            assert type(c["pt"]) is int
            assert isinstance(c["name"], str)
            assert type(c["clock"]) is int
            assert c["channels"] is None or type(c["channels"]) is int


def test_channels_parsed_as_int_when_present():
    text = sdp(*SESSION, "m=audio 5004 RTP/AVP 111", "a=rtpmap:111 opus/48000/2")
    (m,) = parse_sdp_codecs(text)
    assert m["codecs"] == [codec(111, "opus", 48000, 2)]
    assert type(m["codecs"][0]["channels"]) is int


def test_channels_none_when_rtpmap_has_no_channel_count():
    text = sdp(*SESSION, "m=video 5006 RTP/AVP 96", "a=rtpmap:96 VP8/90000")
    (m,) = parse_sdp_codecs(text)
    assert m["codecs"][0]["channels"] is None


def test_codec_order_follows_m_line_not_rtpmap_order():
    text = sdp(
        *SESSION,
        "m=audio 9 UDP/TLS/RTP/SAVPF 8 111 0",
        "a=rtpmap:0 PCMU/8000",
        "a=rtpmap:111 opus/48000/2",
        "a=rtpmap:8 PCMA/8000",
    )
    (m,) = parse_sdp_codecs(text)
    assert [c["pt"] for c in m["codecs"]] == [8, 111, 0]


def test_port_is_parsed_as_int():
    text = sdp(*SESSION, "m=audio 49170 RTP/AVP 0")
    (m,) = parse_sdp_codecs(text)
    assert m["port"] == 49170


def test_port_zero_media_section_still_listed():
    text = sdp(
        *SESSION,
        "m=audio 0 UDP/TLS/RTP/SAVPF 0",
        "m=video 9 UDP/TLS/RTP/SAVPF 96",
        "a=rtpmap:96 VP8/90000",
    )
    result = parse_sdp_codecs(text)
    assert [(m["media"], m["port"]) for m in result] == [("audio", 0), ("video", 9)]


@pytest.mark.parametrize(
    "pt, name",
    [(0, "PCMU"), (8, "PCMA"), (9, "G722")],
)
def test_static_payload_type_without_rtpmap_uses_rfc3551_table(pt, name):
    text = sdp(*SESSION, f"m=audio 9 RTP/AVP {pt}")
    (m,) = parse_sdp_codecs(text)
    assert m["codecs"] == [codec(pt, name, 8000, None)]


def test_all_static_payload_types_without_rtpmap():
    text = sdp(*SESSION, "m=audio 9 RTP/AVP 0 8 9")
    (m,) = parse_sdp_codecs(text)
    assert m["codecs"] == [
        codec(0, "PCMU", 8000),
        codec(8, "PCMA", 8000),
        codec(9, "G722", 8000),
    ]


def test_g722_clock_is_8000_per_rfc3551_not_16000():
    text = sdp(*SESSION, "m=audio 9 RTP/AVP 9")
    (m,) = parse_sdp_codecs(text)
    assert m["codecs"][0]["clock"] == 8000


def test_mix_of_static_without_rtpmap_and_dynamic_with_rtpmap():
    text = sdp(
        *SESSION,
        "m=audio 9 UDP/TLS/RTP/SAVPF 111 0 8",
        "a=rtpmap:111 opus/48000/2",
    )
    (m,) = parse_sdp_codecs(text)
    assert m["codecs"] == [
        codec(111, "opus", 48000, 2),
        codec(0, "PCMU", 8000),
        codec(8, "PCMA", 8000),
    ]


def test_rtpmap_for_static_payload_type_takes_precedence_over_table():
    text = sdp(*SESSION, "m=audio 9 RTP/AVP 0", "a=rtpmap:0 PCMU/8000/1")
    (m,) = parse_sdp_codecs(text)
    assert m["codecs"] == [codec(0, "PCMU", 8000, 1)]


def test_rtpmap_does_not_leak_into_other_media_sections():
    # pt 96 means VP8 in video and telephone-event in the second audio section.
    text = sdp(
        *SESSION,
        "m=video 9 UDP/TLS/RTP/SAVPF 96",
        "a=rtpmap:96 VP8/90000",
        "m=audio 9 UDP/TLS/RTP/SAVPF 96",
        "a=rtpmap:96 telephone-event/8000",
    )
    video, audio = parse_sdp_codecs(text)
    assert video["codecs"] == [codec(96, "VP8", 90000)]
    assert audio["codecs"] == [codec(96, "telephone-event", 8000)]


def test_rtpmap_in_later_section_is_not_used_for_earlier_section_static_pt():
    # Section 1 has pt 0 without rtpmap; section 2 remaps pt 0 (bogus, but must
    # not affect section 1, which must fall back to the static table).
    text = sdp(
        *SESSION,
        "m=audio 9 RTP/AVP 0",
        "m=audio 9 RTP/AVP 0",
        "a=rtpmap:0 FOO/16000/2",
    )
    first, second = parse_sdp_codecs(text)
    assert first["codecs"] == [codec(0, "PCMU", 8000)]
    assert second["codecs"] == [codec(0, "FOO", 16000, 2)]


def test_session_level_rtpmap_before_first_m_line_is_not_attached():
    text = sdp(
        *SESSION,
        "a=rtpmap:0 FOO/16000",
        "m=audio 9 RTP/AVP 0",
    )
    (m,) = parse_sdp_codecs(text)
    assert m["codecs"] == [codec(0, "PCMU", 8000)]


@pytest.mark.parametrize("eol", ["\r\n", "\n"])
def test_line_endings(eol):
    text = sdp(
        *SESSION,
        "m=audio 9 UDP/TLS/RTP/SAVPF 111 0",
        "a=rtpmap:111 opus/48000/2",
        "m=video 9 UDP/TLS/RTP/SAVPF 96",
        "a=rtpmap:96 VP8/90000",
        eol=eol,
    )
    result = parse_sdp_codecs(text)
    assert result == [
        {"media": "audio", "port": 9,
         "codecs": [codec(111, "opus", 48000, 2), codec(0, "PCMU", 8000)]},
        {"media": "video", "port": 9, "codecs": [codec(96, "VP8", 90000)]},
    ]
    # No stray "\r" anywhere in parsed strings.
    for m in result:
        assert "\r" not in m["media"]
        for c in m["codecs"]:
            assert "\r" not in c["name"]


def test_crlf_does_not_leak_into_channel_or_clock():
    text = "v=0\r\nm=audio 9 RTP/AVP 111 96\r\na=rtpmap:111 opus/48000/2\r\na=rtpmap:96 L16/44100\r\n"
    (m,) = parse_sdp_codecs(text)
    assert m["codecs"] == [codec(111, "opus", 48000, 2), codec(96, "L16", 44100)]


def test_no_trailing_newline():
    text = "v=0\nm=video 9 RTP/AVP 96\na=rtpmap:96 VP8/90000"
    (m,) = parse_sdp_codecs(text)
    assert m["codecs"] == [codec(96, "VP8", 90000)]


def test_no_m_lines_returns_empty_list():
    assert parse_sdp_codecs(sdp(*SESSION)) == []


def test_three_sections_including_application():
    text = sdp(
        *SESSION,
        "m=audio 9 RTP/AVP 0",
        "m=video 9 RTP/AVP 96",
        "a=rtpmap:96 H264/90000",
        "m=audio 10 RTP/AVP 8",
    )
    result = parse_sdp_codecs(text)
    assert [(m["media"], m["port"]) for m in result] == [
        ("audio", 9), ("video", 9), ("audio", 10)
    ]
    assert result[2]["codecs"] == [codec(8, "PCMA", 8000)]


def test_name_case_is_preserved():
    text = sdp(*SESSION, "m=video 9 RTP/AVP 98", "a=rtpmap:98 VP9/90000")
    (m,) = parse_sdp_codecs(text)
    assert m["codecs"][0]["name"] == "VP9"
