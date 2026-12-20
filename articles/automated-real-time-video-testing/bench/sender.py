#!/usr/bin/env python3
"""Live sender: plays the reference clip in real time like a camera would. Each
frame is handed to a real-time encoder (x264 ultrafast/zerolatency + Opus, MPEG-TS
over UDP) at its scheduled wallclock time; the handoff time per frame number is
logged to send_log.csv. usage: sender.py ref.mkv port outdir"""
import subprocess, sys, time, numpy as np
ref, port, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
W, H, FPS = 640, 360, 30; FB = W * H * 3
dec = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", ref, "-map", "0:v", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
enc = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
    "-thread_queue_size", "64", "-i", "-", "-re", "-i", ref, "-map", "0:v", "-map", "1:a",
    "-c:v", "libx264", "-preset", "ultrafast", "-tune", "zerolatency", "-b:v", "1200k", "-maxrate", "1200k", "-bufsize", "200k",
    "-g", "30", "-pix_fmt", "yuv420p", "-c:a", "libopus", "-b:a", "48k", "-frame_duration", "20", "-application", "voip",
    "-f", "mpegts", "-muxdelay", "0", "-muxpreload", "0", f"udp://127.0.0.1:{port}?pkt_size=1316"], stdin=subprocess.PIPE)
log = open(out + "/send_log.csv", "w"); log.write("frame,handoff_wallclock\n")
t0 = None; n = 0
while True:
    b = dec.stdout.read(FB)
    if len(b) < FB: break
    if t0 is None: t0 = time.time() + 0.2
    due = t0 + n / FPS
    while (d := due - time.time()) > 0: time.sleep(min(d, 0.005))
    now = time.time(); enc.stdin.write(b); enc.stdin.flush()
    log.write(f"{n},{now:.6f}\n"); n += 1
enc.stdin.close(); enc.wait(); log.close()
