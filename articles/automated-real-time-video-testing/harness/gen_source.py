#!/usr/bin/env python3
"""Generate the reference test clip for media-content tests.
640x360 @30 fps, 48 kHz mono, DURATION seconds.
Video: moving texture + 24-bit frame-number barcode (top strip) + flash square
(bottom-right, white for frames n%30 in 0..2). Audio: 300 Hz bed at -30 dBFS,
1 kHz beep (-6 dBFS, 50 ms) starting exactly at every whole second.
Flash on frame k*30 and beep at k seconds are the A/V sync marker pair."""
import numpy as np, subprocess, sys, wave, os
W, H, FPS, SR = 640, 360, 30, 48000
DUR = int(sys.argv[2]) if len(sys.argv) > 2 else 40
out = sys.argv[1] if len(sys.argv) > 1 else "ref.mkv"
BITS, BW, BH, X0 = 24, 24, 24, 8          # barcode: 24 bits, 24 px wide each, 24 px high
def barcode(fr, n):
    # guard: black,white,black then 24 bits MSB first; white=1
    fr[0:BH+8, :, :] = 40
    x = X0
    for g in (0, 255, 0):
        fr[4:4+BH, x:x+BW//2, :] = g; x += BW//2
    for b in range(BITS - 1, -1, -1):
        fr[4:4+BH, x:x+BW, :] = 255 if (n >> b) & 1 else 0; x += BW
yy, xx = np.mgrid[0:H, 0:W]
rng = np.random.default_rng(7)
tex = (rng.random((H, W + 400)) * 60).astype(np.float32)
wav = out.rsplit(".", 1)[0] + "_audio.wav"
t = np.arange(DUR * SR) / SR
a = 10 ** (-30 / 20) * np.sin(2 * np.pi * 300 * t)
for k in range(DUR):
    s = k * SR; e = s + int(0.05 * SR)
    a[s:e] = 10 ** (-6 / 20) * np.sin(2 * np.pi * 1000 * t[s:e])
with wave.open(wav, "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((a * 32767).astype("<i2").tobytes())
p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
     "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-crf", "10",
     "-preset", "veryfast", "-g", "30", "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", out], stdin=subprocess.PIPE)
for n in range(DUR * FPS):
    off = (n * 4) % 400
    base = 80 + 40 * np.sin((xx + n * 3) / 37.0) + 30 * np.cos((yy - n * 2) / 23.0)
    g = (base + tex[:, off:off + W]).clip(0, 255).astype(np.uint8)
    fr = np.stack([g, (g * 0.9).astype(np.uint8), (g * 0.7 + 30).clip(0, 255).astype(np.uint8)], -1)
    # moving box so motion is obvious
    bx = int((n * 6) % (W - 80)); fr[150:230, bx:bx + 80] = (200, 60, 60)
    fr[H - 70:H - 10, W - 70:W - 10] = 255 if n % FPS < 3 else 20
    barcode(fr, n)
    p.stdin.write(fr.tobytes())
p.stdin.close(); p.wait()
print("wrote", out, DUR * FPS, "frames")
