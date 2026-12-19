#!/usr/bin/env bash
# Package a 1080p30 mezzanine into a 3-rung HLS ABR ladder for VOD.
# Usage: ./package_hls.sh source.mp4 out/
set -euo pipefail
IN="$1"; OUT="$2"; mkdir -p "$OUT"
ffmpeg -y -i "$IN" \
  -filter_complex "[0:v]split=3[v1][v2][v3];[v1]scale=1920:1080[v1o];[v2]scale=1280:720[v2o];[v3]scale=640:360[v3o]" \
  -map "[v1o]" -c:v:0 libx264 -b:v:0 800k \
  -map "[v2o]" -c:v:1 libx264 -b:v:1 2800k \
  -map "[v3o]" -c:v:2 libx264 -b:v:2 5000k \
  -map a:0 -c:a:0 aac -b:a:0 128k -ar:0 48000 \
  -map a:0 -c:a:1 aac -b:a:1 128k -ar:1 44100 \
  -g 50 -preset veryfast \
  -f hls -hls_time 4 -hls_playlist_type vod \
  -hls_segment_filename "$OUT/seg_%03d.ts" \
  -var_stream_map "v:0,a:0 v:1,a:1 v:2,a:2" \
  "$OUT/stream_%v.m3u8"
