#!/usr/bin/env python3
"""Derived metrics for 'Best Local LLM for Coding' (Fora Soft, 2026-12-20).

Reads FS-Bench raw results (raw.jsonl) and prints, per model:
pass counts, seconds of wall time per passing solution (a timed-out attempt is charged
the full request timeout, 1,200 s by default), median completion tokens,
median reasoning ("thinking") characters, timeouts, and the bandwidth ceiling for
generation speed (memory bandwidth / model size in memory) next to the measured speed.

Usage: python3 analyze.py ../../fs-bench/results/20261218-1548-clean > derived.csv
"""
import csv, json, statistics as st, sys, collections as C, os

BANDWIDTH_GBS = 546  # Apple M4 Max with 128 GB, Apple spec (newsroom, 2024-10-30)
TIMEOUT_S = 1200     # FS-Bench run.py default --timeout; timed-out rows carry no wall_s

d = sys.argv[1] if len(sys.argv) > 1 else "."
rows = [json.loads(l) for l in open(os.path.join(d, "raw.jsonl"))]
summ = {r["model"]: r for r in csv.DictReader(open(os.path.join(d, "summary.csv")))}
by = C.defaultdict(list)
for r in rows:
    by[(r["model"], r["kind"])].append(r)

w = csv.writer(sys.stdout)
w.writerow(["model", "code_passed", "code_attempts", "code_pass_pct", "first_run_pass_pct", "tool_passed", "tool_attempts",
            "timeouts", "wall_s_total_code", "wall_s_per_passing_solution", "completion_tokens_median",
            "thinking_chars_median", "model_mem_gb", "gen_tps_median", "bandwidth_ceiling_tps", "measured_share_of_ceiling"])
for model in summ:
    code, tool = by[(model, "code")], by[(model, "tool")]
    passed = sum(bool(r.get("pass")) for r in code)
    first = [r for r in code if r.get("run") == 1]
    wall = sum(r["wall_s"] if r.get("wall_s") else (TIMEOUT_S if (r.get("error") or "").startswith("TimeoutError") else 0) for r in code)
    mem = float(summ[model]["model_mem_gb"])
    tps = float(summ[model]["gen_tps_median"])
    ceil = BANDWIDTH_GBS / mem
    w.writerow([model, passed, len(code), round(100 * passed / len(code), 1),
                round(100 * sum(bool(r.get("pass")) for r in first) / len(first), 1),
                sum(bool(r.get("pass")) for r in tool), len(tool),
                sum(1 for r in code if (r.get("error") or "").startswith("TimeoutError")),
                round(wall), round(wall / passed) if passed else "",
                round(st.median((r.get("completion_tokens") or 0) for r in code)),
                round(st.median((r.get("thinking_chars") or 0) for r in code)),
                mem, tps, round(ceil, 1), round(tps / ceil, 2)])
