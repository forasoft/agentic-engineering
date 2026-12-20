import pytest

from sdp_codecs import parse_sdp_codecs


def sdp(*lines, eol="\r\n"):
    return eol.join(("v=0", "o=- 1 1 IN IP4 127.0.0.1", "s=-", "t=0 0") + lines) + eol


def codec(pt, name, clock, channels=None):
    return {"pt": pt, "name": name, "clock": clock, "channels": channels}


def test_audio_and_video_sections_in_order():
    text = sdp(
        "m=audio 9 UDP/TLS/RTP/SAVPF 111",
        "a=rtpmap:111 opus/48000/2",
        "m=video 9 UDP/TLS/RTP/SAVPF 96 97",
        "a=rtpmap:96 VP8/90000",
        "a=rtpmap:97 H264/90000",
    )
    assert parse_sdp_codecs(text) == [
        {"media": "audio", "port": 9, "codecs": [codec(111, "opus", 48000, 2)]},
        {"media": "video", "port": 9,
         "codecs": [codec(96, "VP8", 90000), codec(97, "H264", 90000)]},
    ]


def test_codec_order_follows_mline_not_rtpmap_order():
    text = sdp(
        "m=video 9 RTP/AVP 98 96 97",
        "a=rtpmap:96 VP8/90000",
        "a=rtpmap:97 H264/90000",
        "a=rtpmap:98 VP9/90000",
    )
    [m] = parse_sdp_codecs(text)
    assert [c["pt"] for c in m["codecs"]] == [98, 96, 97]
    assert [c["name"] for c in m["codecs"]] == ["VP9", "VP8", "H264"]


def test_channels_none_when_absent_and_int_when_present():
    text = sdp(
        "m=audio 9 RTP/AVP 111 112",
        "a=rtpmap:111 opus/48000/2",
        "a=rtpmap:112 telephone-event/8000",
    )
    [m] = parse_sdp_codecs(text)
    assert m["codecs"][0]["channels"] == 2
    assert isinstance(m["codecs"][0]["channels"], int)
    assert m["codecs"][1]["channels"] is None
    assert m["codecs"][1]["clock"] == 8000


@pytest.mark.parametrize(
    "pt,name",
    [(0, "PCMU"), (8, "PCMA"), (9, "G722")],
)
def test_static_payload_types_without_rtpmap(pt, name):
    [m] = parse_sdp_codecs(sdp(f"m=audio 5004 RTP/AVP {pt}"))
    assert m["codecs"] == [codec(pt, name, 8000, None)]
    assert m["port"] == 5004


def test_static_and_dynamic_mixed_on_one_mline():
    text = sdp("m=audio 9 RTP/AVP 111 0 8", "a=rtpmap:111 opus/48000/2")
    [m] = parse_sdp_codecs(text)
    assert m["codecs"] == [
        codec(111, "opus", 48000, 2),
        codec(0, "PCMU", 8000),
        codec(8, "PCMA", 8000),
    ]


def test_explicit_rtpmap_for_static_pt_is_used():
    text = sdp("m=audio 9 RTP/AVP 0", "a=rtpmap:0 PCMU/8000")
    [m] = parse_sdp_codecs(text)
    assert m["codecs"] == [codec(0, "PCMU", 8000)]


def test_rtpmap_belongs_to_its_own_section():
    # Same dynamic PT number used in both sections with different meanings.
    text = sdp(
        "m=audio 9 RTP/AVP 96",
        "a=rtpmap:96 opus/48000/2",
        "m=video 9 RTP/AVP 96",
        "a=rtpmap:96 VP8/90000",
    )
    audio, video = parse_sdp_codecs(text)
    assert audio["codecs"] == [codec(96, "opus", 48000, 2)]
    assert video["codecs"] == [codec(96, "VP8", 90000)]


def test_rtpmap_of_other_section_not_leaked_to_static_pt():
    text = sdp(
        "m=audio 9 RTP/AVP 111",
        "a=rtpmap:111 opus/48000/2",
        "m=audio 9 RTP/AVP 0",
    )
    first, second = parse_sdp_codecs(text)
    assert first["codecs"] == [codec(111, "opus", 48000, 2)]
    assert second["codecs"] == [codec(0, "PCMU", 8000)]


def test_lf_only_line_endings():
    text = sdp("m=audio 9 RTP/AVP 111", "a=rtpmap:111 opus/48000/2", eol="\n")
    assert parse_sdp_codecs(text) == [
        {"media": "audio", "port": 9, "codecs": [codec(111, "opus", 48000, 2)]}
    ]


def test_crlf_and_lf_give_same_result():
    lines = ("m=video 9 RTP/AVP 96", "a=rtpmap:96 VP8/90000", "a=fmtp:96 x=1")
    assert parse_sdp_codecs(sdp(*lines, eol="\r\n")) == parse_sdp_codecs(sdp(*lines, eol="\n"))


def test_no_trailing_newline():
    text = "v=0\r\nm=audio 9 RTP/AVP 0"
    assert parse_sdp_codecs(text)[0]["codecs"] == [codec(0, "PCMU", 8000)]


def test_port_is_int():
    [m] = parse_sdp_codecs(sdp("m=video 49170 RTP/AVP 96", "a=rtpmap:96 VP8/90000"))
    assert m["port"] == 49170 and isinstance(m["port"], int)
    assert isinstance(m["codecs"][0]["pt"], int)
    assert isinstance(m["codecs"][0]["clock"], int)


def test_port_zero_rejected_section_still_listed():
    [m] = parse_sdp_codecs(sdp("m=video 0 RTP/AVP 96", "a=rtpmap:96 VP8/90000"))
    assert m["port"] == 0


def test_other_attributes_ignored():
    text = sdp(
        "m=video 9 RTP/AVP 96",
        "a=mid:0",
        "a=rtcp-fb:96 nack",
        "a=fmtp:96 profile-id=0",
        "a=rtpmap:96 VP8/90000",
        "a=sendrecv",
    )
    [m] = parse_sdp_codecs(text)
    assert m["codecs"] == [codec(96, "VP8", 90000)]


def test_session_level_lines_before_first_mline_do_not_create_sections():
    assert parse_sdp_codecs(sdp()) == []


def test_media_types_preserved():
    text = sdp(
        "m=audio 9 RTP/AVP 0",
        "m=video 9 RTP/AVP 96",
        "a=rtpmap:96 VP8/90000",
        "m=application 9 UDP/DTLS/SCTP webrtc-datachannel",
    )
    result = parse_sdp_codecs(text)
    assert [m["media"] for m in result[:2]] == ["audio", "video"]
    assert len(result) == 3
    assert result[2]["media"] == "application"
