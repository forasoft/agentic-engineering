import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from _common import main, eq

SDP = "\r\n".join([
    "v=0", "o=- 4611731400430051336 2 IN IP4 127.0.0.1", "s=-", "t=0 0",
    "a=group:BUNDLE 0 1",
    "m=audio 9 UDP/TLS/RTP/SAVPF 111 0 9 8",
    "c=IN IP4 0.0.0.0", "a=mid:0",
    "a=rtpmap:111 opus/48000/2", "a=fmtp:111 minptime=10;useinbandfec=1",
    "m=video 51234 UDP/TLS/RTP/SAVPF 96 97 102",
    "c=IN IP4 0.0.0.0", "a=mid:1",
    "a=rtpmap:96 VP8/90000", "a=rtpmap:97 rtx/90000", "a=fmtp:97 apt=96",
    "a=rtpmap:102 H264/90000", "",
])

WANT = [
    {"media": "audio", "port": 9, "codecs": [
        {"pt": 111, "name": "opus", "clock": 48000, "channels": 2},
        {"pt": 0, "name": "PCMU", "clock": 8000, "channels": None},
        {"pt": 9, "name": "G722", "clock": 8000, "channels": None},
        {"pt": 8, "name": "PCMA", "clock": 8000, "channels": None},
    ]},
    {"media": "video", "port": 51234, "codecs": [
        {"pt": 96, "name": "VP8", "clock": 90000, "channels": None},
        {"pt": 97, "name": "rtx", "clock": 90000, "channels": None},
        {"pt": 102, "name": "H264", "clock": 90000, "channels": None},
    ]},
]


def cases(f):
    eq(f(SDP), WANT, "CRLF offer")
    eq(f(SDP.replace("\r\n", "\n")), WANT, "LF offer")
    # rtpmap must not leak between sections: same PT number in two sections
    sdp2 = "\n".join(["v=0", "m=audio 5000 RTP/AVP 96", "a=rtpmap:96 opus/48000/2",
                      "m=video 5002 RTP/AVP 96", "a=rtpmap:96 VP9/90000", ""])
    eq(f(sdp2), [
        {"media": "audio", "port": 5000, "codecs": [{"pt": 96, "name": "opus", "clock": 48000, "channels": 2}]},
        {"media": "video", "port": 5002, "codecs": [{"pt": 96, "name": "VP9", "clock": 90000, "channels": None}]},
    ], "per-section rtpmap")


main("parse_sdp_codecs", cases)
