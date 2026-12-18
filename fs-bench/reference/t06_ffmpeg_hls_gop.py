def fix_hls_command(args, fps, segment_seconds):
    gop = str(fps * segment_seconds)
    want = {"-g": gop, "-keyint_min": gop, "-sc_threshold": "0", "-hls_time": str(segment_seconds)}
    out = list(args[:-1])
    seen = set()
    i = 0
    while i < len(out):
        if out[i] in want and i + 1 < len(out):
            out[i + 1] = want[out[i]]
            seen.add(out[i])
            i += 2
        else:
            i += 1
    for k in ("-g", "-keyint_min", "-sc_threshold", "-hls_time"):
        if k not in seen:
            out += [k, want[k]]
    return out + [args[-1]]
