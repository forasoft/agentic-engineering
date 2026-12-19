#!/usr/bin/env bash
# Generates the four test files used by bench.py (synthetic, no copyrighted media).
set -euo pipefail
mkdir -p samples && cd samples
ffmpeg -v error -y -f lavfi -i testsrc2=size=1920x1080:rate=30 -f lavfi -i sine=f=440:sample_rate=48000 \
  -t 10 -c:v libx264 -preset veryfast -c:a aac -shortest lecture_1080p.mp4
ffmpeg -v error -y -f lavfi -i testsrc2=size=1280x720:rate=25 -t 6 -c:v libvpx-vp9 -b:v 800k -deadline realtime clip_720p.webm
ffmpeg -v error -y -f lavfi -i sine=f=300:sample_rate=44100 -t 8 -ac 2 voice.m4a
head -c 200000 lecture_1080p.mp4 | tail -c 100000 > broken.mp4   # deliberately truncated
ls -la
