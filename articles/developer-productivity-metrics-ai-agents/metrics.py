#!/usr/bin/env python3
"""Eight AI coding agent productivity metrics from a task event log.

Usage:
    python3 metrics.py task_events.csv [--rate 60] [--json]

Input: one CSV row per event (see README.md for the schema). Export it from Jira,
GitHub, Linear, Multica or your own pipeline, then map columns to:
    task_id, ts, event, stage, result, reason, value

events:
    created         task entered the queue
    check           a review or test pass; result = pass | return; reason = why it came back
    accepted        a person accepted the task (the only "done" that counts)
    deploy          a production deployment containing the task; result = ok | fail
    escaped_defect  a defect in this task found after acceptance
    human_minutes   minutes a person spent on the task (value)
    cost_usd        money spent on the task: tokens, compute, subscriptions share (value)

Standard library only. MIT licence. Fora Soft, 2026-12-19.
"""
import csv, sys, json, statistics, argparse
from collections import defaultdict, Counter
from datetime import datetime


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def pct(n, d):
    return round(100.0 * n / d, 1) if d else None


def p85(xs):
    xs = sorted(xs)
    if not xs:
        return None
    k = max(0, int(round(0.85 * len(xs) + 0.5)) - 1)
    return xs[min(k, len(xs) - 1)]


def load(path):
    rows = list(csv.DictReader(open(path, newline="")))
    for r in rows:
        r["event"] = r["event"].strip().lower()
        r["result"] = (r.get("result") or "").strip().lower()
        r["reason"] = (r.get("reason") or "").strip().lower() or "unlabelled"
        r["value"] = float(r["value"]) if r.get("value") not in (None, "") else 0.0
    return rows


def compute(rows, rate_per_hour):
    t = defaultdict(lambda: {"created": None, "accepted": None, "checks": 0, "returns": 0,
                             "escaped": 0, "minutes": 0.0, "cost": 0.0})
    deploys = Counter()
    return_reasons = Counter()
    returns_by_stage = Counter()
    checks_by_stage = Counter()
    for r in rows:
        e = r["event"]
        if e == "deploy":
            deploys[r["result"] or "ok"] += 1
            continue
        if not r.get("task_id"):
            continue
        k = t[r["task_id"]]
        if e == "created":
            k["created"] = ts(r["ts"])
        elif e == "accepted":
            k["accepted"] = ts(r["ts"])
        elif e == "check":
            k["checks"] += 1
            checks_by_stage[r.get("stage") or "check"] += 1
            if r["result"] == "return":
                k["returns"] += 1
                returns_by_stage[r.get("stage") or "check"] += 1
                return_reasons[r["reason"]] += 1
        elif e == "escaped_defect":
            k["escaped"] += 1
        elif e == "human_minutes":
            k["minutes"] += r["value"]
        elif e == "cost_usd":
            k["cost"] += r["value"]

    checked = [k for k in t.values() if k["checks"] > 0]
    accepted = [k for k in t.values() if k["accepted"]]
    lead_h = [(k["accepted"] - k["created"]).total_seconds() / 3600 for k in accepted if k["created"]]
    first_pass = [k for k in checked if k["returns"] == 0]
    total_checks = sum(k["checks"] for k in checked)
    total_returns = sum(k["returns"] for k in checked)
    human_min = sum(k["minutes"] for k in t.values())
    money = sum(k["cost"] for k in t.values()) + human_min / 60.0 * rate_per_hour
    dep_total = sum(deploys.values())
    weeks = None
    if accepted:
        span = (max(k["accepted"] for k in accepted) - min(k["accepted"] for k in accepted)).days
        weeks = max(1.0, span / 7.0)

    return {
        "tasks": len(t),
        "tasks_checked": len(checked),
        "tasks_accepted": len(accepted),
        "1_lead_time_hours": {"median": round(statistics.median(lead_h), 1) if lead_h else None,
                              "p85": round(p85(lead_h), 1) if lead_h else None},
        "2_cost_per_accepted_task_usd": round(money / len(accepted), 2) if accepted else None,
        "3_first_pass_acceptance_pct": pct(len(first_pass), len(checked)),
        "4_rework": {"tasks_with_return_pct": pct(len(checked) - len(first_pass), len(checked)),
                     "returns_per_task": round(total_returns / len(checked), 2) if checked else None,
                     "checks_ending_in_return_pct": pct(total_returns, total_checks),
                     "returns_by_stage": dict(returns_by_stage),
                     "return_rate_by_stage_pct": {s: pct(returns_by_stage[s], checks_by_stage[s])
                                                  for s in checks_by_stage},
                     "returns_by_reason": dict(return_reasons.most_common())},
        "5_defect_escape_pct": pct(sum(1 for k in accepted if k["escaped"]), len(accepted)),
        "6_change_failure_rate_pct": pct(deploys.get("fail", 0), dep_total),
        "7_human_minutes_per_accepted_task": round(human_min / len(accepted), 1) if accepted else None,
        "8_throughput_accepted_per_week": round(len(accepted) / weeks, 1) if weeks else None,
        "unlabelled_returns_pct": pct(return_reasons.get("unlabelled", 0), total_returns),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--rate", type=float, default=60.0, help="loaded cost of one human hour, USD")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    m = compute(load(a.csv), a.rate)
    if a.json:
        print(json.dumps(m, indent=2, ensure_ascii=False))
        return
    for k, v in m.items():
        print(f"{k:38} {v}")
    if m["unlabelled_returns_pct"] and m["unlabelled_returns_pct"] > 20:
        print("\nWARNING: more than 20% of returns have no reason. Rework rate mixes real bugs "
              "with merge conflicts and infra noise until you label them.")


if __name__ == "__main__":
    main()
