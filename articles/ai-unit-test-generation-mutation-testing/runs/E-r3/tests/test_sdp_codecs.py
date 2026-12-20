import pytest
from hypothesis import given, strategies as st

from sdp_codecs import parse_sdp_codecs

CHROME_OFFER = """v=0
o=- 4611731400430051336 2 IN IP4 127.0.0.1
s=-
t=0 0
a=group:BUNDLE 0 1 2
m=audio 9 UDP/TLS/RTP/SAVPF 111 63 9 0 8 13 110 126
c=IN IP4 0.0.0.0
a=rtcp:9 IN IP4 0.0.0.0
a=mid:0
a=rtpmap:111 opus/48000/2
a=fmtp:111 minptime=10;useinbandfec=1
a=rtpmap:63 red/48000/2
a=rtpmap:9 G722/8000
a=rtpmap:0 PCMU/8000
a=rtpmap:8 PCMA/8000
a=rtpmap:13 CN/8000
a=rtpmap:110 telephone-event/48000
a=rtpmap:126 telephone-event/8000
m=video 9 UDP/TLS/RTP/SAVPF 96 97 102
c=IN IP4 0.0.0.0
a=mid:1
a=rtpmap:96 VP8/90000
a=rtcp-fb:96 nack
a=rtpmap:97 rtx/90000
a=fmtp:97 apt=96
a=rtpmap:102 H264/90000
m=application 9 UDP/DTLS/SCTP webrtc-datachannel
a=mid:2
a=sctp-port:5000
"""


def codec(pt, name, clock, channels=None):
    return {"pt": pt, "name": name, "clock": clock, "channels": channels}


def test_full_browser_offer():
    res = parse_sdp_codecs(CHROME_OFFER)
    assert [m["media"] for m in res] == ["audio", "video", "application"]
    assert all(m["port"] == 9 for m in res)
    assert res[0]["codecs"] == [
        codec(111, "opus", 48000, 2),
        codec(63, "red", 48000, 2),
        codec(9, "G722", 8000),
        codec(0, "PCMU", 8000),
        codec(8, "PCMA", 8000),
        codec(13, "CN", 8000),
        codec(110, "telephone-event", 48000),
        codec(126, "telephone-event", 8000),
    ]
    assert res[1]["codecs"] == [
        codec(96, "VP8", 90000),
        codec(97, "rtx", 90000),
        codec(102, "H264", 90000),
    ]


def test_data_channel_section_has_no_codecs():
    res = parse_sdp_codecs(CHROME_OFFER)
    assert res[2] == {"media": "application", "port": 9, "codecs": []}


def test_crlf_and_lf_give_same_result():
    assert parse_sdp_codecs(CHROME_OFFER.replace("\n", "\r\n")) == parse_sdp_codecs(CHROME_OFFER)


def test_mixed_line_endings_and_no_trailing_newline():
    sdp = "v=0\r\nm=audio 5004 RTP/AVP 111\na=rtpmap:111 opus/48000/2"
    assert parse_sdp_codecs(sdp) == [
        {"media": "audio", "port": 5004, "codecs": [codec(111, "opus", 48000, 2)]}
    ]


def test_types_of_fields():
    res = parse_sdp_codecs(CHROME_OFFER)
    for m in res:
        assert isinstance(m["port"], int)
        for c in m["codecs"]:
            assert isinstance(c["pt"], int)
            assert isinstance(c["clock"], int)
            assert c["channels"] is None or isinstance(c["channels"], int)


@pytest.mark.parametrize(
    "pt,name",
    [(0, "PCMU"), (8, "PCMA"), (9, "G722")],
)
def test_static_payload_without_rtpmap_uses_rfc3551(pt, name):
    res = parse_sdp_codecs("v=0\nm=audio 4000 RTP/AVP %d\n" % pt)
    assert res[0]["codecs"] == [codec(pt, name, 8000, None)]


def test_static_payloads_all_without_rtpmap_keep_mline_order():
    res = parse_sdp_codecs("m=audio 4000 RTP/AVP 9 8 0\n")
    assert [c["name"] for c in res[0]["codecs"]] == ["G722", "PCMA", "PCMU"]


def test_explicit_rtpmap_overrides_static_table():
    # Weird but legal: an explicit rtpmap wins over the static default.
    res = parse_sdp_codecs("m=audio 4000 RTP/AVP 0\na=rtpmap:0 PCMU/16000/1\n")
    assert res[0]["codecs"] == [codec(0, "PCMU", 16000, 1)]


def test_channels_none_when_absent_and_int_when_present():
    sdp = "m=audio 1 RTP/AVP 96 97\na=rtpmap:96 L16/44100/2\na=rtpmap:97 L16/44100\n"
    cs = parse_sdp_codecs(sdp)[0]["codecs"]
    assert cs[0]["channels"] == 2
    assert cs[1]["channels"] is None


def test_codec_order_follows_mline_not_rtpmap_order():
    sdp = (
        "m=video 9 UDP/TLS/RTP/SAVPF 102 96\n"
        "a=rtpmap:96 VP8/90000\n"
        "a=rtpmap:102 H264/90000\n"
    )
    assert [c["pt"] for c in parse_sdp_codecs(sdp)[0]["codecs"]] == [102, 96]


def test_rtpmap_scoped_to_its_own_media_section():
    # PT 96 means different codecs in audio and video sections.
    sdp = (
        "v=0\n"
        "m=audio 9 RTP/AVP 96\n"
        "a=rtpmap:96 opus/48000/2\n"
        "m=video 9 RTP/AVP 96\n"
        "a=rtpmap:96 VP9/90000\n"
    )
    res = parse_sdp_codecs(sdp)
    assert res[0]["codecs"] == [codec(96, "opus", 48000, 2)]
    assert res[1]["codecs"] == [codec(96, "VP9", 90000)]


def test_rtpmap_of_later_section_does_not_leak_backwards():
    sdp = "m=audio 9 RTP/AVP 96\nm=video 9 RTP/AVP 97\na=rtpmap:96 opus/48000/2\n"
    res = parse_sdp_codecs(sdp)
    assert res[0]["codecs"][0]["name"] is None


def test_session_level_rtpmap_ignored():
    sdp = "v=0\na=rtpmap:96 opus/48000/2\nm=audio 9 RTP/AVP 96\n"
    assert parse_sdp_codecs(sdp)[0]["codecs"] == [codec(96, None, None, None)]


def test_port_with_number_of_ports():
    assert parse_sdp_codecs("m=video 49170/2 RTP/AVP 31\n")[0]["port"] == 49170


def test_port_zero_rejected_section_still_listed():
    res = parse_sdp_codecs("m=audio 0 RTP/AVP 0\n")
    assert res == [{"media": "audio", "port": 0, "codecs": [codec(0, "PCMU", 8000)]}]


def test_no_media_sections():
    assert parse_sdp_codecs("v=0\no=- 1 1 IN IP4 0.0.0.0\ns=-\nt=0 0\n") == []
    assert parse_sdp_codecs("") == []


def test_malformed_mline_raises():
    with pytest.raises(ValueError):
        parse_sdp_codecs("m=audio\n")


@given(
    st.lists(
        st.tuples(
            st.integers(96, 127),
            st.sampled_from(["opus", "VP8", "H264", "AV1", "red", "ulpfec"]),
            st.sampled_from([8000, 48000, 90000]),
            st.one_of(st.none(), st.integers(1, 8)),
        ),
        min_size=1,
        max_size=10,
        unique_by=lambda x: x[0],
    ),
    st.sampled_from(["\n", "\r\n"]),
)
def test_roundtrip_generated_sections(entries, eol):
    pts = " ".join(str(e[0]) for e in entries)
    lines = ["v=0", "m=video 9 UDP/TLS/RTP/SAVPF " + pts]
    for pt, name, clock, ch in reversed(entries):
        lines.append("a=rtpmap:%d %s/%d%s" % (pt, name, clock, "" if ch is None else "/%d" % ch))
    res = parse_sdp_codecs(eol.join(lines) + eol)
    assert res[0]["codecs"] == [codec(*e) for e in entries]
