#!/bin/bash
# Rebuild the whole experiment: reference clip, 9 file-path runs, 7 live runs, detectors, summary.
# Needs Python 3 + numpy + Pillow + ffmpeg/ffprobe 6.x. Live runs take ~45 s each (real time).
set -e; cd "$(dirname "$0")/.."; H=harness; mkdir -p runs/file runs/live results/raw
python3 $H/gen_source.py runs/ref.mkv 40
for p in clean freeze black fps_drop quality_drop av_lead120 av_lag40 av_drift audio_dropout; do python3 $H/sut.py runs/ref.mkv runs/file/$p.mkv $p; done
for p in clean:clean_1 clean:clean_2 clean:clean_3 jitter20:jitter20 delay300:delay300 delay_ramp:delay_ramp loss3:loss3; do
  bash $H/run_live.sh runs/ref.mkv runs/live/${p#*:} ${p%%:*} 40; done
for p in clean freeze black fps_drop quality_drop av_lead120 av_lag40 av_drift audio_dropout; do C=runs/file/$p.mkv
  python3 $H/naive_check.py $C > results/raw/naive_file_$p.json || true
  for a in A B; do python3 agents/$a/detect.py --capture $C --ref runs/ref.mkv --out results/raw/${a}_file_$p.json || true; done; done
for p in clean_1 clean_2 clean_3 jitter20 delay300 delay_ramp loss3; do D=runs/live/$p
  python3 $H/naive_check.py $D/capture.ts > results/raw/naive_live_$p.json || true
  for a in A B; do python3 agents/$a/detect.py --capture $D/capture.ts --ref runs/ref.mkv --send-log $D/send_log.csv --arrivals $D/capture_arrivals.csv --out results/raw/${a}_live_$p.json || true; done; done
