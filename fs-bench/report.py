#!/usr/bin/env python3
"""Summarise an FS-Bench run: python3 report.py results/<timestamp>
Writes summary.md and summary.csv next to raw.jsonl."""
import csv
import json
import os
import statistics
import sys


def med(xs):
    xs = [x for x in xs if isinstance(x, (int, float))]
    return round(statistics.median(xs), 1) if xs else None


def pct(a, b):
    return round(100.0 * a / b, 1) if b else None


def main(out_dir):
    recs = []
    with open(os.path.join(out_dir, "raw.jsonl")) as f:
        for line in f:
            if line.strip():
                recs.append(json.loads(line))
    env = {}
    if os.path.exists(os.path.join(out_dir, "env.json")):
        with open(os.path.join(out_dir, "env.json")) as f:
            env = json.load(f)

    models = []
    for r in recs:
        if r["model"] not in models:
            models.append(r["model"])
    items_code = sorted({r["item"] for r in recs if r["kind"] == "code"})
    cats = sorted({r["category"] for r in recs if r["kind"] == "code"})

    rows = []
    for m in models:
        code = [r for r in recs if r["model"] == m and r["kind"] == "code"]
        tool = [r for r in recs if r["model"] == m and r["kind"] == "tool"]
        first = [r for r in code if r["run"] == 1]
        row = {
            "model": m,
            "code_pass_pct": pct(sum(r.get("pass", False) for r in code), len(code)),
            "first_run_pass_pct": pct(sum(r.get("pass", False) for r in first), len(first)),
            "tool_pass_pct": pct(sum(r.get("pass", False) for r in tool), len(tool)),
            "gen_tps_median": med([r.get("gen_tps") for r in code]),
            "prompt_tps_median": med([r.get("prompt_tps") for r in code]),
            "completion_tokens_median": med([r.get("completion_tokens") for r in code]),
            "wall_s_median": med([r.get("wall_s") for r in code]),
            "model_mem_gb": next((r.get("model_mem_gb") for r in code if r.get("model_mem_gb")), None),
            "peak_used_gb": max([r.get("peak_used_gb") or 0 for r in code] or [0]) or None,
            "errors": sum(1 for r in code + tool if r.get("error")),
            "attempts": len(code) + len(tool),
        }
        for c in cats:
            cc = [r for r in code if r["category"] == c]
            row["pass_%s_pct" % c] = pct(sum(r.get("pass", False) for r in cc), len(cc))
        rows.append(row)

    rows.sort(key=lambda r: (-(r["code_pass_pct"] or 0), -(r["tool_pass_pct"] or 0)))
    with open(os.path.join(out_dir, "summary.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    L = []
    L.append("# FS-Bench results\n")
    L.append("- Machine: %s, %s GB, macOS %s" % (env.get("cpu"), env.get("memory_gb"), env.get("macos")))
    L.append("- Backend: %s %s (Ollama %s)" % (env.get("backend"), env.get("base_url"), env.get("ollama_version")))
    L.append("- Date (UTC): %s · FS-Bench %s · runs per item: %s · temperature %s · num_ctx %s\n"
             % (env.get("date_utc"), env.get("fs_bench_version"), env.get("runs"), env.get("temperature"), env.get("num_ctx")))
    L.append("| Model | Code pass % | First-run pass % | Tool calls % | Gen tok/s | Prompt tok/s | Model mem GB | Peak used GB |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for r in rows:
        L.append("| %s | %s | %s | %s | %s | %s | %s | %s |" % (
            r["model"], r["code_pass_pct"], r["first_run_pass_pct"], r["tool_pass_pct"], r["gen_tps_median"],
            r["prompt_tps_median"], r["model_mem_gb"], r["peak_used_gb"]))
    L.append("\n## Pass rate by category (code tasks)\n")
    L.append("| Model | " + " | ".join(cats) + " |")
    L.append("|---|" + "---:|" * len(cats))
    for r in rows:
        L.append("| %s | " % r["model"] + " | ".join(str(r["pass_%s_pct" % c]) for c in cats) + " |")
    L.append("\n## Per task (passed runs / runs)\n")
    L.append("| Task | " + " | ".join(r["model"] for r in rows) + " |")
    L.append("|---|" + "---:|" * len(rows))
    for it in items_code:
        cells = []
        for r in rows:
            rr = [x for x in recs if x["model"] == r["model"] and x["item"] == it]
            cells.append("%d/%d" % (sum(x.get("pass", False) for x in rr), len(rr)))
        L.append("| %s | %s |" % (it, " | ".join(cells)))
    L.append("\nNotes: gen tok/s and prompt tok/s are medians over code tasks (Ollama timings when backend=ollama). "
             "Model mem = size reported by Ollama for the loaded model; peak used = system memory in use "
             "(active + wired + compressed) during requests. Errors: %s."
             % ", ".join("%s=%d" % (r["model"], r["errors"]) for r in rows if r["errors"]) or "none")
    with open(os.path.join(out_dir, "summary.md"), "w") as f:
        f.write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python3 report.py results/<timestamp>")
    main(sys.argv[1])
