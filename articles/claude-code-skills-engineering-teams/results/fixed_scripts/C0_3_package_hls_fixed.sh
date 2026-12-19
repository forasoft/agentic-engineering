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
  echo "Error: input '$IN' not found or not readable" >&2
  exit 1
fi
if ! ffprobe -v error -select_streams a:0 -show_entries stream=index -of csv=p=0 "$IN" | grep -q .; then
  echo "Error: input '$IN' has no audio stream" >&2
  exit 1
fi
mkdir -p "$OUT"

SEG=4   # segment duration (s); every rendition gets an IDR exactly every SEG s

# Ladder: highest resolution gets the highest bitrate.
# maxrate ~1.07x target, bufsize 1.5x target to cap peaks (HLS BANDWIDTH sanity).
ffmpeg -hide_banner -y -i "$IN" \
  -filter_complex "[0:v]split=3[v1][v2][v3];[v1]scale=1920:1080[v1o];[v2]scale=1280:720[v2o];[v3]scale=640:360[v3o]" \
  -map "[v1o]" -c:v:0 libx264 -b:v:0 5000k -maxrate:v:0 5350k -bufsize:v:0 7500k \
  -map "[v2o]" -c:v:1 libx264 -b:v:1 2800k -maxrate:v:1 3000k -bufsize:v:1 4200k \
  -map "[v3o]" -c:v:2 libx264 -b:v:2 800k  -maxrate:v:2 856k  -bufsize:v:2 1200k \
  -map 0:a:0 -map 0:a:0 -map 0:a:0 \
  -c:a aac -b:a 128k -ar 48000 \
  -pix_fmt yuv420p -preset veryfast \
  -force_key_frames "expr:gte(t,n_forced*${SEG})" -sc_threshold 0 \
  -f hls -hls_time "$SEG" -hls_playlist_type vod -hls_flags independent_segments \
  -hls_segment_filename "$OUT/seg_%v_%03d.ts" \
  -master_pl_name master.m3u8 \
  -var_stream_map "v:0,a:0 v:1,a:1 v:2,a:2" \
  "$OUT/stream_%v.m3u8"
