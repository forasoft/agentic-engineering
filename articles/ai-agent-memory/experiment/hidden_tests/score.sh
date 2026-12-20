#!/bin/bash
# score.sh <repo> <task>
H=$(cd "$(dirname "$0")" && pwd); R=$(readlink -f $1); T=$2
cp $H/ht_$T.py $R/tests/_hidden_$T.py
cd $R && timeout 120 python3 -m pytest -q tests/_hidden_$T.py -rA 2>&1 | grep -E "^(PASSED|FAILED|ERROR)" | sed 's/ - .*//'
python3 $H/static_check.py $R $T
rm -f $R/tests/_hidden_$T.py
