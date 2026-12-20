#!/bin/bash
# Run each agent-written suite against the clean build (3x) and each seeded regression (1x). JSON per run.
cd /home/claude/exp
mkdir -p results
for s in run1 run2 run3; do
  for t in CLEAN1 CLEAN2 CLEAN3 R01 R02 R03 R04 R05 R06 R07 R08 R09 R10; do
    out=results/${s}_${t}.json; [ -s "$out" ] && continue
    d=/tmp/h/${s}_${t}; rm -rf $d; mkdir -p $d
    if [[ $t == CLEAN* ]]; then src=app; else src=variants/$t; fi
    cp -r $src/server.js $src/public $d/
    cp -r agents/$s/playwright.config.js agents/$s/tests $d/
    ln -s /home/claude/exp/node_modules $d/node_modules
    start=$(date +%s)
    (cd $d && timeout 900 npx playwright test --reporter=json > /home/claude/exp/$out 2> /home/claude/exp/results/${s}_${t}.err)
    echo "$s $t exit=$? $(( $(date +%s)-start ))s" >> results/log.txt
    rm -rf $d
  done
done
echo DONE >> results/log.txt
