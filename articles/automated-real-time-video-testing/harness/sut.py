#!/usr/bin/env python3
"""File-based system under test: decodes the reference clip, applies one defect
profile (simulating a bug in the media path), then encodes the way a call would
(H.264 1.2 Mbit/s veryfast, Opus 48 kbit/s) into capture.mkv.
usage: sut.py ref.mkv capture.mkv <profile>"""
import numpy as np, subprocess, sys, wave
W, H, FPS, SR = 640, 360, 30, 48000
ref, cap, prof = sys.argv[1], sys.argv[2], sys.argv[3]
raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", ref, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                     capture_output=True).stdout
fr = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)
au = np.frombuffer(subprocess.run(["ffmpeg", "-loglevel", "error", "-i", ref, "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"],
                   capture_output=True).stdout, "<i2").astype(np.float32)
N = len(fr); idx = np.arange(N); black = np.zeros(N, bool); low = np.zeros(N, bool)
def sec(s): return int(round(s * FPS))
if prof == "freeze":        idx[sec(10):sec(12)] = sec(10) - 1             # 2.0 s frozen picture
elif prof == "black":       black[sec(18):sec(19)] = True                   # 1.0 s black
elif prof == "fps_drop":    idx[sec(33):sec(37)] = (idx[sec(33):sec(37)] // 3) * 3   # 10 fps for 4 s
elif prof == "quality_drop": low[sec(23):sec(31)] = True                   # 8 s at a 160x90 layer
if prof == "av_lead120":    au = np.concatenate([au[int(0.120*SR):], np.zeros(int(0.120*SR), np.float32)])
elif prof == "av_lag40":    au = np.concatenate([np.zeros(int(0.040*SR), np.float32), au[:-int(0.040*SR)]])
elif prof == "av_drift":    # audio clock 0.4% slow: starts in sync, ~160 ms late at 40 s
    t = np.arange(len(au)) / 1.004; au = np.interp(t, np.arange(len(au)), au).astype(np.float32)
elif prof == "audio_dropout": au[int(25.0*SR):int(25.8*SR)] = 0             # 0.8 s silence
wav = cap.rsplit(".", 1)[0] + "_in.wav"
with wave.open(wav, "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(au.clip(-32768, 32767).astype("<i2").tobytes())
p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
     "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "veryfast", "-b:v", "1200k", "-maxrate", "1200k",
     "-bufsize", "600k", "-g", "60", "-pix_fmt", "yuv420p", "-c:a", "libopus", "-b:a", "48k", "-shortest", cap], stdin=subprocess.PIPE)
from PIL import Image
for i in range(N):
    f = fr[idx[i]]
    if black[i]: f = np.full_like(f, 16)
    elif low[i]:
        f = np.asarray(Image.fromarray(f).resize((160, 90), Image.BILINEAR).resize((W, H), Image.BILINEAR))
    p.stdin.write(np.ascontiguousarray(f).tobytes())
p.stdin.close(); p.wait()
import os; os.remove(wav)
print(prof, "->", cap)
