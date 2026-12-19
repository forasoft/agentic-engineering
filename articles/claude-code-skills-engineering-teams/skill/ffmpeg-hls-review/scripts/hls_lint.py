#!/usr/bin/env python3
"""hls_lint.py - static checks for an ffmpeg HLS ABR packaging command.

Usage:  python3 hls_lint.py <file-with-ffmpeg-command> [--fps 30]
Reads a shell script or a text file, finds the ffmpeg invocation, and prints
one line per finding: RULE-ID | severity | message. Exit code 1 if any ERROR.
Rules are generic (not tied to one command); they encode Apple HLS authoring
guidance and ffmpeg hls muxer behaviour. Checked 2026-12-19 on ffmpeg 6.1.
"""
import re, shlex, sys

def load_cmd(path):
    txt = open(path).read()
    txt = re.sub(r"\\\n", " ", txt)           # join continued lines
    for line in txt.splitlines():
        s = line.strip()
        if s.startswith("#") or "ffmpeg" not in s:
            continue
        s = s[s.index("ffmpeg"):]
        s = re.sub(r'"\$[A-Z_]+"|\$[A-Z_]+', "X", s)  # shell vars -> placeholder
        return shlex.split(s)
    sys.exit("no ffmpeg command found")

def opts(argv, name):
    """all values of an option, including per-stream forms like -b:v:0"""
    out = []
    for i, a in enumerate(argv[:-1]):
        if a == name or a.startswith(name + ":"):
            out.append((a, argv[i + 1]))
    return out

def main():
    path = sys.argv[1]
    fps = 30.0
    if "--fps" in sys.argv:
        fps = float(sys.argv[sys.argv.index("--fps") + 1])
    a = load_cmd(path)
    f = []
    def add(rule, sev, msg): f.append((rule, sev, msg))

    # video outputs: -map "[label]" in order, sizes from filter graph
    fc = " ".join(v for _, v in opts(a, "-filter_complex"))
    sizes = dict((lab, (int(w), int(h))) for w, h, lab in
                 re.findall(r"scale=(\d+):(\d+)[^\[;]*\[(\w+)\]", fc))
    vmaps = [v.strip("[]") for k, v in opts(a, "-map") if v.startswith("[")]
    amaps = [v for k, v in opts(a, "-map") if not v.startswith("[") and ("a" in v.split(":")[1:2] or v.endswith(":a") or v.startswith("a:") or ":a" in v)]
    nv, na = len(vmaps), len(amaps)

    # HLS-01 GOP vs segment length
    g = [int(v) for k, v in opts(a, "-g")]
    hls_time = [float(v) for k, v in opts(a, "-hls_time")]
    fkf = opts(a, "-force_key_frames")
    if hls_time:
        seg = hls_time[0] * fps
        if g and not fkf:
            for gv in g:
                if seg % gv:
                    add("HLS-01", "ERROR", f"-g {gv} does not divide segment length {hls_time[0]}s x {fps:g}fps = {seg:g} frames; segments will start mid-GOP and drift")
        if not g and not fkf:
            add("HLS-01", "ERROR", "no fixed keyframe interval (-g or -force_key_frames); segment boundaries will not align across renditions")
    # HLS-02 scene-cut keyframes
    sct = [v for k, v in opts(a, "-sc_threshold")]
    if not fkf and (not sct or any(v != "0" for v in sct)):
        add("HLS-02", "ERROR", "scene-cut detection is on (no -sc_threshold 0); extra keyframes differ per rendition and break aligned switching")
    # HLS-03 ladder monotonic
    br = {}
    for k, v in opts(a, "-b:v"):
        m = re.match(r"-b:v:(\d+)", k)
        if m:
            br[int(m.group(1))] = float(v.rstrip("kK")) * (1000 if v[-1] in "kK" else 1)
    rungs = []
    for i, lab in enumerate(vmaps):
        if lab in sizes and i in br:
            rungs.append((sizes[lab][0] * sizes[lab][1], br[i], lab))
    rs = sorted(rungs)
    if any(rs[j][1] > rs[j + 1][1] for j in range(len(rs) - 1)):
        add("HLS-03", "ERROR", "bitrate ladder is inverted: a larger resolution gets a lower bitrate than a smaller one: " +
            ", ".join(f"{s[2]}={int(s[1]/1000)}k" for s in rs))
    # HLS-04 VBV caps
    mr = {k for k, v in opts(a, "-maxrate")}
    if nv and len(mr) < nv and "-maxrate" not in mr:
        add("HLS-04", "WARN", f"{nv} video renditions but {len(mr)} -maxrate/-bufsize caps; peaks can exceed the BANDWIDTH a player plans for")
    # HLS-05 audio sample rates
    ars = {v for k, v in opts(a, "-ar")}
    if len(ars) > 1:
        add("HLS-05", "ERROR", f"audio renditions use different sample rates {sorted(ars)}; switching variants causes clicks or resampler errors")
    # HLS-06 var_stream_map references
    vsm = [v for k, v in opts(a, "-var_stream_map")]
    if vsm:
        for grp in vsm[0].split():
            for ref in grp.split(","):
                m = re.match(r"([va]):(\d+)", ref)
                if m:
                    kind, idx = m.group(1), int(m.group(2))
                    have = nv if kind == "v" else na
                    if idx >= have:
                        add("HLS-06", "ERROR", f"-var_stream_map references {ref} but only {have} {kind}-streams are mapped; ffmpeg will refuse to run")
        segf = [v for k, v in opts(a, "-hls_segment_filename")]
        if segf and "%v" not in segf[0]:
            add("HLS-07", "ERROR", "-hls_segment_filename has no %v; with several variants ffmpeg 6.1 refuses to run (\"%v is expected\"), and without that check they would share segment names")
        if not opts(a, "-master_pl_name"):
            add("HLS-08", "ERROR", "no -master_pl_name; players get per-variant playlists but no multivariant (master) playlist to start from")
    flags = " ".join(v for k, v in opts(a, "-hls_flags"))
    if "independent_segments" not in flags:
        add("HLS-09", "INFO", "consider -hls_flags independent_segments once every segment starts with a keyframe")
    for r in f:
        print(" | ".join(r))
    if not f:
        print("OK | no findings")
    sys.exit(1 if any(s == "ERROR" for _, s, _ in f) else 0)

if __name__ == "__main__":
    main()
