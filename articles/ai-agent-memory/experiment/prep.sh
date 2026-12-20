#!/bin/bash
# prep.sh <chain> <k>   chain like M1/N1/P1a ; copies state S(k-1), ticket, memory from previous task
C=$1; K=$2; E=${EXP:-$(cd "$(dirname "$0")" && pwd)}; D=$E/runs/${C}_T$K
rm -rf $D; cp -r $E/states/S$((K-1)) $D; cp $E/tickets/T$K.md $D/TICKET.md
if [[ $C == M* ]]; then
  mkdir -p $D/.agent
  if [[ $K -gt 1 && -f $E/runs/${C}_T$((K-1))/.agent/memory.md ]]; then cp $E/runs/${C}_T$((K-1))/.agent/memory.md $D/.agent/memory.md
  else printf '# Agent memory: mediakit\n\n' > $D/.agent/memory.md; fi
fi
echo $D
