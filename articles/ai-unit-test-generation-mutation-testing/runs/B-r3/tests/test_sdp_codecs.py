"""Unit tests for sdp_codecs.parse_sdp_codecs (see spec/sdp_codecs.md)."""
import pytest

from sdp_codecs import parse_sdp_codecs

SESSION = [
    "v=0",
    "o=- 4611731400430051336 2 IN IP4 127.0.0.1",
    "s=-",
    "t=0 0",
    "a=group:BUNDLE 0 1",
    "a=msid-semantic: WMS",
]

AUDIO = [
    "m=audio 9 UDP/TLS/RTP/SAVPF 111 9 0 8",
    "c=IN IP4 0.0.0.0",
    "a=rtcp:9 IN IP4 0.0.0.0",
    "a=mid:0",
    "a=sendrecv",
    "a=rtcp-mux",
    "a=rtpmap:111 opus/48000/2",
    "a=rtcp-fb:111 transport-cc",
    "a=fmtp:111 minptime=10;useinbandfec=1",
]

VIDEO = [
    "m=video 9 UDP/TLS/RTP/SAVPF 96 97 102",
    "c=IN IP4 0.0.0.0",
    "a=mid:1",
    "a=rtpmap:96 VP8/90000",
    "a=rtcp-fb:96 nack",
    "a=rtpmap:97 rtx/90000",
    "a=fmtp:97 apt=96",
    "a=rtpmap:102 H264/90000",
    "a=fmtp:102 level-asymmetry-allowed=1;packetization-mode=1;profile-level-id=42001f",
]

EXPECTED_AUDIO = {
    "media": "audio", "port": 9,
    "codecs": [
        {"pt": 111, "name": "opus", "clock": 48000, "channels": 2},
        {"pt": 9, "name": "G722", "clock": 8000, "channels": None},
        {"pt": 0, "name": "PCMU", "clock": 8000, "channels": None},
        {"pt": 8, "name": "PCMA", "clock": 8000, "channels": None},
    ],
}

EXPECTED_VIDEO = {
    "media": "video", "port": 9,
    "codecs": [
        {"pt": 96, "name": "VP8", "clock": 90000, "channels": None},
        {"pt": 97, "name": "rtx", "clock": 90000, "channels": None},
        {"pt": 102, "name": "H264", "clock": 90000, "channels": None},
    ],
}


def sdp(*sections, eol="\r\n", trailing=True):
    lines = [line for section in sections for line in section]
    return eol.join(lines) + (eol if trailing else "")


@pytest.mark.parametrize("eol", ["\r\n", "\n"])
def test_audio_and_video_sections(eol):
    assert parse_sdp_codecs(sdp(SESSION, AUDIO, VIDEO, eol=eol)) == [EXPECTED_AUDIO, EXPECTED_VIDEO]


def test_no_trailing_newline():
    assert parse_sdp_codecs(sdp(SESSION, AUDIO, VIDEO, trailing=False)) == [EXPECTED_AUDIO, EXPECTED_VIDEO]


def test_mixed_line_endings():
    text = "\r\n".join(SESSION + AUDIO) + "\n" + "\n".join(VIDEO) + "\r\n"
    assert parse_sdp_codecs(text) == [EXPECTED_AUDIO, EXPECTED_VIDEO]


def test_section_order_is_preserved():
    assert parse_sdp_codecs(sdp(SESSION, VIDEO, AUDIO)) == [EXPECTED_VIDEO, EXPECTED_AUDIO]


def test_types_of_fields():
    result = parse_sdp_codecs(sdp(SESSION, AUDIO))
    section = result[0]
    assert isinstance(section["port"], int)
    for codec in section["codecs"]:
        assert set(codec) == {"pt", "name", "clock", "channels"}
        assert isinstance(codec["pt"], int)
        assert isinstance(codec["clock"], int)
        assert codec["channels"] is None or isinstance(codec["channels"], int)
    assert set(section) == {"media", "port", "codecs"}


def test_codecs_follow_m_line_order_not_rtpmap_order():
    section = [
        "m=video 9 UDP/TLS/RTP/SAVPF 102 96",
        "a=rtpmap:96 VP8/90000",
        "a=rtpmap:102 H264/90000",
    ]
    result = parse_sdp_codecs(sdp(SESSION, section))
    assert [c["pt"] for c in result[0]["codecs"]] == [102, 96]
    assert [c["name"] for c in result[0]["codecs"]] == ["H264", "VP8"]


@pytest.mark.parametrize("pt,name", [(0, "PCMU"), (8, "PCMA"), (9, "G722")])
def test_static_payload_types_without_rtpmap(pt, name):
    section = [f"m=audio 5004 RTP/AVP {pt}"]
    assert parse_sdp_codecs(sdp(SESSION, section)) == [
        {"media": "audio", "port": 5004,
         "codecs": [{"pt": pt, "name": name, "clock": 8000, "channels": None}]}
    ]


def test_explicit_rtpmap_for_static_pt_is_used():
    section = ["m=audio 9 RTP/AVP 0", "a=rtpmap:0 PCMU/8000"]
    assert parse_sdp_codecs(sdp(SESSION, section))[0]["codecs"] == [
        {"pt": 0, "name": "PCMU", "clock": 8000, "channels": None}
    ]


def test_rtpmap_with_explicit_channel_count_one():
    section = ["m=audio 9 RTP/AVP 0", "a=rtpmap:0 PCMU/8000/1"]
    assert parse_sdp_codecs(sdp(SESSION, section))[0]["codecs"] == [
        {"pt": 0, "name": "PCMU", "clock": 8000, "channels": 1}
    ]


def test_rtpmap_belongs_to_its_own_section():
    # Same dynamic PT used with different meanings in two sections.
    audio = ["m=audio 9 UDP/TLS/RTP/SAVPF 100", "a=rtpmap:100 opus/48000/2"]
    video = ["m=video 9 UDP/TLS/RTP/SAVPF 100", "a=rtpmap:100 VP9/90000"]
    result = parse_sdp_codecs(sdp(SESSION, audio, video))
    assert result[0]["codecs"] == [{"pt": 100, "name": "opus", "clock": 48000, "channels": 2}]
    assert result[1]["codecs"] == [{"pt": 100, "name": "VP9", "clock": 90000, "channels": None}]


def test_later_section_rtpmap_does_not_override_static_default_of_earlier_section():
    audio = ["m=audio 9 RTP/AVP 0"]
    video = ["m=video 9 RTP/AVP 0", "a=rtpmap:0 FOO/90000"]
    result = parse_sdp_codecs(sdp(SESSION, audio, video))
    assert result[0]["codecs"] == [{"pt": 0, "name": "PCMU", "clock": 8000, "channels": None}]
    assert result[1]["codecs"] == [{"pt": 0, "name": "FOO", "clock": 90000, "channels": None}]


def test_port_values_are_parsed():
    a = ["m=audio 49170 RTP/AVP 0"]
    v = ["m=video 0 RTP/AVP 96", "a=rtpmap:96 VP8/90000"]  # rejected stream, port 0
    result = parse_sdp_codecs(sdp(SESSION, a, v))
    assert [r["port"] for r in result] == [49170, 0]
    assert [r["media"] for r in result] == ["audio", "video"]


def test_three_sections_including_second_audio():
    a1 = ["m=audio 9 RTP/AVP 8"]
    a2 = ["m=audio 10 RTP/AVP 111", "a=rtpmap:111 opus/48000/2"]
    v = ["m=video 11 RTP/AVP 96", "a=rtpmap:96 AV1/90000"]
    result = parse_sdp_codecs(sdp(SESSION, a1, a2, v))
    assert result == [
        {"media": "audio", "port": 9, "codecs": [{"pt": 8, "name": "PCMA", "clock": 8000, "channels": None}]},
        {"media": "audio", "port": 10, "codecs": [{"pt": 111, "name": "opus", "clock": 48000, "channels": 2}]},
        {"media": "video", "port": 11, "codecs": [{"pt": 96, "name": "AV1", "clock": 90000, "channels": None}]},
    ]


def test_codec_name_case_preserved():
    section = ["m=audio 9 RTP/AVP 109", "a=rtpmap:109 MyCodec/16000"]
    assert parse_sdp_codecs(sdp(SESSION, section))[0]["codecs"][0]["name"] == "MyCodec"


def test_sdp_without_media_sections():
    assert parse_sdp_codecs(sdp(SESSION)) == []


def test_empty_string():
    assert parse_sdp_codecs("") == []


def test_full_chrome_style_offer():
    text = (
        "v=0\r\n"
        "o=- 123 2 IN IP4 127.0.0.1\r\n"
        "s=-\r\n"
        "t=0 0\r\n"
        "a=group:BUNDLE 0 1\r\n"
        "m=audio 9 UDP/TLS/RTP/SAVPF 111 63 9 0 8 13 110 126\r\n"
        "c=IN IP4 0.0.0.0\r\n"
        "a=mid:0\r\n"
        "a=rtpmap:111 opus/48000/2\r\n"
        "a=fmtp:111 minptime=10;useinbandfec=1\r\n"
        "a=rtpmap:63 red/48000/2\r\n"
        "a=rtpmap:9 G722/8000\r\n"
        "a=rtpmap:0 PCMU/8000\r\n"
        "a=rtpmap:8 PCMA/8000\r\n"
        "a=rtpmap:13 CN/8000\r\n"
        "a=rtpmap:110 telephone-event/48000\r\n"
        "a=rtpmap:126 telephone-event/8000\r\n"
        "m=video 9 UDP/TLS/RTP/SAVPF 96 97\r\n"
        "c=IN IP4 0.0.0.0\r\n"
        "a=mid:1\r\n"
        "a=rtpmap:96 VP8/90000\r\n"
        "a=rtpmap:97 rtx/90000\r\n"
        "a=fmtp:97 apt=96\r\n"
    )
    result = parse_sdp_codecs(text)
    assert len(result) == 2
    assert result[0]["codecs"] == [
        {"pt": 111, "name": "opus", "clock": 48000, "channels": 2},
        {"pt": 63, "name": "red", "clock": 48000, "channels": 2},
        {"pt": 9, "name": "G722", "clock": 8000, "channels": None},
        {"pt": 0, "name": "PCMU", "clock": 8000, "channels": None},
        {"pt": 8, "name": "PCMA", "clock": 8000, "channels": None},
        {"pt": 13, "name": "CN", "clock": 8000, "channels": None},
        {"pt": 110, "name": "telephone-event", "clock": 48000, "channels": None},
        {"pt": 126, "name": "telephone-event", "clock": 8000, "channels": None},
    ]
    assert result[1] == EXPECTED_VIDEO | {"codecs": EXPECTED_VIDEO["codecs"][:2]}
