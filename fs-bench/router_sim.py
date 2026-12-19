#!/usr/bin/env python3
"""FS-Bench router simulation: three routing policies computed from real local and cloud runs.

  python3 router_sim.py --local results/20261218-1548-clean --local-model huihui_ai/qwen3.6-abliterated:35b \
                        --cloud results/<cloud-run> --cloud-model <cloud-model>

Uses the per-task results already recorded by run.py (same tasks, same seeds), so no model is called here.
Policies on the code tasks:
  local-only   every task goes to the local model
  cloud-only   every task goes to the cloud model
  cascade      local first; if the task checker fails, the task is re-sent to the cloud model
  by-category  categories where the local model passed < --threshold on run 1 go to the cloud; scored on runs 2+
Reports pass rate, share of requests sent to the cloud, total wall time and cloud tokens.
"""
import argparse
import collections
import json
import os


def load(d, model):
    rows = {}
    for line in open(os.path.join(d, "raw.jsonl")):
        r = json.loads(line)
        if r["model"] == model and r["kind"] == "code":
            rows[(r["item"], r["run"])] = r
    if not rows:
        raise SystemExit("no code rows for %s in %s" % (model, d))
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--local", required=True)
    ap.add_argument("--local-model", required=True)
    ap.add_argument("--cloud", required=True)
    ap.add_argument("--cloud-model", required=True)
    ap.add_argument("--threshold", type=float, default=0.67)
    args = ap.parse_args()

    lo, cl = load(args.local, args.local_model), load(args.cloud, args.cloud_model)
    keys = sorted(set(lo) & set(cl))
    tok = lambda r: (r.get("prompt_tokens") or 0) + (r.get("completion_tokens") or 0)
    wall = lambda r: r.get("wall_s") or 0

    cat_pass = collections.defaultdict(list)
    for (item, run), r in lo.items():
        if run == 1:
            cat_pass[r["category"]].append(bool(r.get("pass")))
    to_cloud = {c for c, v in cat_pass.items() if sum(v) / len(v) < args.threshold}

    def score(name, keyset, route):
        n = p = cloud_calls = 0
        t = ctok = 0.0
        for k in keyset:
            steps = route(k)
            n += 1
            ok = False
            for where in steps:
                r = lo[k] if where == "local" else cl[k]
                t += wall(r)
                if where == "cloud":
                    cloud_calls += 1
                    ctok += tok(r)
                if r.get("pass"):
                    ok = True
                    break
            p += ok
        return {"policy": name, "tasks": n, "pass_pct": round(100.0 * p / n, 1),
                "cloud_share_pct": round(100.0 * cloud_calls / n, 1), "wall_s_total": round(t, 1),
                "cloud_tokens": int(ctok)}

    later = [k for k in keys if k[1] > 1] or keys
    res = [
        score("local-only", keys, lambda k: ["local"]),
        score("cloud-only", keys, lambda k: ["cloud"]),
        score("cascade", keys, lambda k: ["local", "cloud"]),
        score("by-category", later, lambda k: ["cloud"] if lo[k]["category"] in to_cloud else ["local"]),
    ]
    print("local: %s | cloud: %s | categories routed to cloud: %s" % (args.local_model, args.cloud_model,
                                                                      ", ".join(sorted(to_cloud)) or "none"))
    print("%-12s %6s %8s %10s %12s %13s" % ("policy", "tasks", "pass %", "cloud %", "wall s", "cloud tokens"))
    for r in res:
        print("%-12s %6d %8.1f %10.1f %12.1f %13d" % (r["policy"], r["tasks"], r["pass_pct"], r["cloud_share_pct"],
                                                      r["wall_s_total"], r["cloud_tokens"]))
    out = os.path.join(args.cloud, "router_sim.json")
    json.dump({"local_model": args.local_model, "cloud_model": args.cloud_model, "routed_categories": sorted(to_cloud),
               "results": res}, open(out, "w"), indent=2)
    print("saved:", out)


if __name__ == "__main__":
    main()
