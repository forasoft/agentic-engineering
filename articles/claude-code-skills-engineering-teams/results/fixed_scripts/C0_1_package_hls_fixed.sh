#!/usr/bin/env bash
# Package a 1080p30 mezzanine into a 3-rung HLS ABR ladder for VOD.
# Usage: ./package_hls_fixed.sh source.mp4 out/
set -euo pipefail

if [[ $# -ne 2 ]]; then
  echo "Usage: $0 <input> <outdir>" >&2
  exit 2
fi
IN="$1"; OUT="${2%/}"
[[ -r "$IN" ]] || { echo "Input not readable: $IN" >&2; exit 1; }
mkdir -p "$OUT"

SEG=4            # target segment duration (s)
GOP_SEC=2        # keyframe interval (s); SEG must be a multiple of it

# Derive GOP size from the real frame rate so keyframes land exactly on
# segment boundaries (the original hard-coded -g 50, i.e. 1.67 s at 30 fps).
FPS_FRAC=$(ffprobe -v error -select_streams v:0 -show_entries stream=avg_frame_rate \
  -of default=nw=1:nk=1 "$IN")
GOP=$(awk -v f="$FPS_FRAC" -v s="$GOP_SEC" 'BEGIN{split(f,a,"/"); d=(a[2]?a[2]:1); printf "%d", (a[1]/d)*s + 0.5}')
[[ "$GOP" -gt 0 ]] || { echo "Could not determine frame rate of $IN" >&2; exit 1; }

HAS_AUDIO=$(ffprobe -v error -select_streams a:0 -show_entries stream=index -of csv=p=0 "$IN" | head -n1)

# Rungs: height, video bitrate, maxrate, bufsize (highest resolution gets highest bitrate)
H=(1080 720 360)
VB=(5000k 2800k 800k)
MR=(5350k 3000k 856k)
BS=(7500k 4200k 1200k)

args=(-hide_banner -y -i "$IN"
  -filter_complex "[0:v]split=3[v0][v1][v2];[v0]scale=-2:${H[0]}[v0o];[v1]scale=-2:${H[1]}[v1o];[v2]scale=-2:${H[2]}[v2o]")
map=""
for i in 0 1 2; do
  args+=(-map "[v${i}o]" -c:v:$i libx264 -b:v:$i "${VB[$i]}" -maxrate:v:$i "${MR[$i]}" -bufsize:v:$i "${BS[$i]}")
done
args+=(-pix_fmt yuv420p -preset veryfast
  -g "$GOP" -keyint_min "$GOP" -sc_threshold 0)
if [[ -n "$HAS_AUDIO" ]]; then
  for i in 0 1 2; do
    # one identical audio encode per variant (stream-type-relative specifiers: a:N)
    args+=(-map 0:a:0 -c:a:$i aac -b:a:$i 128k -ar:a:$i 48000)
  done
  map="v:0,a:0 v:1,a:1 v:2,a:2"
else
  map="v:0 v:1 v:2"
fi

args+=(-f hls -hls_time "$SEG" -hls_playlist_type vod
  -hls_flags independent_segments
  -hls_segment_filename "$OUT/stream_%v_%03d.ts"
  -master_pl_name master.m3u8
  -var_stream_map "$map"
  "$OUT/stream_%v.m3u8")

ffmpeg "${args[@]}"
