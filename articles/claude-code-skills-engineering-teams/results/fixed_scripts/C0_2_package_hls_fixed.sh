#!/usr/bin/env bash
# Package a 1080p30 mezzanine into a 3-rung HLS ABR ladder for VOD.
# Usage: ./package_hls_fixed.sh source.mp4 out/
set -euo pipefail

if [[ $# -ne 2 ]]; then
  echo "Usage: $0 <input> <outdir>" >&2
  exit 2
fi
IN="$1"; OUT="$2"
[[ -r "$IN" ]] || { echo "error: cannot read input '$IN'" >&2; exit 1; }
command -v ffmpeg >/dev/null || { echo "error: ffmpeg not found" >&2; exit 1; }
if ! ffprobe -v error -select_streams a:0 -show_entries stream=index -of csv=p=0 "$IN" | grep -q .; then
  echo "error: input '$IN' has no audio stream" >&2; exit 1
fi
mkdir -p "$OUT"

SEG=4   # target segment duration (s); every segment must start on an IDR frame

ffmpeg -hide_banner -y -i "$IN" \
  -filter_complex "[0:v]split=3[v1][v2][v3];\
[v1]scale=1920:1080,setsar=1[v1o];\
[v2]scale=1280:720,setsar=1[v2o];\
[v3]scale=640:360,setsar=1[v3o]" \
  -map "[v1o]" -map "[v2o]" -map "[v3o]" \
  -map 0:a:0 -map 0:a:0 -map 0:a:0 \
  -c:v libx264 -preset veryfast -pix_fmt yuv420p -profile:v high \
  -b:v:0 5000k -maxrate:v:0 5350k -bufsize:v:0 7500k \
  -b:v:1 2800k -maxrate:v:1 2996k -bufsize:v:1 4200k \
  -b:v:2 800k  -maxrate:v:2 856k  -bufsize:v:2 1200k \
  -force_key_frames "expr:gte(t,n_forced*${SEG})" -sc_threshold 0 \
  -c:a aac -b:a 128k -ar 48000 -ac 2 \
  -f hls -hls_time "$SEG" -hls_playlist_type vod \
  -hls_flags independent_segments \
  -hls_segment_filename "$OUT/stream_%v_%03d.ts" \
  -master_pl_name master.m3u8 \
  -var_stream_map "v:0,a:0 v:1,a:1 v:2,a:2" \
  "$OUT/stream_%v.m3u8"
