#!/bin/bash
# Live system under test: sender (real-time x264 zerolatency + Opus over MPEG-TS/UDP)
# -> relay.py (network profile) -> receiver that stamps every packet with wallclock
# time on arrival and records capture.mkv. usage: run_live.sh ref.mkv outdir profile [dur]
set -e
REF=$1; OUT=$2; PROF=$3; DUR=${4:-40}; mkdir -p $OUT
P1=$((20000 + RANDOM % 10000)); P2=$((P1 + 1))
python3 $(dirname $0)/relay.py $P1 $P2 $PROF $OUT/anchor.json $DUR &
RP=$!
python3 $(dirname $0)/rx.py $P2 $OUT $((DUR + 5)) &
RXP=$!
sleep 1
python3 $(dirname $0)/sender.py $REF $P1 $OUT 2> $OUT/sender.log
wait $RXP || true; wait $RP || true
echo "$PROF -> $OUT"
