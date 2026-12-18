#!/usr/bin/env python3
"""Self-test: every reference solution must PASS its checker, every known-wrong solution must FAIL,
and the tool-call scorer must accept the expected calls. Run before publishing results."""
import json
import os
import sys

import fsbench_lib as L

ok = True
root = os.path.join(L.HERE, "tasks")
for name in sorted(os.listdir(root)):
    tdir = os.path.join(root, name)
    if not os.path.isfile(os.path.join(tdir, "task.json")):
        continue
    with open(os.path.join(L.HERE, "reference", name + ".py")) as f:
        passed, reason = L.run_checker(tdir, f.read())
    print("%-32s reference %s" % (name, "PASS" if passed else "FAIL " + reason))
    ok &= passed
    neg_dir = os.path.join(L.HERE, "tests", "wrong", name)
    if os.path.isdir(neg_dir):
        for fn in sorted(os.listdir(neg_dir)):
            with open(os.path.join(neg_dir, fn)) as f:
                passed, reason = L.run_checker(tdir, f.read())
            print("%-32s wrong/%-18s %s" % (name, fn, "correctly rejected" if not passed else "WRONGLY PASSED"))
            ok &= not passed

with open(os.path.join(L.HERE, "toolcall", "scenarios.json")) as f:
    tc = json.load(f)
for s in tc["scenarios"]:
    exp = s["expect"]
    if exp["tool"] is None:
        calls = []
    else:
        args = {}
        for k, rule in exp.get("args", {}).items():
            args[k] = rule["eq"] if "eq" in rule else "something " + rule["contains_any"][0]
        schema = next(t["function"]["parameters"] for t in tc["tools"] if t["function"]["name"] == exp["tool"])
        for k in schema.get("required", []):
            if k not in args:
                p = schema["properties"][k]
                args[k] = p["enum"][0] if "enum" in p else ("x" if p.get("type") == "string" else 1)
        calls = [{"function": {"name": exp["tool"], "arguments": json.dumps(args)}}]
    passed, reason = L.score_tool_call(calls, exp, tc["tools"])
    print("%-32s tool scorer %s" % (s["id"], "PASS" if passed else "FAIL " + reason))
    ok &= passed

print("\nSELFTEST", "OK" if ok else "FAILED")
sys.exit(0 if ok else 1)
