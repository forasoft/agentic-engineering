#!/usr/bin/env python3
"""FS-Bench load test: N parallel clients against one OpenAI-compatible server.

  python3 load.py --base-url http://localhost:11434 --model qwen3:14b --label ollama --clients 1,4,16

Every client sends the same FS-Bench coding prompts (streaming) for --requests requests. For each
concurrency level the script records aggregate generation throughput (completion tokens of all clients
divided by wall time), median and p95 time to first token, median per-request generation tok/s and
errors. Works with Ollama (/v1), LM Studio, llama.cpp server and mlx_lm.server. Standard library only.
Writes results/load-<label>-<timestamp>.jsonl.
"""
import argparse
import json
import os
import statistics
import threading
import time

import fsbench_lib as L


def prompts():
    out = []
    for d in sorted(os.listdir(os.path.join(L.HERE, "tasks"))):
        p = os.path.join(L.HERE, "tasks", d, "task.json")
        if os.path.exists(p):
            with open(p) as f:
                out.append(json.load(f)["prompt"])
    return out


def pct(vals, q):
    vals = sorted(v for v in vals if v is not None)
    if not vals:
        return None
    i = min(len(vals) - 1, max(0, int(round(q * (len(vals) - 1)))))
    return round(vals[i], 2)


def run_level(base, model, n_clients, n_requests, max_tokens, timeout, ps):
    results, lock = [], threading.Lock()

    def worker(cid):
        for i in range(n_requests):
            prompt = ps[(cid + i) % len(ps)]
            msgs = [{"role": "user", "content": prompt + "\n\nReturn only the Python code."}]
            rec = {"client": cid, "i": i}
            try:
                r = L.chat_openai(base, model, msgs, 0.0, cid * 100 + i, timeout, max_tokens=max_tokens)
                r.pop("content", None)
                rec.update(r)
            except Exception as e:
                rec["error"] = "%s: %s" % (type(e).__name__, str(e)[:200])
            with lock:
                results.append(rec)

    t0 = time.time()
    ts = [threading.Thread(target=worker, args=(c,)) for c in range(n_clients)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    wall = time.time() - t0
    ok = [r for r in results if not r.get("error")]
    toks = sum(r.get("completion_tokens") or 0 for r in ok)
    return {
        "clients": n_clients, "requests": len(results), "errors": len(results) - len(ok),
        "wall_s": round(wall, 2),
        "aggregate_gen_tps": round(toks / wall, 1) if wall else None,
        "ttft_p50_s": pct([r.get("ttft_s") for r in ok], 0.5),
        "ttft_p95_s": pct([r.get("ttft_s") for r in ok], 0.95),
        "per_request_gen_tps_p50": pct([r.get("gen_tps") for r in ok], 0.5),
        "tokens_exact": all(r.get("tokens_exact") for r in ok) if ok else None,
        "error_samples": [r["error"] for r in results if r.get("error")][:3],
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base-url", required=True, help="server root, e.g. http://localhost:1234 (no /v1)")
    ap.add_argument("--model", required=True)
    ap.add_argument("--label", required=True, help="runtime name for the report: ollama, lmstudio, llamacpp, mlx")
    ap.add_argument("--clients", default="1,4,16")
    ap.add_argument("--requests", type=int, default=3, help="requests per client per level")
    ap.add_argument("--max-tokens", type=int, default=512)
    ap.add_argument("--timeout", type=int, default=1800)
    args = ap.parse_args()

    base = args.base_url.rstrip("/")
    ps = prompts()
    os.makedirs(os.path.join(L.HERE, "results"), exist_ok=True)
    path = os.path.join(L.HERE, "results", "load-%s-%s.jsonl" % (args.label, time.strftime("%Y%m%d-%H%M")))
    env = L.environment(base, "openai")
    env.update({"model": args.model, "label": args.label, "max_tokens": args.max_tokens})
    print("%-10s %8s %8s %12s %10s %10s %12s" % ("runtime", "clients", "errors", "agg tok/s", "ttft p50", "ttft p95",
                                                 "req tok/s p50"))
    with open(path, "w") as out:
        out.write(json.dumps({"env": env}) + "\n")
        # warm-up: load the model before timing
        try:
            L.chat_openai(base, args.model, [{"role": "user", "content": "Say OK."}], 0.0, 1, args.timeout, max_tokens=8)
        except Exception as e:
            print("warm-up failed:", e)
        for n in [int(x) for x in args.clients.split(",")]:
            r = run_level(base, args.model, n, args.requests, args.max_tokens, args.timeout, ps)
            r.update({"label": args.label, "model": args.model})
            out.write(json.dumps(r) + "\n")
            out.flush()
            print("%-10s %8d %8d %12s %10s %10s %12s" % (args.label, n, r["errors"], r["aggregate_gen_tps"], r["ttft_p50_s"],
                                                         r["ttft_p95_s"], r["per_request_gen_tps_p50"]))
    print("saved:", path)


if __name__ == "__main__":
    main()
