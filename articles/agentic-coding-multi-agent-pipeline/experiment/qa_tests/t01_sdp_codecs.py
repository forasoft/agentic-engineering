def _c(pt, name, clock, ch=None):
    return {"pt": pt, "name": name, "clock": clock, "channels": ch}


def _check(f, label, sdp, expected):
    got = f(sdp)
    if got != expected:
        raise AssertionError("%s: expected %r, got %r" % (label, expected, got))


def run(f):
    hdr = "v=0\r\no=- 1 2 IN IP4 127.0.0.1\r\ns=-\r\nt=0 0\r\n"

    # 1. single audio, dynamic opus with channels
    _check(f, "opus", hdr +
           "m=audio 9 UDP/TLS/RTP/SAVPF 111\r\nc=IN IP4 0.0.0.0\r\n"
           "a=rtpmap:111 opus/48000/2\r\na=fmtp:111 minptime=10\r\n",
           [{"media": "audio", "port": 9, "codecs": [_c(111, "opus", 48000, 2)]}])

    # 2. video, no channels -> None
    _check(f, "video", hdr +
           "m=video 50000 UDP/TLS/RTP/SAVPF 96 97\r\n"
           "a=rtpmap:96 VP8/90000\r\na=rtcp-fb:96 nack\r\na=rtpmap:97 H264/90000\r\n",
           [{"media": "video", "port": 50000,
             "codecs": [_c(96, "VP8", 90000), _c(97, "H264", 90000)]}])

    # 3. static PTs without rtpmap, order from m-line
    _check(f, "static", hdr + "m=audio 4000 RTP/AVP 9 0 8\r\n",
           [{"media": "audio", "port": 4000, "codecs": [
               _c(9, "G722", 8000), _c(0, "PCMU", 8000), _c(8, "PCMA", 8000)]}])

    # 4. m-line order wins over rtpmap order
    _check(f, "order", hdr +
           "m=audio 9 RTP/AVP 111 0 103\r\n"
           "a=rtpmap:103 ISAC/16000\r\na=rtpmap:111 opus/48000/2\r\n",
           [{"media": "audio", "port": 9, "codecs": [
               _c(111, "opus", 48000, 2), _c(0, "PCMU", 8000), _c(103, "ISAC", 16000)]}])

    # 5. same PT number in different sections maps per section; two m-lines
    _check(f, "sections", hdr +
           "m=audio 9 RTP/AVP 96\r\na=rtpmap:96 opus/48000/2\r\n"
           "m=video 9 RTP/AVP 96\r\na=rtpmap:96 VP9/90000\r\n",
           [{"media": "audio", "port": 9, "codecs": [_c(96, "opus", 48000, 2)]},
            {"media": "video", "port": 9, "codecs": [_c(96, "VP9", 90000)]}])

    # 6. LF-only endings
    _check(f, "lf", "v=0\ns=-\nm=audio 5004 RTP/AVP 0 101\na=rtpmap:101 telephone-event/8000\n",
           [{"media": "audio", "port": 5004, "codecs": [
               _c(0, "PCMU", 8000), _c(101, "telephone-event", 8000)]}])

    # 7. rtpmap for a PT not on the m-line is ignored; mixed endings; PCMA w/ explicit channels
    _check(f, "ignore-extra", "v=0\r\nm=audio 9 RTP/AVP 8\na=rtpmap:8 PCMA/8000/1\r\n"
           "a=rtpmap:99 foo/8000\r\n",
           [{"media": "audio", "port": 9, "codecs": [_c(8, "PCMA", 8000, 1)]}])

    # 8. no m-lines
    _check(f, "empty", hdr, [])

    # 9. rtpmap in first section must not leak into second (static fallback applies)
    _check(f, "no-leak", hdr +
           "m=audio 9 RTP/AVP 111\r\na=rtpmap:111 opus/48000/2\r\n"
           "m=audio 7 RTP/AVP 0 111\r\na=rtpmap:111 red/48000/2\r\n",
           [{"media": "audio", "port": 9, "codecs": [_c(111, "opus", 48000, 2)]},
            {"media": "audio", "port": 7, "codecs": [
                _c(0, "PCMU", 8000), _c(111, "red", 48000, 2)]}])
