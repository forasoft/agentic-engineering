#!/usr/bin/env python3
"""Logging tool wrapper: act <logfile> <shell command>. Runs the command in the
current directory, prints its output, appends one JSON line per call."""
import json, subprocess, sys, time
log = sys.argv[1]
cmd = " ".join(sys.argv[2:]) if len(sys.argv) > 2 else sys.stdin.read()
t0 = time.time()
p = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=120)
out = p.stdout + p.stderr
sys.stdout.write(out)
with open(log, "a") as f:
    f.write(json.dumps({"t": round(t0, 3), "dur_s": round(time.time() - t0, 3), "cmd": cmd,
                        "exit": p.returncode, "out_head": out[:600], "out_len": len(out)}) + "\n")
sys.exit(p.returncode)
