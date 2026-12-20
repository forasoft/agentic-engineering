m=$1; run=$2; ROOT=$(cd "$(dirname "$0")/.." && pwd); cd "$ROOT"
D=/tmp/tri_$m; rm -rf $D; mkdir -p $D/tests; cp ref/$m.py $D/; cp runs/$run/tests/test_$m.py $D/tests/
printf 'import os,sys\nsys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))\n' > $D/tests/conftest.py
printf "[tool.mutmut]\nsource_paths = [\"$m.py\"]\npytest_add_cli_args_test_selection = [\"tests/\"]\n" > $D/pyproject.toml
cd $D && mutmut run --max-children 2 >/dev/null 2>&1
for x in $(python3 -c "import json;print(' '.join(json.load(open('$ROOT/results/never_killed_$m.json'))))"); do echo "### $x"; mutmut show $x 2>/dev/null | grep -E '^[-+][^-+]' ; done
