import pytest

from sdp_codecs import parse_sdp_codecs


def sdp(lines, eol="\r\n"):
    return eol.join(lines) + eol


HEAD = ["v=0", "o=- 1 2 IN IP4 127.0.0.1", "s=-", "t=0 0"]

BASIC = HEAD + [
    "m=audio 9 UDP/TLS/RTP/SAVPF 111 0 8",
    "c=IN IP4 0.0.0.0",
    "a=rtpmap:111 opus/48000/2",
    "a=fmtp:111 minptime=10;useinbandfec=1",
    "m=video 9 UDP/TLS/RTP/SAVPF 96 97",
    "a=rtpmap:96 VP8/90000",
    "a=rtpmap:97 H264/90000",
    "a=fmtp:97 profile-level-id=42e01f",
]


@pytest.mark.parametrize("eol", ["\r\n", "\n"])
def test_basic_two_sections(eol):
    res = parse_sdp_codecs(sdp(BASIC, eol))
    assert [m["media"] for m in res] == ["audio", "video"]
    assert [m["port"] for m in res] == [9, 9]
    assert res[0]["codecs"] == [
        {"pt": 111, "name": "opus", "clock": 48000, "channels": 2},
        {"pt": 0, "name": "PCMU", "clock": 8000, "channels": None},
        {"pt": 8, "name": "PCMA", "clock": 8000, "channels": None},
    ]
    assert res[1]["codecs"] == [
        {"pt": 96, "name": "VP8", "clock": 90000, "channels": None},
        {"pt": 97, "name": "H264", "clock": 90000, "channels": None},
    ]


def test_types_are_ints():
    res = parse_sdp_codecs(sdp(BASIC))
    assert isinstance(res[0]["port"], int)
    for c in res[0]["codecs"]:
        assert isinstance(c["pt"], int) and isinstance(c["clock"], int)


def test_codec_order_follows_mline_not_rtpmap_order():
    lines = HEAD + [
        "m=video 9 RTP/AVP 98 96 97",
        "a=rtpmap:96 VP8/90000",
        "a=rtpmap:97 H264/90000",
        "a=rtpmap:98 VP9/90000",
    ]
    res = parse_sdp_codecs(sdp(lines))
    assert [c["pt"] for c in res[0]["codecs"]] == [98, 96, 97]
    assert [c["name"] for c in res[0]["codecs"]] == ["VP9", "VP8", "H264"]


def test_static_types_without_rtpmap():
    lines = HEAD + ["m=audio 5004 RTP/AVP 0 8 9"]
    res = parse_sdp_codecs(sdp(lines))
    assert res == [{
        "media": "audio", "port": 5004,
        "codecs": [
            {"pt": 0, "name": "PCMU", "clock": 8000, "channels": None},
            {"pt": 8, "name": "PCMA", "clock": 8000, "channels": None},
            {"pt": 9, "name": "G722", "clock": 8000, "channels": None},
        ],
    }]


def test_explicit_rtpmap_overrides_static_table():
    lines = HEAD + [
        "m=audio 9 RTP/AVP 0",
        "a=rtpmap:0 PCMU/8000/1",
    ]
    c = parse_sdp_codecs(sdp(lines))[0]["codecs"][0]
    assert c["name"] == "PCMU" and c["clock"] == 8000 and c["channels"] == 1


def test_rtpmap_is_scoped_to_its_media_section():
    lines = HEAD + [
        "m=audio 9 RTP/AVP 96",
        "a=rtpmap:96 opus/48000/2",
        "m=video 9 RTP/AVP 96",
        "a=rtpmap:96 VP8/90000",
    ]
    res = parse_sdp_codecs(sdp(lines))
    assert res[0]["codecs"] == [{"pt": 96, "name": "opus", "clock": 48000, "channels": 2}]
    assert res[1]["codecs"] == [{"pt": 96, "name": "VP8", "clock": 90000, "channels": None}]


def test_rtpmap_for_pt_not_on_mline_is_ignored():
    lines = HEAD + [
        "m=video 9 RTP/AVP 96",
        "a=rtpmap:96 VP8/90000",
        "a=rtpmap:97 H264/90000",
    ]
    res = parse_sdp_codecs(sdp(lines))
    assert [c["pt"] for c in res[0]["codecs"]] == [96]


def test_session_level_lines_before_first_mline_do_not_leak():
    lines = HEAD + ["a=rtpmap:96 VP8/90000", "m=video 9 RTP/AVP 96", "a=rtpmap:96 H264/90000"]
    res = parse_sdp_codecs(sdp(lines))
    assert res[0]["codecs"][0]["name"] == "H264"


def test_channels_none_vs_int():
    lines = HEAD + [
        "m=audio 9 RTP/AVP 111 112",
        "a=rtpmap:111 opus/48000/2",
        "a=rtpmap:112 telephone-event/8000",
    ]
    cs = parse_sdp_codecs(sdp(lines))[0]["codecs"]
    assert cs[0]["channels"] == 2
    assert cs[1]["channels"] is None


def test_port_zero_rejected_section_still_listed():
    lines = HEAD + [
        "m=audio 9 RTP/AVP 0",
        "m=video 0 RTP/AVP 96",
        "a=rtpmap:96 VP8/90000",
    ]
    res = parse_sdp_codecs(sdp(lines))
    assert [m["media"] for m in res] == ["audio", "video"]
    assert res[1]["port"] == 0


def test_no_mlines_returns_empty_list():
    assert parse_sdp_codecs(sdp(HEAD)) == []


def test_empty_string_returns_empty_list():
    assert parse_sdp_codecs("") == []


def test_mixed_line_endings():
    text = "v=0\r\ns=-\nt=0 0\r\nm=audio 9 RTP/AVP 111\na=rtpmap:111 opus/48000/2\r\n"
    res = parse_sdp_codecs(text)
    assert res[0]["codecs"] == [{"pt": 111, "name": "opus", "clock": 48000, "channels": 2}]


def test_no_trailing_newline():
    text = "v=0\r\nm=audio 9 RTP/AVP 0 8"
    res = parse_sdp_codecs(text)
    assert [c["pt"] for c in res[0]["codecs"]] == [0, 8]


def test_rtx_and_fec_entries_are_kept():
    lines = HEAD + [
        "m=video 9 RTP/AVP 96 97 98",
        "a=rtpmap:96 VP8/90000",
        "a=rtpmap:97 rtx/90000",
        "a=fmtp:97 apt=96",
        "a=rtpmap:98 ulpfec/90000",
    ]
    names = [c["name"] for c in parse_sdp_codecs(sdp(lines))[0]["codecs"]]
    assert names == ["VP8", "rtx", "ulpfec"]
