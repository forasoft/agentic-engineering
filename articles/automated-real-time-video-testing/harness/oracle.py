#!/usr/bin/env python3
"""Reference measurements (our oracle, not the agents' detectors): per-frame barcode,
arrival latency, flash/beep offsets, silence, SSIM per second. Prints a JSON summary."""
import numpy as np, subprocess, sys, json, bisect, csv, os
W, H, FPS, SR = 640, 360, 30, 48000
cap, ref = sys.argv[1], sys.argv[2]
def frames(path):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-map", "0:v", "-f", "rawvideo", "-pix_fmt", "gray", "-vsync", "passthrough", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, H, W)
def code(g):
    x = 8 + 36; n = 0
    for b in range(24):
        n = (n << 1) | (1 if g[16, x + b * 24 + 12] > 128 else 0)
    ok = g[16, 8 + 6] < 80 and g[16, 8 + 18] > 170
    return n if ok else -1
F = frames(cap); R = frames(ref)
pk = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "frame=pts_time,pkt_pos", "-of", "csv=p=0", cap], capture_output=True, text=True).stdout.split()
pts = [float(l.split(",")[0]) if l.split(",")[0] != "N/A" else float("nan") for l in pk]; pos = [int(l.split(",")[1]) if l.split(",")[1] not in ("", "N/A") else -1 for l in pk]
nums = np.array([code(g) for g in F])
out = {"frames": int(len(F)), "bad_codes": int((nums < 0).sum())}
# freeze: identical consecutive frames (ignore barcode strip)
diff = np.array([np.abs(F[i, 40:].astype(int) - F[i-1, 40:]).mean() for i in range(1, len(F))])
run = mx = 0
for d in diff:
    run = run + 1 if d < 0.5 else 0; mx = max(mx, run)
out["longest_static_s"] = round(mx / FPS, 3)
out["black_frames"] = int((F[:, 40:].mean(axis=(1, 2)) < 20).sum())
u = [n for n in nums if n >= 0]
out["max_code_jump"] = int(max(np.diff(u))) if len(u) > 1 else None
# unique frames per 1-s window
uniq = [len(set(nums[i:i+FPS])) for i in range(0, len(nums) - FPS, FPS)]
out["min_unique_per_s"] = int(min(uniq))
# SSIM-ish via per-second PSNR vs ref aligned by code (cheap stand-in)
ps = []
for i, n in enumerate(nums):
    if 0 <= n < len(R):
        m = ((F[i, 40:].astype(float) - R[n, 40:]) ** 2).mean(); ps.append(10 * np.log10(255**2 / max(m, 1e-3)))
ps = np.array(ps); out["psnr_min_1s"] = round(float(min(ps[i:i+FPS].mean() for i in range(0, len(ps) - FPS, FPS))), 2)
out["psnr_median"] = round(float(np.median(ps)), 2)
# A/V: flash onsets (first frame of each second with white square) vs beep onsets
au = np.frombuffer(subprocess.run(["ffmpeg", "-loglevel", "error", "-i", cap, "-map", "0:a", "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"], capture_output=True).stdout, "<i2").astype(float) / 32768
a_start = float(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "frame=pts_time", "-read_intervals", "%+#1", "-of", "csv=p=0", cap], capture_output=True, text=True).stdout.split()[0])
flash = F[:, H-60:H-20, W-60:W-20].mean(axis=(1, 2)) > 150
fon = [pts[i] for i in range(1, len(F)) if flash[i] and not flash[i-1]]
env = np.abs(au); hop = SR // 1000
e = np.array([env[i:i+hop].max() for i in range(0, len(env) - hop, hop)])
bon = []; i = 0
while i < len(e):
    if e[i] > 0.3: bon.append(a_start + i / 1000); i += 500
    else: i += 1
offs = []
for f in fon:
    j = bisect.bisect_left(bon, f - 0.5)
    c = [b for b in bon[j:j+3] if abs(b - f) < 0.5]
    if c: offs.append(round((min(c, key=lambda b: abs(b - f)) - f) * 1000, 1))
out["av_offset_ms_first_last_minmax"] = [offs[0], offs[-1], min(offs), max(offs)] if offs else None
# silence >= 200 ms below -50 dBFS
q = e < 10 ** (-50/20); run = mx = 0
for v in q:
    run = run + 1 if v else 0; mx = max(mx, run)
out["longest_silence_ms"] = mx
an = os.path.join(os.path.dirname(cap), "anchor.json")
if os.path.exists(an):
    SL = {int(r[0]): float(r[1]) for r in list(csv.reader(open(os.path.join(os.path.dirname(cap), "send_log.csv"))))[1:]}
    rows = list(csv.reader(open(os.path.join(os.path.dirname(cap), "capture_arrivals.csv"))))[1:]
    offsets = [int(r[0]) for r in rows]; arr = [float(r[1]) for r in rows]
    lat = []
    for i, n in enumerate(nums):
        if n < 0 or pos[i] < 0: continue
        k = bisect.bisect_right(offsets, pos[i]) - 1
        lat.append((n, (arr[k] - SL[n]) * 1000))
    L = np.array([l for _, l in lat])
    out["latency_ms_p50_p95_max"] = [round(float(np.percentile(L, 50)), 1), round(float(np.percentile(L, 95)), 1), round(float(L.max()), 1)]
    first = [l for n, l in lat if n < 10 * FPS]; last = [l for n, l in lat if n >= len(R) - 10 * FPS]
    out["latency_growth_ms"] = round(float(np.median(last) - np.median(first)), 1) if first and last else None
print(json.dumps(out))
