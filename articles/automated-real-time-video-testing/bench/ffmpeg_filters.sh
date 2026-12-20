#!/bin/bash
# Built-in FFmpeg detectors on a capture: defaults vs thresholds from our spec.
C=$1
d=$(ffmpeg -hide_banner -nostats -i $C -vf "crop=640:320:0:40,freezedetect,blackdetect" -af silencedetect -f null - 2>&1 | grep -cE "freeze_start|black_start|silence_start")
t=$(ffmpeg -hide_banner -nostats -i $C -vf "crop=640:320:0:40,freezedetect=n=-60dB:d=0.5,blackdetect=d=0.2" -af "silencedetect=n=-50dB:d=0.2" -f null - 2>&1 | grep -oE "freeze_start|black_start|silence_start" | sort | uniq -c | tr '\n' ' ')
t2=$(ffmpeg -hide_banner -nostats -i $C -vf "crop=640:320:0:40,freezedetect=n=-40dB:d=0.5" -f null - 2>&1 | grep -oE "freeze_start" | wc -l)
echo "$(basename $C) defaults_events=$d tuned: $t freeze@-40dB=$t2"
