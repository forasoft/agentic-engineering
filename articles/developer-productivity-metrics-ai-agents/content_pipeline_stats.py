#!/usr/bin/env python3
"""Output vs outcome for an agent pipeline: the aggregates behind Figure 3 of the article.

Usage: python3 content_pipeline_stats.py refresh_log.jsonl figs_log.jsonl measurements.jsonl

refresh_log / figs_log: one JSON object per agent run with "status" (done | fail) and, for failures, "reason".
measurements: one JSON object per before/after reading with "url", "date", "verdict" and "needs_more".
The raw logs stay private (they name client-facing pages); this script and its output are public.
"""
import sys, json, collections, statistics, datetime


def load(p):
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


def share(n, d):
    return round(100.0 * n / d, 1)


refresh, figs, meas = (load(p) for p in sys.argv[1:4])
out = {}
for name, runs in (("refresh_runs", refresh), ("figure_runs", figs)):
    c = collections.Counter(r["status"] for r in runs)
    out[name] = {"total": len(runs), "done": c["done"], "fail": c["fail"],
                 "done_pct": share(c["done"], len(runs))}
out["refresh_runs"]["period"] = [min(r["date"] for r in refresh), max(r["date"] for r in refresh)]
fails = [r for r in refresh if r["status"] == "fail"]
out["refresh_runs"]["distinct_failed_pages"] = len({r["slug"] for r in fails})
latest = {}
for m in sorted(meas, key=lambda m: m["date"]):
    latest[m["url"]] = m
L = list(latest.values())
v = collections.Counter(m["verdict"] for m in L)
names = {"рост": "up", "просадка": "down", "без изменений": "flat"}
out["outcome_latest_per_page"] = {
    "readings": len(meas), "pages": len(L),
    **{names.get(k, k): {"n": n, "pct": share(n, len(L))} for k, n in v.items()},
    "needs_more_data": {"n": sum(m["needs_more"] for m in L), "pct": share(sum(m["needs_more"] for m in L), len(L))},
    "median_days_after_refresh": statistics.median(
        (datetime.date.fromisoformat(m["date"]) - datetime.date.fromisoformat(m["refresh_date"])).days for m in L),
}
print(json.dumps(out, indent=2, ensure_ascii=False))
