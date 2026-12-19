#!/usr/bin/env python3
"""Return-rate metrics for an agentic pipeline: how often review and testing send work back.

Input: a CSV event log, one row per check a task went through:
    task_id,stage,outcome
    T-101,review,returned
    T-101,review,passed
    T-101,testing,passed
stage is review or testing; outcome is passed or returned. Export it from your tracker
(we pulled ours from Multica task history). Only tasks that reached review or testing count.

    python3 return_stats.py events.csv
    python3 return_stats.py --demo          # runs on a small synthetic log

Prints the numbers we quote in the article: share of tasks returned at least once
(and its complement, first-pass acceptance), per-stage task shares, returns per task,
and the share of all check passes that ended in a return.
Caveat: a "return" here is any send-back: wrong code, failed check, merge conflict or a
procedural bounce. Split returns by reason before you call them bugs.
"""
import csv
import io
import sys
from collections import defaultdict

DEMO = """task_id,stage,outcome
A,review,passed
A,testing,passed
B,review,returned
B,review,passed
B,testing,returned
B,testing,passed
C,review,passed
C,testing,returned
C,testing,passed
D,review,passed
"""


def stats(rows):
    seen = defaultdict(set)          # stage -> tasks that went through it
    returned = defaultdict(set)      # stage -> tasks returned at least once there
    n_returns = defaultdict(int)     # stage -> number of returns
    checks = 0
    for r in rows:
        stage, task = r["stage"], r["task_id"]
        seen[stage].add(task)
        checks += 1
        if r["outcome"] == "returned":
            returned[stage].add(task)
            n_returns[stage] += 1
    tasks = set().union(*seen.values())
    any_return = set().union(*returned.values())
    total_returns = sum(n_returns.values())
    print(f"tasks reaching review/testing: {len(tasks)}")
    print(f"returned at least once: {len(any_return)} ({len(any_return)/len(tasks):.1%})")
    print(f"first-pass acceptance:  {1 - len(any_return)/len(tasks):.1%}")
    for stage in sorted(seen):
        print(f"  {stage:8} {len(returned[stage])} of {len(seen[stage])} tasks "
              f"({len(returned[stage])/len(seen[stage]):.1%}), {n_returns[stage]} returns")
    print(f"returns per task: {total_returns/len(tasks):.2f}")
    print(f"check passes ending in a return: {total_returns}/{checks} ({total_returns/checks:.1%})")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] != "--demo":
        stats(csv.DictReader(open(sys.argv[1])))
    else:
        stats(csv.DictReader(io.StringIO(DEMO)))
