#!/usr/bin/env bash
# Package a 1080p30 mezzanine into a 3-rung HLS ABR ladder for VOD.
# Usage: ./package_hls_fixed.sh source.mp4 out/
set -euo pipefail

if [[ $# -ne 2 ]]; then
  echo "Usage: $0 <input> <outdir>" >&2
  exit 2
fi
IN="$1"; OUT="$2"
if [[ ! -r "$IN" ]]; then
  echo "error: cannot read input '$IN'" >&2
  exit 1
fi
mkdir -p "$OUT"

# Keyframe grid: 2 s GOP (60 frames at 30 fps) divides the 4 s segment (120 frames)
# exactly; scene-cut keyframes are disabled so every rung has identical boundaries.
ffmpeg -y -i "$IN" \
  -filter_complex "[0:v]split=3[v1][v2][v3];[v1]scale=1920:1080[v1o];[v2]scale=1280:720[v2o];[v3]scale=640:360[v3o]" \
  -map "[v1o]" -c:v:0 libx264 -b:v:0 5000k -maxrate:v:0 5350k -bufsize:v:0 7500k \
  -map "[v2o]" -c:v:1 libx264 -b:v:1 2800k -maxrate:v:1 3000k -bufsize:v:1 4200k \
  -map "[v3o]" -c:v:2 libx264 -b:v:2 800k  -maxrate:v:2 856k  -bufsize:v:2 1200k \
  -map 0:a:0 -c:a:0 aac -b:a:0 128k \
  -map 0:a:0 -c:a:1 aac -b:a:1 128k \
  -map 0:a:0 -c:a:2 aac -b:a:2 128k \
  -ar 48000 \
  -pix_fmt yuv420p -g 60 -keyint_min 60 -sc_threshold 0 -preset veryfast \
  -f hls -hls_time 4 -hls_playlist_type vod -hls_flags independent_segments \
  -hls_segment_filename "$OUT/seg_%v_%03d.ts" \
  -master_pl_name master.m3u8 \
  -var_stream_map "v:0,a:0 v:1,a:1 v:2,a:2" \
  "$OUT/stream_%v.m3u8"
