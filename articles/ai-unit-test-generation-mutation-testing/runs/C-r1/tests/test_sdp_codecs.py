"""Unit tests for sdp_codecs.parse_sdp_codecs (from spec/sdp_codecs.md)."""
import pytest

from sdp_codecs import parse_sdp_codecs


def sdp(*lines, eol="\r\n"):
    return eol.join(("v=0", "o=- 1 1 IN IP4 127.0.0.1", "s=-", "t=0 0") + lines) + eol


AUDIO_VIDEO = sdp(
    "m=audio 9 UDP/TLS/RTP/SAVPF 111 0 8",
    "c=IN IP4 0.0.0.0",
    "a=rtpmap:111 opus/48000/2",
    "a=rtpmap:0 PCMU/8000",
    "a=rtpmap:8 PCMA/8000",
    "m=video 9 UDP/TLS/RTP/SAVPF 96 97",
    "a=rtpmap:96 VP8/90000",
    "a=rtpmap:97 H264/90000",
)


def test_one_entry_per_mline_in_order():
    res = parse_sdp_codecs(AUDIO_VIDEO)
    assert [m["media"] for m in res] == ["audio", "video"]


def test_media_port_and_types():
    res = parse_sdp_codecs(AUDIO_VIDEO)
    assert res[0]["port"] == 9 and isinstance(res[0]["port"], int)
    assert isinstance(res[0]["media"], str)


def test_port_value_parsed():
    res = parse_sdp_codecs(sdp("m=video 50000 RTP/AVP 96", "a=rtpmap:96 H264/90000"))
    assert res[0]["port"] == 50000


def test_codecs_listed_in_mline_order_not_rtpmap_order():
    res = parse_sdp_codecs(AUDIO_VIDEO)
    assert [c["pt"] for c in res[0]["codecs"]] == [111, 0, 8]
    s = sdp("m=video 9 RTP/AVP 97 96", "a=rtpmap:96 VP8/90000", "a=rtpmap:97 H264/90000")
    assert [c["pt"] for c in parse_sdp_codecs(s)[0]["codecs"]] == [97, 96]


def test_codec_fields_with_channels():
    opus = parse_sdp_codecs(AUDIO_VIDEO)[0]["codecs"][0]
    assert opus == {"pt": 111, "name": "opus", "clock": 48000, "channels": 2}


def test_channels_none_when_absent():
    vp8 = parse_sdp_codecs(AUDIO_VIDEO)[1]["codecs"][0]
    assert vp8 == {"pt": 96, "name": "VP8", "clock": 90000, "channels": None}


def test_pt_and_clock_are_ints():
    c = parse_sdp_codecs(AUDIO_VIDEO)[0]["codecs"][0]
    assert type(c["pt"]) is int and type(c["clock"]) is int and type(c["channels"]) is int


@pytest.mark.parametrize(
    "pt,name",
    [(0, "PCMU"), (8, "PCMA"), (9, "G722")],
)
def test_static_payload_types_without_rtpmap(pt, name):
    res = parse_sdp_codecs(sdp(f"m=audio 5004 RTP/AVP {pt}"))
    assert res[0]["codecs"] == [{"pt": pt, "name": name, "clock": 8000, "channels": None}]


def test_static_pt_without_rtpmap_mixed_with_dynamic():
    res = parse_sdp_codecs(sdp("m=audio 9 RTP/AVP 111 0", "a=rtpmap:111 opus/48000/2"))
    assert res[0]["codecs"] == [
        {"pt": 111, "name": "opus", "clock": 48000, "channels": 2},
        {"pt": 0, "name": "PCMU", "clock": 8000, "channels": None},
    ]


def test_explicit_rtpmap_for_static_pt_is_used():
    res = parse_sdp_codecs(sdp("m=audio 9 RTP/AVP 0", "a=rtpmap:0 PCMU/8000"))
    assert res[0]["codecs"] == [{"pt": 0, "name": "PCMU", "clock": 8000, "channels": None}]


def test_rtpmap_scoped_to_its_media_section():
    s = sdp(
        "m=audio 9 RTP/AVP 96",
        "a=rtpmap:96 opus/48000/2",
        "m=video 9 RTP/AVP 96",
        "a=rtpmap:96 VP8/90000",
    )
    res = parse_sdp_codecs(s)
    assert res[0]["codecs"][0]["name"] == "opus"
    assert res[1]["codecs"][0]["name"] == "VP8"
    assert res[1]["codecs"][0]["clock"] == 90000


def test_rtpmap_for_pt_not_on_mline_is_not_listed():
    s = sdp("m=video 9 RTP/AVP 96", "a=rtpmap:96 VP8/90000", "a=rtpmap:97 H264/90000")
    assert [c["pt"] for c in parse_sdp_codecs(s)[0]["codecs"]] == [96]


def test_rtpmap_in_other_section_does_not_leak_to_static_default():
    # audio section declares nothing for PT 8 -> static table, not the video section
    s = sdp("m=audio 9 RTP/AVP 8", "m=video 9 RTP/AVP 96", "a=rtpmap:96 VP8/90000")
    res = parse_sdp_codecs(s)
    assert res[0]["codecs"] == [{"pt": 8, "name": "PCMA", "clock": 8000, "channels": None}]


@pytest.mark.parametrize("eol", ["\r\n", "\n"])
def test_line_endings(eol):
    s = sdp(
        "m=audio 9 RTP/AVP 111 9",
        "a=rtpmap:111 opus/48000/2",
        eol=eol,
    )
    res = parse_sdp_codecs(s)
    assert res[0]["codecs"][0] == {"pt": 111, "name": "opus", "clock": 48000, "channels": 2}
    assert res[0]["codecs"][1]["name"] == "G722"


def test_crlf_and_lf_give_same_result():
    assert parse_sdp_codecs(AUDIO_VIDEO) == parse_sdp_codecs(AUDIO_VIDEO.replace("\r\n", "\n"))


def test_no_trailing_newline():
    s = sdp("m=audio 9 RTP/AVP 111", "a=rtpmap:111 opus/48000/2").rstrip("\r\n")
    assert parse_sdp_codecs(s)[0]["codecs"][0]["name"] == "opus"


def test_no_media_sections_returns_empty_list():
    assert parse_sdp_codecs(sdp()) == []


def test_other_attributes_ignored():
    s = sdp(
        "m=video 9 RTP/AVP 96",
        "a=rtcp-fb:96 nack",
        "a=fmtp:96 profile-level-id=42e01f",
        "a=rtpmap:96 H264/90000",
        "a=sendrecv",
    )
    assert parse_sdp_codecs(s)[0]["codecs"] == [
        {"pt": 96, "name": "H264", "clock": 90000, "channels": None}
    ]


def test_three_sections_keep_order():
    s = sdp(
        "m=audio 9 RTP/AVP 0",
        "m=video 9 RTP/AVP 96",
        "a=rtpmap:96 VP8/90000",
        "m=audio 9 RTP/AVP 8",
    )
    res = parse_sdp_codecs(s)
    assert [m["media"] for m in res] == ["audio", "video", "audio"]
    assert res[2]["codecs"][0]["name"] == "PCMA"
