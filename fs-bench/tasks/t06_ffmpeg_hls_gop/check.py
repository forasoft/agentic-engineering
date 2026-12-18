import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from _common import main, eq, close

BASE = ["ffmpeg", "-i", "rtmp://in/live/key", "-c:v", "libx264", "-preset", "veryfast", "-b:v", "3000k",
        "-g", "60", "-c:a", "aac", "-f", "hls", "-hls_time", "4", "-hls_list_size", "6", "out/index.m3u8"]


def opts(argv):
    d = {}
    for i, a in enumerate(argv[:-1]):
        if a.startswith("-") and i + 1 < len(argv):
            d.setdefault(a, []).append(argv[i + 1])
    return d


def cases(f):
    for fps, seg in ((30, 6), (25, 4)):
        out = f(list(BASE), fps, seg)
        assert isinstance(out, list) and all(isinstance(x, str) for x in out), "must return a list of strings"
        eq(out[0], "ffmpeg", "argv[0]")
        eq(out[-1], "out/index.m3u8", "output path last")
        o = opts(out)
        for k, v in (("-g", str(fps * seg)), ("-keyint_min", str(fps * seg)), ("-sc_threshold", "0"), ("-hls_time", str(seg))):
            eq(o.get(k), [v], "%s (fps=%d, seg=%d)" % (k, fps, seg))
        # everything else preserved in the same order
        def strip(argv):
            res, skip = [], False
            for a in argv:
                if skip:
                    skip = False
                    continue
                if a in ("-g", "-keyint_min", "-sc_threshold", "-hls_time"):
                    skip = True
                    continue
                res.append(a)
            return res
        eq(strip(out), strip(BASE), "other arguments unchanged")
        assert out.index("-i") < out.index("-c:v"), "input stays before encoder options"


main("fix_hls_command", cases)
