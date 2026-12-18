#!/usr/bin/env python3
"""FS-Bench runner: code tasks + tool-calling scenarios against local model servers.

Examples (macOS, Ollama running):
  python3 run.py --models all
  python3 run.py --models qwen3-coder:30b,gpt-oss:20b --runs 3
  python3 run.py --backend openai --base-url http://localhost:1234 --models my-model   # LM Studio, llama.cpp, mlx_lm.server

Results go to results/<timestamp>/raw.jsonl (one line per attempt) plus env.json.
Re-run with --out-dir results/<timestamp> to resume an interrupted run.
"""
import argparse
import json
import os
import sys
import time
import traceback

import fsbench_lib as L

SYSTEM_CODE = ("You are a senior software engineer. Reply with exactly one Python code block that defines "
               "the requested function and any helpers it needs. Use only the Python standard library. "
               "Do not include tests, examples or explanations.")


def load_tasks(selected):
    root = os.path.join(L.HERE, "tasks")
    tasks = []
    for name in sorted(os.listdir(root)):
        p = os.path.join(root, name, "task.json")
        if os.path.isfile(p):
            with open(p) as f:
                t = json.load(f)
            t["dir"] = os.path.join(root, name)
            if not selected or t["id"] in selected:
                tasks.append(t)
    return tasks


def load_done(path):
    done = set()
    if os.path.exists(path):
        with open(path) as f:
            for line in f:
                try:
                    r = json.loads(line)
                    if r.get("error") is None:
                        done.add((r["model"], r["kind"], r["item"], r["run"]))
                except ValueError:
                    pass
    return done


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--backend", choices=["ollama", "openai"], default="ollama")
    ap.add_argument("--base-url", default=None, help="default: http://localhost:11434 (ollama)")
    ap.add_argument("--models", required=True, help="comma-separated, or 'all' (ollama only)")
    ap.add_argument("--exclude", default="", help="comma-separated substrings of model names to skip, e.g. ':cloud'")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--tasks", default="", help="comma-separated task ids (default: all)")
    ap.add_argument("--skip-code", action="store_true")
    ap.add_argument("--skip-tools", action="store_true")
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--num-ctx", type=int, default=16384, help="ollama context window per request")
    ap.add_argument("--timeout", type=int, default=1200, help="seconds per request")
    ap.add_argument("--out-dir", default=None)
    args = ap.parse_args()

    base = (args.base_url or ("http://localhost:11434" if args.backend == "ollama" else "http://localhost:1234")).rstrip("/")
    models = [m.strip() for m in args.models.split(",") if m.strip()]
    if models == ["all"]:
        if args.backend != "ollama":
            sys.exit("--models all works only with --backend ollama")
        models = L.list_ollama_models(base)
    excl = [e for e in args.exclude.split(",") if e]
    models = [m for m in models if not any(e in m for e in excl)]
    if not models:
        sys.exit("no models to run")

    out_dir = args.out_dir or os.path.join(L.HERE, "results", time.strftime("%Y%m%d-%H%M"))
    os.makedirs(out_dir, exist_ok=True)
    raw_path = os.path.join(out_dir, "raw.jsonl")
    env = L.environment(base, args.backend)
    env.update({"models": models, "runs": args.runs, "temperature": args.temperature, "num_ctx": args.num_ctx})
    with open(os.path.join(out_dir, "env.json"), "w") as f:
        json.dump(env, f, indent=2)
    done = load_done(raw_path)

    tasks = [] if args.skip_code else load_tasks(set(t for t in args.tasks.split(",") if t))
    with open(os.path.join(L.HERE, "toolcall", "scenarios.json")) as f:
        tc = json.load(f)
    scenarios = [] if args.skip_tools else tc["scenarios"]

    print("FS-Bench %s | %s %s | %d models x (%d tasks + %d tool scenarios) x %d runs -> %s"
          % (L.VERSION, args.backend, base, len(models), len(tasks), len(scenarios), args.runs, out_dir))

    with open(raw_path, "a") as out:
        def write(rec):
            out.write(json.dumps(rec) + "\n")
            out.flush()

        for model in models:
            mem_model = None
            for run in range(1, args.runs + 1):
                for t in tasks:
                    key = (model, "code", t["id"], run)
                    if key in done:
                        continue
                    msgs = [{"role": "system", "content": SYSTEM_CODE}, {"role": "user", "content": t["prompt"]}]
                    rec = {"model": model, "kind": "code", "item": t["id"], "category": t["category"], "run": run,
                           "error": None}
                    try:
                        with L.MemSampler() as ms:
                            if args.backend == "ollama":
                                r = L.chat_ollama(base, model, msgs, args.temperature, run, args.num_ctx, args.timeout)
                            else:
                                r = L.chat_openai(base, model, msgs, args.temperature, run, args.timeout)
                        code = L.extract_code(r.pop("content"), t["entrypoint"])
                        passed, reason = L.run_checker(t["dir"], code)
                        if args.backend == "ollama" and mem_model is None:
                            mem_model = L.ollama_loaded_size_gb(base, model)
                        rec.update(r)
                        rec.update({"pass": passed, "reason": reason, "peak_used_gb": ms.peak_gb,
                                    "model_mem_gb": mem_model, "code_chars": len(code)})
                    except Exception as e:  # keep going; record the error
                        rec.update({"pass": False, "error": "%s: %s" % (type(e).__name__, str(e)[:300])})
                    write(rec)
                    print("  %-40s run %d  %-30s %s  %s tok/s" % (model[:40], run, t["id"], "PASS" if rec.get("pass") else "fail",
                                                                rec.get("gen_tps")))
                openai_base = base  # Ollama also serves /v1
                for s in scenarios:
                    key = (model, "tool", s["id"], run)
                    if key in done:
                        continue
                    msgs = [{"role": "system", "content": tc["system"]}, {"role": "user", "content": s["user"]}]
                    rec = {"model": model, "kind": "tool", "item": s["id"], "category": "tool_calling", "run": run,
                           "error": None}
                    try:
                        calls, content, wall = L.chat_tools(openai_base, model, msgs, tc["tools"], args.temperature, run,
                                                            args.timeout)
                        passed, reason = L.score_tool_call(calls, s["expect"], tc["tools"])
                        rec.update({"pass": passed, "reason": reason, "wall_s": wall,
                                    "tool_calls": [c.get("function") for c in calls][:3]})
                    except Exception as e:
                        rec.update({"pass": False, "error": "%s: %s" % (type(e).__name__, str(e)[:300])})
                    write(rec)
                    print("  %-40s run %d  %-30s %s" % (model[:40], run, s["id"], "PASS" if rec.get("pass") else "fail"))
            if args.backend == "ollama":
                L.ollama_unload(base, model)
    print("done -> %s\nnext: python3 report.py %s" % (raw_path, out_dir))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\ninterrupted; resume with --out-dir")
    except Exception:
        traceback.print_exc()
        sys.exit(1)
